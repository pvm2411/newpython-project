from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction

from marketplace.models import Category, Coupon, Product, Review, VendorProfile

SEED_IMAGES_DIR = Path(__file__).resolve().parents[2] / "seed_images"


USERS_DATA = [
    {"username": "vendor_raj", "email": "raj@techbazaar.local", "first_name": "Raj"},
    {"username": "vendor_priya", "email": "priya@techbazaar.local", "first_name": "Priya"},
    {"username": "vendor_amit", "email": "amit@techbazaar.local", "first_name": "Amit"},
    {"username": "customer_kiran", "email": "kiran@techbazaar.local", "first_name": "Kiran"},
    {"username": "customer_neha", "email": "neha@techbazaar.local", "first_name": "Neha"},
]

VENDORS_DATA = [
    {
        "username": "vendor_raj",
        "shop_name": "Raj Electronics",
        "address": "Main Bazaar, Gandhinagar",
        "gst_number": "",
    },
    {
        "username": "vendor_priya",
        "shop_name": "Priya Tech Hub",
        "address": "Infocity, Gandhinagar",
        "gst_number": "",
    },
    {
        "username": "vendor_amit",
        "shop_name": "Amit Gadgets",
        "address": "CG Road, Ahmedabad",
        "gst_number": "",
    },
]

CATEGORIES_DATA = [
    {"name": "Smartphones", "slug": "smartphones"},
    {"name": "Laptops", "slug": "laptops"},
    {"name": "Audio & Headphones", "slug": "audio-headphones"},
    {"name": "Accessories", "slug": "accessories"},
    {"name": "Smartwatches", "slug": "smartwatches"},
]

PRODUCTS_DATA = [
    {
        "vendor": "vendor_raj",
        "category": "smartphones",
        "name": "OnePlus Nord CE 4 5G",
        "description": "6.7-inch 120Hz AMOLED display, Snapdragon 7 Gen 3, 5500mAh battery with 100W fast charging.",
        "price": Decimal("24999.00"),
        "stock": 25,
        "image_file": "oneplus-nord-ce4.png",
    },
    {
        "vendor": "vendor_raj",
        "category": "laptops",
        "name": "ASUS Vivobook 15 Intel Core i5",
        "description": "15.6-inch FHD anti-glare laptop with 16GB RAM, 512GB NVMe SSD, and backlit keyboard.",
        "price": Decimal("52999.00"),
        "stock": 12,
        "image_file": "asus-vivobook-15.png",
    },
    {
        "vendor": "vendor_raj",
        "category": "audio-headphones",
        "name": "Sony WH-CH720N Wireless ANC Headphones",
        "description": "Lightweight noise-cancelling over-ear headphones with 35-hour battery life and multipoint pairing.",
        "price": Decimal("9990.00"),
        "stock": 18,
        "image_file": "sony-wh-ch720n.png",
    },
    {
        "vendor": "vendor_raj",
        "category": "accessories",
        "name": "Anker 65W GaN 3-Port Fast Charger",
        "description": "Compact USB-C PD + USB-A wall adapter capable of charging laptops, tablets, and phones simultaneously.",
        "price": Decimal("3299.00"),
        "stock": 40,
        "image_file": "anker-65w-gan.png",
    },
    {
        "vendor": "vendor_priya",
        "category": "smartphones",
        "name": "Samsung Galaxy A55 5G",
        "description": "Super AMOLED 120Hz display, 50MP OIS triple camera, IP67 water resistance, and metal frame.",
        "price": Decimal("38999.00"),
        "stock": 16,
        "image_file": "samsung-galaxy-a55.png",
    },
    {
        "vendor": "vendor_priya",
        "category": "laptops",
        "name": "Lenovo IdeaPad Slim 5 Ryzen 7",
        "description": "14-inch WUXGA IPS display, AMD Ryzen 7 processor, 16GB RAM, and 512GB SSD for productivity.",
        "price": Decimal("64999.00"),
        "stock": 10,
        "image_file": "lenovo-ideapad-slim5.png",
    },
    {
        "vendor": "vendor_priya",
        "category": "smartwatches",
        "name": "Amazfit GTR 4 AMOLED Smartwatch",
        "description": "Dual-band GPS, Bluetooth calling, 150+ sports modes, and up to 14 days of battery life.",
        "price": Decimal("14999.00"),
        "stock": 22,
        "image_file": "amazfit-gtr4.png",
    },
    {
        "vendor": "vendor_priya",
        "category": "accessories",
        "name": "Logitech MX Master 3S Wireless Mouse",
        "description": "Ergonomic productivity mouse with 8000 DPI sensor, quiet clicks, and MagSpeed electromagnetic wheel.",
        "price": Decimal("8995.00"),
        "stock": 30,
        "image_file": "logitech-mx-master-3s.png",
    },
    {
        "vendor": "vendor_amit",
        "category": "smartphones",
        "name": "Redmi Note 13 Pro 5G",
        "description": "200MP OIS camera, 1.5K curved AMOLED screen, and 67W turbo charging for everyday performance.",
        "price": Decimal("23999.00"),
        "stock": 28,
        "image_file": "redmi-note-13-pro.png",
    },
    {
        "vendor": "vendor_amit",
        "category": "audio-headphones",
        "name": "boAt Nirvana Ion ANC Earbuds",
        "description": "True wireless earbuds with 32dB active noise cancellation, crystal bionic sound, and 120H playback.",
        "price": Decimal("2499.00"),
        "stock": 50,
        "image_file": "boat-nirvana-ion.png",
    },
    {
        "vendor": "vendor_amit",
        "category": "smartwatches",
        "name": "Noise ColorFit Pro 5 Max",
        "description": "1.96-inch AMOLED display, VO2 max tracking, BT calling, and quick-reply notifications.",
        "price": Decimal("4499.00"),
        "stock": 35,
        "image_file": "noise-colorfit-pro5.png",
    },
    {
        "vendor": "vendor_amit",
        "category": "accessories",
        "name": "Portronics 20000mAh 22.5W Power Bank",
        "description": "High-capacity dual-output power bank with Type-C PD fast charging and LED battery indicator.",
        "price": Decimal("1499.00"),
        "stock": 45,
        "image_file": "portronics-20000mah.png",
    },
]


