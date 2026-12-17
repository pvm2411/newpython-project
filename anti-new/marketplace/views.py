from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, F, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .cart import (
    COUPON_SESSION_KEY,
    clear_cart,
    get_cart_summary,
    get_raw_cart,
    save_raw_cart,
)
from .forms import (
    CheckoutForm,
    CouponApplyForm,
    LoginForm,
    ProductForm,
    ReviewForm,
    SignupForm,
)
from .models import (
    Category,
    Coupon,
    Order,
    OrderItem,
    Product,
    Review,
    VendorProfile,
    WishlistItem,
)


def _safe_next_url(request, fallback):
    candidate = request.POST.get("next") or request.GET.get("next") or request.META.get("HTTP_REFERER")
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


def _parse_decimal(value: str):
    if not value:
        return None
    try:
        return Decimal(value.strip())
    except (InvalidOperation, ValueError):
        return None


def _get_vendor_profile(user):
    if not user.is_authenticated:
        return None
    return VendorProfile.objects.filter(user=user).first()


def _require_vendor(request) -> VendorProfile:
    vendor = _get_vendor_profile(request.user)
    if not vendor:
        raise PermissionDenied("A vendor account is required to access this page.")
    return vendor


def _filter_active_products(request):
    """Filter and sort active products with annotated ratings and review counts."""
    products = (
        Product.objects.filter(is_active=True)
        .select_related("category", "vendor")
        .annotate(
            avg_rating=Avg("reviews__rating"),
            review_count=Count("reviews", distinct=True),
        )
    )
    selected_category = request.GET.get("category", "").strip()
    selected_vendor = request.GET.get("vendor", "").strip()
    query = request.GET.get("q", "").strip()
    min_price_raw = request.GET.get("min_price", "").strip()
    max_price_raw = request.GET.get("max_price", "").strip()
    sort = request.GET.get("sort", "newest").strip()

    if selected_category:
        products = products.filter(category__slug=selected_category)
    if selected_vendor.isdigit():
        products = products.filter(vendor_id=int(selected_vendor))
    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(vendor__shop_name__icontains=query)
            | Q(category__name__icontains=query)
        )

    min_price = _parse_decimal(min_price_raw)
    max_price = _parse_decimal(max_price_raw)
    if min_price is not None:
        products = products.filter(price__gte=min_price)
    if max_price is not None:
        products = products.filter(price__lte=max_price)

    sort_map = {
        "newest": "-created_at",
        "price_asc": "price",
        "price_desc": "-price",
    }
    products = products.order_by(sort_map.get(sort, "-created_at"))

    return {
        "products": products,
        "selected_category": selected_category,
        "selected_vendor": selected_vendor,
        "query": query,
        "min_price": min_price_raw,
        "max_price": max_price_raw,
        "sort": sort if sort in sort_map else "newest",
    }


# ---------------------------------------------------------------------------
# Authentication & Role Views
# ---------------------------------------------------------------------------


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("marketplace:home")

    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            if _get_vendor_profile(user):
                messages.success(request, f"Welcome to TechBazaar, {user.username}! Your vendor store is ready.")
                return redirect("marketplace:vendor_dashboard")
            messages.success(request, f"Welcome to TechBazaar, {user.username}!")
            return redirect("marketplace:home")
    else:
        form = SignupForm()

    return render(request, "marketplace/auth/signup.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("marketplace:home")

    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Signed in as {user.username}.")
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            if _get_vendor_profile(user):
                return redirect("marketplace:vendor_dashboard")
            return redirect("marketplace:home")
    else:
        form = LoginForm(request)

    return render(
        request,
        "marketplace/auth/login.html",
        {"form": form, "next": next_url},
    )


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("marketplace:home")


# ---------------------------------------------------------------------------
# Catalog, Product Detail & Vendor Storefronts
# ---------------------------------------------------------------------------


def home(request):
    """Display categories and searchable/filterable/sortable active products."""
    categories = Category.objects.annotate(
        active_product_count=Count("products", filter=Q(products__is_active=True))
    )
    ctx = _filter_active_products(request)
    wishlisted_ids = set()
    if request.user.is_authenticated:
        wishlisted_ids = set(
            WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True)
        )
    ctx.update(
        {
            "categories": categories,
            "wishlisted_ids": wishlisted_ids,
        }
    )
    return render(request, "marketplace/home.html", ctx)


