from django.contrib import admin
from django.utils.html import format_html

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

admin.site.site_header = "TechBazaar Administration"
admin.site.site_title = "TechBazaar Admin"
admin.site.index_title = "TechBazaar Marketplace Management"


class LowStockFilter(admin.SimpleListFilter):
    title = "stock level"
    parameter_name = "stock_level"

    def lookups(self, request, model_admin):
        return [
            ("out", "Out of Stock (0)"),
            ("low", f"Low Stock (1-{Product.LOW_STOCK_THRESHOLD})"),
            ("healthy", f"In Stock (> {Product.LOW_STOCK_THRESHOLD})"),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if val == "out":
            return queryset.filter(stock=0)
        if val == "low":
            return queryset.filter(stock__gt=0, stock__lte=Product.LOW_STOCK_THRESHOLD)
        if val == "healthy":
            return queryset.filter(stock__gt=Product.LOW_STOCK_THRESHOLD)
        return queryset


@admin.register(VendorProfile)
class VendorProfileAdmin(admin.ModelAdmin):
    list_display = ("shop_name", "user", "gst_number", "created_at")
    search_fields = ("shop_name", "user__username", "user__email", "gst_number", "address")
    list_filter = ("created_at",)
    autocomplete_fields = ("user",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    list_filter = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "vendor",
        "category",
        "price",
        "stock",
        "stock_status",
        "is_active",
        "created_at",
    )
    search_fields = ("name", "description", "vendor__shop_name", "category__name")
    list_filter = ("is_active", LowStockFilter, "category", "vendor", "created_at")
    list_editable = ("price", "stock", "is_active")

    @admin.display(description="Stock Alert")
    def stock_status(self, obj):
        if obj.stock == 0:
            return format_html(
                '<span style="color:#b91c1c;font-weight:600;">Out of Stock</span>'
            )
        if obj.stock <= Product.LOW_STOCK_THRESHOLD:
            return format_html(
                '<span style="color:#b45309;font-weight:600;">Low Stock ({})</span>',
                obj.stock,
            )
        return format_html(
            '<span style="color:#15803d;font-weight:600;">In Stock ({})</span>',
            obj.stock,
        )


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 1


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer",
        "subtotal_amount",
        "discount_amount",
        "total_amount",
        "coupon",
        "status",
        "created_at",
    )
    search_fields = ("id", "customer__username", "customer__email", "coupon__code")
    list_filter = ("status", "created_at")
    list_editable = ("status",)
    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "product", "quantity", "price")
    search_fields = ("order__id", "order__customer__username", "product__name")
    list_filter = ("order__status", "product__category")


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "discount_type",
        "discount_value",
        "min_order_amount",
        "is_active",
        "valid_from",
        "valid_until",
    )
    search_fields = ("code",)
    list_filter = ("discount_type", "is_active", "created_at")
    list_editable = ("is_active",)


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__username", "product__name")
    list_filter = ("created_at",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "created_at")
    search_fields = ("product__name", "user__username", "comment")
    list_filter = ("rating", "created_at")
