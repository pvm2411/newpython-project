from django.urls import path

from . import views

app_name = "marketplace"

urlpatterns = [
    # Catalog & Storefronts
    path("", views.home, name="home"),
    path("products/", views.product_list, name="product_list"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("vendors/", views.vendor_list, name="vendor_list"),
    path("vendors/<int:pk>/", views.vendor_detail, name="vendor_detail"),
    # Authentication
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    # Wishlist
    path("wishlist/", views.wishlist_list, name="wishlist_list"),
    path("wishlist/toggle/<int:product_id>/", views.wishlist_toggle, name="wishlist_toggle"),
    # Cart, Coupons & Checkout
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:product_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:product_id>/", views.cart_remove, name="cart_remove"),
    path("cart/coupon/apply/", views.coupon_apply, name="coupon_apply"),
    path("cart/coupon/remove/", views.coupon_remove, name="coupon_remove"),
    path("checkout/", views.checkout, name="checkout"),
    # Orders & Printable Invoice
    path("orders/", views.order_history, name="order_history"),
    path("orders/<int:pk>/", views.order_detail, name="order_detail"),
    path("orders/<int:pk>/status/", views.order_update_status, name="order_update_status"),
    # Vendor Dashboard
    path("vendor/dashboard/", views.vendor_dashboard, name="vendor_dashboard"),
    path("vendor/products/add/", views.vendor_product_create, name="vendor_product_create"),
    path("vendor/products/<int:pk>/edit/", views.vendor_product_edit, name="vendor_product_edit"),
    path("vendor/products/<int:pk>/toggle/", views.vendor_product_toggle, name="vendor_product_toggle"),
]