def product_list(request):
    """Display the full filterable and sortable catalog of active products."""
    categories = Category.objects.all()
    vendors = VendorProfile.objects.all()
    ctx = _filter_active_products(request)
    wishlisted_ids = set()
    if request.user.is_authenticated:
        wishlisted_ids = set(
            WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True)
        )
    ctx.update(
        {
            "categories": categories,
            "vendors": vendors,
            "wishlisted_ids": wishlisted_ids,
        }
    )
    return render(request, "marketplace/product_list.html", ctx)


def product_detail(request, pk):
    """Display product specs, stock status, ratings, reviews, and review submission."""
    product = get_object_or_404(
        Product.objects.select_related("category", "vendor").annotate(
            avg_rating=Avg("reviews__rating"),
            review_count=Count("reviews", distinct=True),
        ),
        pk=pk,
        is_active=True,
    )

    user_review = None
    is_wishlisted = False
    if request.user.is_authenticated:
        user_review = Review.objects.filter(product=product, user=request.user).first()
        is_wishlisted = WishlistItem.objects.filter(user=request.user, product=product).exists()

    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"/login/?next={request.path}")
        if user_review is not None:
            messages.warning(request, "You have already submitted a review for this product.")
            return redirect("marketplace:product_detail", pk=product.pk)
        review_form = ReviewForm(request.POST)
        if review_form.is_valid():
            review = review_form.save(commit=False)
            review.product = product
            review.user = request.user
            review.save()
            messages.success(request, "Thank you! Your review has been posted.")
            return redirect("marketplace:product_detail", pk=product.pk)
    else:
        review_form = ReviewForm()

    reviews = product.reviews.select_related("user")
    related_products = (
        Product.objects.filter(is_active=True, category=product.category)
        .exclude(pk=product.pk)
        .select_related("vendor", "category")
        .annotate(avg_rating=Avg("reviews__rating"), review_count=Count("reviews", distinct=True))[:4]
    )

    return render(
        request,
        "marketplace/product_detail.html",
        {
            "product": product,
            "reviews": reviews,
            "review_form": review_form,
            "user_review": user_review,
            "is_wishlisted": is_wishlisted,
            "related_products": related_products,
        },
    )


def vendor_list(request):
    """Display all registered vendors with their active product counts."""
    vendors = VendorProfile.objects.select_related("user").annotate(
        active_product_count=Count("products", filter=Q(products__is_active=True))
    )
    return render(
        request,
        "marketplace/vendor_list.html",
        {"vendors": vendors},
    )


def vendor_detail(request, pk):
    """Display a single vendor's storefront and active products."""
    vendor = get_object_or_404(VendorProfile.objects.select_related("user"), pk=pk)
    products = (
        vendor.products.filter(is_active=True)
        .select_related("category", "vendor")
        .annotate(avg_rating=Avg("reviews__rating"), review_count=Count("reviews", distinct=True))
    )
    wishlisted_ids = set()
    if request.user.is_authenticated:
        wishlisted_ids = set(
            WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True)
        )
    return render(
        request,
        "marketplace/vendor_detail.html",
        {
            "vendor": vendor,
            "products": products,
            "wishlisted_ids": wishlisted_ids,
        },
    )


# ---------------------------------------------------------------------------
# Wishlist Views
# ---------------------------------------------------------------------------


@login_required
def wishlist_list(request):
    items = WishlistItem.objects.filter(user=request.user).select_related(
        "product", "product__category", "product__vendor"
    )
    return render(request, "marketplace/wishlist.html", {"wishlist_items": items})


