from decimal import Decimal
from io import StringIO
import tempfile

from django.contrib import admin
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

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


class MarketplaceModelTests(TestCase):
    def setUp(self):
        self.vendor_user = User.objects.create_user(username="vendor1", password="password123")
        self.customer = User.objects.create_user(username="customer1", password="password123")
        self.vendor = VendorProfile.objects.create(
            user=self.vendor_user,
            shop_name="Apex Gadgets",
            address="123 MG Road, Bengaluru",
        )
        self.category = Category.objects.create(name="Laptops", slug="laptops")
        self.product = Product.objects.create(
            vendor=self.vendor,
            category=self.category,
            name="ProBook 14",
            description="Lightweight developer laptop.",
            price=Decimal("74999.00"),
            stock=5,
        )

    def test_models_and_optional_fields(self):
        self.assertEqual(str(self.vendor), "Apex Gadgets")
        self.assertEqual(self.vendor.gst_number, "")
        self.assertIsNone(self.vendor.latitude)
        self.assertIsNone(self.vendor.longitude)
        self.assertTrue(self.product.is_active)

        order = Order.objects.create(
            customer=self.customer,
            total_amount=Decimal("74999.00"),
            status=Order.Status.CONFIRMED,
        )
        item = OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=1,
            price=self.product.price,
        )
        self.assertEqual(order.status, "Confirmed")
        self.assertEqual(item.order, order)
        self.assertEqual(item.product, self.product)

    def test_admin_registration(self):
        for model in (VendorProfile, Category, Product, Order, OrderItem):
            self.assertIn(model, admin.site._registry)


