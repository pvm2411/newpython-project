from .cart import get_cart_count
from .models import VendorProfile, WishlistItem


def marketplace_context(request):
    """Provide navbar cart count, wishlist count, and vendor role flag to templates."""
    is_vendor = False
    wishlist_count = 0
    if getattr(request, "user", None) and request.user.is_authenticated:
        is_vendor = VendorProfile.objects.filter(user=request.user).exists()
        wishlist_count = WishlistItem.objects.filter(user=request.user).count()

    return {
        "cart_item_count": get_cart_count(request.session),
        "wishlist_count": wishlist_count,
        "is_vendor": is_vendor,
    }