@login_required
@require_POST
def wishlist_toggle(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    existing = WishlistItem.objects.filter(user=request.user, product=product).first()
    if existing:
        existing.delete()
        messages.info(request, f"Removed '{product.name}' from your wishlist.")
    else:
        WishlistItem.objects.create(user=request.user, product=product)
        messages.success(request, f"Saved '{product.name}' to your wishlist.")
    return redirect(_safe_next_url(request, reverse("marketplace:product_detail", args=[product.pk])))


# ---------------------------------------------------------------------------
# Shopping Cart, Coupons & Checkout Views
# ---------------------------------------------------------------------------


def cart_detail(request):
    summary = get_cart_summary(request.session)
    coupon_form = CouponApplyForm()
    return render(
        request,
        "marketplace/cart.html",
        {
            **summary,
            "coupon_form": coupon_form,
        },
    )


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    if product.stock <= 0:
        messages.error(request, f"'{product.name}' is currently out of stock.")
        return redirect(_safe_next_url(request, reverse("marketplace:product_detail", args=[product.pk])))

    try:
        qty = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        qty = 1
    if qty < 1:
        qty = 1

    cart = get_raw_cart(request.session)
    current_qty = int(cart.get(str(product.pk), 0) or 0)
    new_qty = current_qty + qty

    if new_qty > product.stock:
        messages.warning(
            request,
            f"Only {product.stock} unit(s) of '{product.name}' available in stock (you already have {current_qty} in cart).",
        )
        return redirect(_safe_next_url(request, reverse("marketplace:product_detail", args=[product.pk])))

    cart[str(product.pk)] = new_qty
    save_raw_cart(request.session, cart)
    messages.success(request, f"Added {qty} x '{product.name}' to your cart.")
    return redirect(_safe_next_url(request, reverse("marketplace:product_detail", args=[product.pk])))


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    cart = get_raw_cart(request.session)
    key = str(product.pk)

    try:
        qty = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        messages.error(request, "Please enter a valid quantity.")
        return redirect("marketplace:cart_detail")

    if qty <= 0:
        cart.pop(key, None)
        save_raw_cart(request.session, cart)
        messages.info(request, f"Removed '{product.name}' from cart.")
        return redirect("marketplace:cart_detail")

    if qty > product.stock:
        messages.error(
            request,
            f"Cannot set quantity to {qty}. Only {product.stock} unit(s) of '{product.name}' in stock.",
        )
        return redirect("marketplace:cart_detail")

    cart[key] = qty
    save_raw_cart(request.session, cart)
    messages.success(request, f"Updated '{product.name}' quantity to {qty}.")
    return redirect("marketplace:cart_detail")


@require_POST
def cart_remove(request, product_id):
    cart = get_raw_cart(request.session)
    if cart.pop(str(product_id), None) is not None:
        save_raw_cart(request.session, cart)
        messages.info(request, "Item removed from cart.")
    return redirect("marketplace:cart_detail")


@require_POST
def coupon_apply(request):
    form = CouponApplyForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please enter a valid coupon code.")
        return redirect("marketplace:cart_detail")

    summary = get_cart_summary(request.session)
    if not summary["items"]:
        messages.warning(request, "Add items to your cart before applying a coupon.")
        return redirect("marketplace:cart_detail")

    code = form.cleaned_data["code"].strip().upper()
    coupon = Coupon.objects.filter(code__iexact=code).first()
    if not coupon:
        messages.error(request, f"Coupon code '{code}' does not exist.")
        return redirect("marketplace:cart_detail")

    is_valid, err_msg = coupon.validate_for_subtotal(summary["subtotal"])
    if not is_valid:
        messages.error(request, err_msg)
        return redirect("marketplace:cart_detail")

    request.session[COUPON_SESSION_KEY] = coupon.code
    request.session.modified = True
    discount = coupon.calculate_discount(summary["subtotal"])
    messages.success(request, f"Coupon '{coupon.code}' applied! You save ₹{discount}.")
    return redirect("marketplace:cart_detail")


@require_POST
def coupon_remove(request):
    request.session.pop(COUPON_SESSION_KEY, None)
    request.session.modified = True
    messages.info(request, "Coupon removed.")
    return redirect("marketplace:cart_detail")


@login_required
def checkout(request):
    summary = get_cart_summary(request.session)
    if not summary["items"]:
        messages.warning(request, "Your cart is empty.")
        return redirect("marketplace:product_list")

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            raw_cart = get_raw_cart(request.session)
            product_ids = [int(pid) for pid in raw_cart.keys() if str(pid).isdigit()]

            try:
                with transaction.atomic():
                    locked_products = {
                        p.pk: p
                        for p in Product.objects.select_for_update().filter(
                            pk__in=product_ids, is_active=True
                        )
                    }

                    line_specs = []
                    subtotal = Decimal("0.00")
                    for pid_str, qty_val in raw_cart.items():
                        if not str(pid_str).isdigit():
                            continue
                        pid = int(pid_str)
                        qty = int(qty_val)
                        product = locked_products.get(pid)
                        if not product or qty <= 0:
                            raise ValueError("One or more items in your cart are no longer available.")
                        if product.stock < qty:
                            raise ValueError(
                                f"Insufficient stock for '{product.name}' (available: {product.stock}, requested: {qty})."
                            )
                        subtotal += (product.price * qty).quantize(Decimal("0.01"))
                        line_specs.append((product, qty))

                    if not line_specs:
                        raise ValueError("Your cart is empty.")

                    coupon = None
                    discount_amount = Decimal("0.00")
                    coupon_code = request.session.get(COUPON_SESSION_KEY, "").strip()
                    if coupon_code:
                        coupon = Coupon.objects.filter(code__iexact=coupon_code).first()
                        if coupon:
                            is_valid, err_msg = coupon.validate_for_subtotal(subtotal)
                            if is_valid:
                                discount_amount = coupon.calculate_discount(subtotal)
                            else:
                                raise ValueError(err_msg)
                        else:
                            raise ValueError("Applied coupon is no longer valid.")

                    final_total = max(Decimal("0.00"), subtotal - discount_amount)

                    order = Order.objects.create(
                        customer=request.user,
                        coupon=coupon,
                        subtotal_amount=subtotal,
                        discount_amount=discount_amount,
                        total_amount=final_total,
                        shipping_address=form.cleaned_data["shipping_address"].strip(),
                        shipping_phone=form.cleaned_data["shipping_phone"].strip(),
                        status=Order.Status.PENDING,
                    )

                    for product, qty in line_specs:
                        OrderItem.objects.create(
                            order=order,
                            product=product,
                            quantity=qty,
                            price=product.price,
                        )
                        Product.objects.filter(pk=product.pk).update(stock=F("stock") - qty)

                clear_cart(request.session)
                messages.success(request, f"Order #{order.pk} placed successfully!")
                return redirect("marketplace:order_detail", pk=order.pk)
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("marketplace:cart_detail")
    else:
        form = CheckoutForm()

    return render(
        request,
        "marketplace/checkout.html",
        {
            **summary,
            "form": form,
        },
    )


# ---------------------------------------------------------------------------
# Customer Order History, Invoice & Status Workflow
# ---------------------------------------------------------------------------


@login_required
def order_history(request):
    orders = (
        Order.objects.filter(customer=request.user)
        .select_related("coupon")
        .prefetch_related("items__product")
    )
    return render(request, "marketplace/order_history.html", {"orders": orders})


def _can_manage_order(user, order) -> bool:
    if user.is_staff:
        return True
    vendor = _get_vendor_profile(user)
    if vendor and order.items.filter(product__vendor=vendor).exists():
        return True
    return False


@login_required
def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("customer", "coupon").prefetch_related(
            "items__product__vendor"
        ),
        pk=pk,
    )
    can_manage = _can_manage_order(request.user, order)
    if order.customer != request.user and not can_manage:
        raise PermissionDenied("You do not have permission to view this order.")

    computed_subtotal = order.subtotal_amount
    if computed_subtotal == 0 and order.items.exists():
        computed_subtotal = sum((item.line_total for item in order.items.all()), Decimal("0.00"))

    return render(
        request,
        "marketplace/order_detail.html",
        {
            "order": order,
            "computed_subtotal": computed_subtotal,
            "can_manage": can_manage,
            "status_choices": Order.Status.choices,
        },
    )


