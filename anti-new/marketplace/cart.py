from decimal import Decimal

from .models import Coupon, Product

CART_SESSION_KEY = "techbazaar_cart"
COUPON_SESSION_KEY = "techbazaar_coupon"


def get_raw_cart(session) -> dict:
    cart = session.get(CART_SESSION_KEY, {})
    if not isinstance(cart, dict):
        cart = {}
    return cart


def save_raw_cart(session, cart: dict):
    session[CART_SESSION_KEY] = cart
    session.modified = True


def get_cart_count(session) -> int:
    cart = get_raw_cart(session)
    total = 0
    for qty in cart.values():
        try:
            total += max(0, int(qty))
        except (TypeError, ValueError):
            continue
    return total


def clear_cart(session):
    session.pop(CART_SESSION_KEY, None)
    session.pop(COUPON_SESSION_KEY, None)
    session.modified = True


def get_cart_summary(session):
    """
    Build validated cart items, subtotal, applied coupon (if still valid),
    discount amount, and final total from the current session.
    """
    raw_cart = get_raw_cart(session)
    product_ids = []
    for pid in raw_cart.keys():
        if str(pid).isdigit():
            product_ids.append(int(pid))

    products_by_id = {
        p.pk: p
        for p in Product.objects.filter(pk__in=product_ids, is_active=True).select_related(
            "vendor", "category"
        )
    }

    items = []
    subtotal = Decimal("0.00")
    cleaned_cart = {}
    for pid_str, qty_val in raw_cart.items():
        if not str(pid_str).isdigit():
            continue
        pid = int(pid_str)
        product = products_by_id.get(pid)
        if not product:
            continue
        try:
            qty = int(qty_val)
        except (TypeError, ValueError):
            continue
        if qty <= 0:
            continue
        cleaned_cart[str(pid)] = qty
        line_total = (product.price * qty).quantize(Decimal("0.01"))
        subtotal += line_total
        items.append(
            {
                "product": product,
                "quantity": qty,
                "line_total": line_total,
                "exceeds_stock": qty > product.stock,
            }
        )

    if cleaned_cart != raw_cart:
        save_raw_cart(session, cleaned_cart)

    coupon = None
    coupon_error = ""
    discount_amount = Decimal("0.00")
    coupon_code = session.get(COUPON_SESSION_KEY, "").strip()
    if coupon_code and items:
        coupon = Coupon.objects.filter(code__iexact=coupon_code).first()
        if coupon:
            is_valid, msg = coupon.validate_for_subtotal(subtotal)
            if is_valid:
                discount_amount = coupon.calculate_discount(subtotal)
            else:
                coupon_error = msg
                coupon = None
        else:
            coupon_error = "Coupon code is no longer available."
            session.pop(COUPON_SESSION_KEY, None)
            session.modified = True

    total = max(Decimal("0.00"), subtotal - discount_amount)
    return {
        "items": items,
        "subtotal": subtotal,
        "coupon": coupon,
        "coupon_error": coupon_error,
        "discount_amount": discount_amount,
        "total": total,
    }