class Command(BaseCommand):
    help = "Idempotently seed sample users, vendor profiles, categories, and products for TechBazaar."

    @transaction.atomic
    def handle(self, *args, **options):
        users_by_username = {}
        users_created = 0
        for spec in USERS_DATA:
            user, created = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "first_name": spec["first_name"],
                },
            )
            if created:
                user.set_password("password123")
                user.save(update_fields=["password"])
                users_created += 1
            users_by_username[user.username] = user

        vendors_by_username = {}
        vendors_created = 0
        for spec in VENDORS_DATA:
            vendor, created = VendorProfile.objects.get_or_create(
                user=users_by_username[spec["username"]],
                defaults={
                    "shop_name": spec["shop_name"],
                    "address": spec["address"],
                    "gst_number": spec["gst_number"],
                    "latitude": None,
                    "longitude": None,
                },
            )
            if created:
                vendors_created += 1
            vendors_by_username[spec["username"]] = vendor

        categories_by_slug = {}
        categories_created = 0
        for spec in CATEGORIES_DATA:
            category, created = Category.objects.get_or_create(
                slug=spec["slug"],
                defaults={"name": spec["name"]},
            )
            if created:
                categories_created += 1
            categories_by_slug[category.slug] = category

        products_by_name = {}
        products_created = 0
        images_attached = 0
        for spec in PRODUCTS_DATA:
            product, created = Product.objects.get_or_create(
                vendor=vendors_by_username[spec["vendor"]],
                name=spec["name"],
                defaults={
                    "category": categories_by_slug[spec["category"]],
                    "description": spec["description"],
                    "price": spec["price"],
                    "stock": spec["stock"],
                    "is_active": True,
                },
            )
            if created:
                products_created += 1
            products_by_name[product.name] = product

            image_path = SEED_IMAGES_DIR / spec["image_file"]
            if not product.image and image_path.is_file():
                with image_path.open("rb") as fh:
                    product.image.save(spec["image_file"], File(fh), save=True)
                images_attached += 1

        coupons_created = 0
        for spec in [
            {
                "code": "TECH10",
                "discount_type": Coupon.DiscountType.PERCENT,
                "discount_value": Decimal("10.00"),
                "min_order_amount": Decimal("2000.00"),
            },
            {
                "code": "SAVE500",
                "discount_type": Coupon.DiscountType.FLAT,
                "discount_value": Decimal("500.00"),
                "min_order_amount": Decimal("5000.00"),
            },
        ]:
            _, created = Coupon.objects.get_or_create(
                code=spec["code"],
                defaults={
                    "discount_type": spec["discount_type"],
                    "discount_value": spec["discount_value"],
                    "min_order_amount": spec["min_order_amount"],
                    "is_active": True,
                },
            )
            if created:
                coupons_created += 1

        reviews_created = 0
        for spec in [
            {
                "product_name": "OnePlus Nord CE 4 5G",
                "username": "customer_kiran",
                "rating": 5,
                "comment": "Super fast charging and smooth 120Hz AMOLED display!",
            },
            {
                "product_name": "Sony WH-CH720N Wireless ANC Headphones",
                "username": "customer_neha",
                "rating": 4,
                "comment": "Very comfortable for long work sessions with solid ANC.",
            },
        ]:
            product = products_by_name.get(spec["product_name"])
            reviewer = users_by_username.get(spec["username"])
            if product and reviewer:
                _, created = Review.objects.get_or_create(
                    product=product,
                    user=reviewer,
                    defaults={"rating": spec["rating"], "comment": spec["comment"]},
                )
                if created:
                    reviews_created += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Seed complete: "
                f"{users_created} users created, "
                f"{vendors_created} vendor profiles created, "
                f"{categories_created} categories created, "
                f"{products_created} products created, "
                f"{images_attached} product images attached, "
                f"{coupons_created} coupons created, "
                f"{reviews_created} reviews created."
            )
        )