@login_required
@require_POST
def order_update_status(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), pk=pk)
    if not _can_manage_order(request.user, order):
        raise PermissionDenied("Only authorized vendors or admins can update order status.")

    new_status = request.POST.get("status", "").strip()
    if new_status not in Order.Status.values:
        messages.error(request, "Invalid order status selected.")
        return redirect(_safe_next_url(request, reverse("marketplace:order_detail", args=[order.pk])))

    old_status = order.status
    if old_status == new_status:
        return redirect(_safe_next_url(request, reverse("marketplace:order_detail", args=[order.pk])))

    with transaction.atomic():
        locked_order = Order.objects.select_for_update().get(pk=order.pk)
        items = list(locked_order.items.select_related("product"))
        # Restore stock when cancelling an active order; re-deduct if un-cancelling
        if old_status != Order.Status.CANCELLED and new_status == Order.Status.CANCELLED:
            for item in items:
                Product.objects.filter(pk=item.product_id).update(
                    stock=F("stock") + item.quantity
                )
        elif old_status == Order.Status.CANCELLED and new_status != Order.Status.CANCELLED:
            for item in items:
                p = Product.objects.select_for_update().get(pk=item.product_id)
                if p.stock < item.quantity:
                    messages.error(
                        request,
                        f"Cannot reopen order: insufficient stock for '{p.name}'.",
                    )
                    return redirect(_safe_next_url(request, reverse("marketplace:order_detail", args=[order.pk])))
            for item in items:
                Product.objects.filter(pk=item.product_id).update(
                    stock=F("stock") - item.quantity
                )

        locked_order.status = new_status
        locked_order.save(update_fields=["status"])

    messages.success(request, f"Order #{order.pk} status updated to {new_status}.")
    return redirect(_safe_next_url(request, reverse("marketplace:order_detail", args=[order.pk])))