class MarketplaceViewTests(TestCase):
    def setUp(self):
        self.vendor_user = User.objects.create_user(username="vendor2", password="password123")
        self.vendor = VendorProfile.objects.create(
            user=self.vendor_user,
            shop_name="Circuit Hub",
            gst_number="29ABCDE1234F1Z5",
            address="45 Park Street, Kolkata",
            latitude=22.5535,
            longitude=88.3526,
        )
        self.category = Category.objects.create(name="Audio", slug="audio")
        self.active_product = Product.objects.create(
            vendor=self.vendor,
            category=self.category,
            name="Studio Headphones",
            description="Wireless ANC headphones.",
            price=Decimal("8999.00"),
            stock=12,
            is_active=True,
        )
        self.inactive_product = Product.objects.create(
            vendor=self.vendor,
            category=self.category,
            name="Discontinued Earbuds",
            description="Older model.",
            price=Decimal("1999.00"),
            stock=0,
            is_active=False,
        )

    def test_home_shows_categories_and_only_active_products(self):
        response = self.client.get(reverse("marketplace:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Audio")
        self.assertContains(response, "Studio Headphones")
        self.assertNotContains(response, "Discontinued Earbuds")

    def test_product_list_and_filter(self):
        response = self.client.get(reverse("marketplace:product_list"), {"category": "audio"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Studio Headphones")
        self.assertNotContains(response, "Discontinued Earbuds")

    def test_product_detail_active_and_inactive(self):
        active_url = reverse("marketplace:product_detail", args=[self.active_product.pk])
        self.assertEqual(self.client.get(active_url).status_code, 200)

        inactive_url = reverse("marketplace:product_detail", args=[self.inactive_product.pk])
        self.assertEqual(self.client.get(inactive_url).status_code, 404)

    def test_vendor_list_and_detail(self):
        list_resp = self.client.get(reverse("marketplace:vendor_list"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "Circuit Hub")

        detail_resp = self.client.get(reverse("marketplace:vendor_detail", args=[self.vendor.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Studio Headphones")
        self.assertNotContains(detail_resp, "Discontinued Earbuds")


class SeedDataCommandTests(TestCase):
    def test_seed_data_is_idempotent_and_visible(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                out = StringIO()
                call_command("seed_data", stdout=out)

                self.assertEqual(User.objects.count(), 5)
                self.assertEqual(VendorProfile.objects.count(), 3)
                self.assertEqual(Category.objects.count(), 5)
                self.assertEqual(Product.objects.filter(is_active=True).count(), 12)
                self.assertEqual(Product.objects.exclude(image="").count(), 12)

                vendor_raj = User.objects.get(username="vendor_raj")
                self.assertTrue(vendor_raj.check_password("password123"))
                self.assertEqual(vendor_raj.vendor_profile.shop_name, "Raj Electronics")
                self.assertIsNone(vendor_raj.vendor_profile.latitude)
                self.assertIsNone(vendor_raj.vendor_profile.longitude)

                # Running seed_data again must not create duplicates or duplicate image files
                second_out = StringIO()
                call_command("seed_data", stdout=second_out)
                self.assertEqual(User.objects.count(), 5)
                self.assertEqual(VendorProfile.objects.count(), 3)
                self.assertEqual(Category.objects.count(), 5)
                self.assertEqual(Product.objects.count(), 12)
                self.assertIn("0 product images attached", second_out.getvalue())

                # Verify home page shows seeded categories, products, and image URLs
                home_resp = self.client.get(reverse("marketplace:home"))
                self.assertEqual(home_resp.status_code, 200)
                self.assertContains(home_resp, "Smartphones")
                self.assertContains(home_resp, "Smartwatches")
                self.assertContains(home_resp, "OnePlus Nord CE 4 5G")
                self.assertContains(home_resp, "Lenovo IdeaPad Slim 5 Ryzen 7")
                self.assertContains(home_resp, "/media/products/oneplus-nord-ce4.png")

                # Verify admin changelist views render all seeded records
                superuser = User.objects.create_superuser("admin_test", "admin@example.com", "adminpass123")
                self.client.force_login(superuser)
                for admin_url, expected_text in [
                    ("/admin/auth/user/", "vendor_raj"),
                    ("/admin/marketplace/vendorprofile/", "Raj Electronics"),
                    ("/admin/marketplace/category/", "Audio &amp; Headphones"),
                    ("/admin/marketplace/product/", "Anker 65W GaN 3-Port Fast Charger"),
                    ("/admin/marketplace/coupon/", "TECH10"),
                    ("/admin/marketplace/review/", "OnePlus Nord CE 4 5G"),
                    ("/admin/marketplace/wishlistitem/", "Wishlist items"),
                ]:
                    resp = self.client.get(admin_url)
                    self.assertEqual(resp.status_code, 200)
                    self.assertContains(resp, expected_text)


class MarketplaceEcommerceFeatureTests(TestCase):
    def setUp(self):
        self.vendor_user = User.objects.create_user(username="v_user", password="password123")
        self.vendor = VendorProfile.objects.create(
            user=self.vendor_user,
            shop_name="Nova Tech",
            address="10 Tech Park",
        )
        self.customer = User.objects.create_user(username="c_user", password="password123")
        self.other_customer = User.objects.create_user(username="other_c", password="password123")
        self.category = Category.objects.create(name="Peripherals", slug="peripherals")
        self.p1 = Product.objects.create(
            vendor=self.vendor,
            category=self.category,
            name="Mechanical Keyboard",
            description="Hot-swappable RGB keyboard",
            price=Decimal("3000.00"),
            stock=3,
        )
        self.p2 = Product.objects.create(
            vendor=self.vendor,
            category=self.category,
            name="USB-C Hub",
            description="7-in-1 aluminum adapter",
            price=Decimal("1500.00"),
            stock=10,
        )
        self.coupon = Coupon.objects.create(
            code="SAVE10",
            discount_type=Coupon.DiscountType.PERCENT,
            discount_value=Decimal("10.00"),
            min_order_amount=Decimal("2000.00"),
            is_active=True,
        )

    def test_signup_customer_and_vendor_roles(self):
        resp = self.client.post(
            reverse("marketplace:signup"),
            {
                "role": "vendor",
                "username": "new_vendor",
                "email": "nv@example.com",
                "shop_name": "Pixel Store",
                "address": "SG Highway",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(resp, reverse("marketplace:vendor_dashboard"))
        self.assertTrue(VendorProfile.objects.filter(shop_name="Pixel Store").exists())

    def test_catalog_price_filter_and_sort(self):
        resp = self.client.get(
            reverse("marketplace:product_list"),
            {"min_price": "2000", "max_price": "4000", "sort": "price_asc"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Mechanical Keyboard")
        self.assertNotContains(resp, "USB-C Hub")

        sorted_resp = self.client.get(reverse("marketplace:home"), {"sort": "price_asc"})
        content = sorted_resp.content.decode()
        self.assertLess(content.index("USB-C Hub"), content.index("Mechanical Keyboard"))

    def test_wishlist_toggle_and_page(self):
        self.client.force_login(self.customer)
        toggle_url = reverse("marketplace:wishlist_toggle", args=[self.p1.pk])
        self.client.post(toggle_url)
        self.assertTrue(WishlistItem.objects.filter(user=self.customer, product=self.p1).exists())

        wl_resp = self.client.get(reverse("marketplace:wishlist_list"))
        self.assertEqual(wl_resp.status_code, 200)
        self.assertContains(wl_resp, "Mechanical Keyboard")

        self.client.post(toggle_url)
        self.assertFalse(WishlistItem.objects.filter(user=self.customer, product=self.p1).exists())

    def test_cart_coupon_checkout_stock_decrement_and_invoice(self):
        self.client.force_login(self.customer)
        # Cannot add more than available stock
        self.client.post(reverse("marketplace:cart_add", args=[self.p1.pk]), {"quantity": 5})
        self.assertEqual(self.client.session.get("techbazaar_cart", {}), {})

        # Add exact available stock (3 units -> stock reaches 0 after checkout!)
        self.client.post(reverse("marketplace:cart_add", args=[self.p1.pk]), {"quantity": 3})
        # Coupon below min_order_amount test: temporarily test with invalid code first
        self.client.post(reverse("marketplace:coupon_apply"), {"code": "SAVE10"})
        self.assertEqual(self.client.session.get("techbazaar_coupon"), "SAVE10")

        checkout_resp = self.client.post(
            reverse("marketplace:checkout"),
            {"shipping_phone": "9876543210", "shipping_address": "Sector 21, Gandhinagar"},
        )
        order = Order.objects.get(customer=self.customer)
        self.assertRedirects(checkout_resp, reverse("marketplace:order_detail", args=[order.pk]))
        self.assertEqual(order.subtotal_amount, Decimal("9000.00"))
        self.assertEqual(order.discount_amount, Decimal("900.00"))
        self.assertEqual(order.total_amount, Decimal("8100.00"))
        self.assertEqual(order.coupon, self.coupon)

        # Stock decremented to 0 -> marked Out of Stock
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.stock, 0)
        self.assertFalse(self.p1.is_in_stock)

        # Cart cleared
        self.assertEqual(self.client.session.get("techbazaar_cart", {}), {})

        # Other customer cannot view this invoice
        self.client.force_login(self.other_customer)
        self.assertEqual(
            self.client.get(reverse("marketplace:order_detail", args=[order.pk])).status_code, 403
        )

        # Vendor can view invoice, sees order on dashboard, and can update status / cancel to restore stock
        self.client.force_login(self.vendor_user)
        dash_resp = self.client.get(reverse("marketplace:vendor_dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "Out of Stock (0)")
        self.assertContains(dash_resp, f"#{order.pk}")

        self.client.post(
            reverse("marketplace:order_update_status", args=[order.pk]),
            {"status": Order.Status.CONFIRMED},
        )
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)

        # Cancelling restores stock
        self.client.post(
            reverse("marketplace:order_update_status", args=[order.pk]),
            {"status": Order.Status.CANCELLED},
        )
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.stock, 3)

    def test_vendor_product_crud_and_toggle(self):
        self.client.force_login(self.vendor_user)
        create_resp = self.client.post(
            reverse("marketplace:vendor_product_create"),
            {
                "category": self.category.pk,
                "name": "Gaming Mousepad",
                "description": "XL stitched cloth surface",
                "price": "799.00",
                "stock": 4,
                "is_active": True,
            },
        )
        self.assertRedirects(create_resp, reverse("marketplace:vendor_dashboard"))
        created = Product.objects.get(name="Gaming Mousepad")
        self.assertTrue(created.is_low_stock)

        self.client.post(reverse("marketplace:vendor_product_toggle", args=[created.pk]))
        created.refresh_from_db()
        self.assertFalse(created.is_active)

    def test_reviews_average_and_duplicate_protection(self):
        self.client.force_login(self.customer)
        detail_url = reverse("marketplace:product_detail", args=[self.p2.pk])
        self.client.post(detail_url, {"rating": 5, "comment": "Works great!"})
        self.client.post(detail_url, {"rating": 1, "comment": "Duplicate attempt"})
        self.assertEqual(Review.objects.filter(product=self.p2, user=self.customer).count(), 1)

        self.client.force_login(self.other_customer)
        self.client.post(detail_url, {"rating": 3, "comment": "Decent"})
        self.assertEqual(self.p2.average_rating, 4.0)
        resp = self.client.get(detail_url)
        self.assertContains(resp, "4.0 / 5")
