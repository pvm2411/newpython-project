from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction

from .models import Product, Review, VendorProfile


class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class SignupForm(UserCreationForm):
    ROLE_CHOICES = (
        ("customer", "Customer (Browse, Wishlist & Shop)"),
        ("vendor", "Vendor (Sell Products & Manage Orders)"),
    )

    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    role = forms.ChoiceField(choices=ROLE_CHOICES, initial="customer", widget=forms.RadioSelect)

    # Vendor-only fields (validated when role == 'vendor')
    shop_name = forms.CharField(max_length=150, required=False)
    address = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=False)
    gst_number = forms.CharField(max_length=50, required=False)
    latitude = forms.FloatField(required=False)
    longitude = forms.FloatField(required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "first_name", "last_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name != "role":
                field.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("role") == "vendor":
            if not (cleaned.get("shop_name") or "").strip():
                self.add_error("shop_name", "Shop name is required for vendor accounts.")
            if not (cleaned.get("address") or "").strip():
                self.add_error("address", "Shop address is required for vendor accounts.")
        return cleaned

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data.get("first_name", "")
        user.last_name = self.cleaned_data.get("last_name", "")
        if commit:
            user.save()
            if self.cleaned_data.get("role") == "vendor":
                VendorProfile.objects.create(
                    user=user,
                    shop_name=self.cleaned_data["shop_name"].strip(),
                    address=self.cleaned_data["address"].strip(),
                    gst_number=(self.cleaned_data.get("gst_number") or "").strip(),
                    latitude=self.cleaned_data.get("latitude"),
                    longitude=self.cleaned_data.get("longitude"),
                )
        return user


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ("category", "name", "description", "price", "stock", "image", "is_active")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "is_active":
                field.widget.attrs.setdefault("class", "form-check-input")
            elif name == "category":
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")


class CheckoutForm(forms.Form):
    shipping_address = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control", "placeholder": "House/Flat, Street, City, Pincode"}),
        label="Delivery Address",
    )
    shipping_phone = forms.CharField(
        max_length=20,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "10-digit mobile number"}),
        label="Contact Phone",
    )


class CouponApplyForm(forms.Form):
    code = forms.CharField(
        max_length=40,
        widget=forms.TextInput(
            attrs={"class": "form-control form-control-sm", "placeholder": "Enter coupon code (e.g. TECH10)"}
        ),
    )


class ReviewForm(forms.ModelForm):
    RATING_CHOICES = (
        (5, "5 - Excellent"),
        (4, "4 - Very Good"),
        (3, "3 - Good"),
        (2, "2 - Fair"),
        (1, "1 - Poor"),
    )

    rating = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Review
        fields = ("rating", "comment")
        widgets = {
            "comment": forms.Textarea(
                attrs={"rows": 3, "class": "form-control", "placeholder": "Share your experience with this product..."}
            ),
        }