# ---------------------------------------------------------------------------
# Vendor Dashboard & Product Management
# ---------------------------------------------------------------------------


@login_required
def vendor_dashboard(request):
    vendor = _require_vendor(request)
    products = vendor.products.select_related("category").order_by("stock", "-created_at")
    low_stock_products = products.filter(stock__lte=Product.LOW_STOCK_THRESHOLD)
    out_of_stock_count = products.filter(stock=0).count()
    active_count = products.filter(is_active=True).count()

    vendor_items_prefetch = Prefetch(
        "items",
        queryset=OrderItem.objects.filter(product__vendor=vendor).select_related("product"),
        to_attr="vendor_items",
    )
    orders = (
        Order.objects.filter(items__product__vendor=vendor)
        .distinct()
        .select_related("customer", "coupon")
        .prefetch_related(vendor_items_prefetch)
    )

    return render(
        request,
        "marketplace/vendor/dashboard.html",
        {
            "vendor": vendor,
            "products": products,
            "low_stock_products": low_stock_products,
            "out_of_stock_count": out_of_stock_count,
            "active_count": active_count,
            "orders": orders,
            "status_choices": Order.Status.choices,
        },
    )


@login_required
def vendor_product_create(request):
    vendor = _require_vendor(request)
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.vendor = vendor
            product.save()
            messages.success(request, f"Product '{product.name}' created.")
            return redirect("marketplace:vendor_dashboard")
    else:
        form = ProductForm()

    return render(
        request,
        "marketplace/vendor/product_form.html",
        {"form": form, "vendor": vendor, "is_edit": False},
    )


@login_required
def vendor_product_edit(request, pk):
    vendor = _require_vendor(request)
    product = get_object_or_404(Product, pk=pk, vendor=vendor)
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, f"Product '{product.name}' updated.")
            return redirect("marketplace:vendor_dashboard")
    else:
        form = ProductForm(instance=product)

    return render(
        request,
        "marketplace/vendor/product_form.html",
        {"form": form, "vendor": vendor, "product": product, "is_edit": True},
    )


@login_required
@require_POST
def vendor_product_toggle(request, pk):
    vendor = _require_vendor(request)
    product = get_object_or_404(Product, pk=pk, vendor=vendor)
    product.is_active = not product.is_active
    product.save(update_fields=["is_active"])
    state_label = "activated" if product.is_active else "deactivated"
    messages.info(request, f"Product '{product.name}' has been {state_label}.")
    return redirect("marketplace:vendor_dashboard")
