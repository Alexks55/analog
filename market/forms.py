import re
from io import BytesIO
from uuid import uuid4
from PIL import Image, ImageOps, UnidentifiedImageError
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.files.base import ContentFile
from .models import User, Listing, Message, Review, Report


def clean_image(upload):
    if upload.size > 8 * 1024 * 1024:
        raise forms.ValidationError("Размер одной фотографии — до 8 МБ.")
    try:
        im = Image.open(upload)
        if im.format not in ("JPEG", "PNG", "WEBP"):
            raise forms.ValidationError("Загрузите JPG, PNG или WebP.")
        if im.width * im.height > 25000000:
            raise forms.ValidationError("Фотография слишком большая: максимум 25 мегапикселей.")
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1800, 1800))
        out = BytesIO()
        im.save(out, format="JPEG", quality=87)
        return ContentFile(out.getvalue(), name=f"{uuid4().hex}.jpg")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise forms.ValidationError("Не удалось прочитать изображение.")


class SignupForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["username", "display_name", "email", "city", "password1", "password2"]
        labels = {
            "username": "Никнейм",
            "display_name": "Ваше имя",
            "email": "Электронная почта",
            "city": "Город",
        }
        help_texts = {
            "username": "Латинские буквы, цифры и знак подчёркивания. От 3 до 30 символов."
        }

    def clean_username(self):
        value = self.cleaned_data["username"].lower()
        if not re.fullmatch(r"[a-z0-9_]{3,30}", value):
            raise forms.ValidationError("От 3 до 30 латинских букв, цифр или знаков _.")
        if User.objects.filter(username__iexact=value).exists():
            raise forms.ValidationError("Этот никнейм уже занят.")
        return value

    def clean_email(self):
        value = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=value).exists():
            raise forms.ValidationError("Этот email уже используется.")
        return value


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["display_name", "avatar", "city", "about", "phone", "show_phone"]
        widgets = {"about": forms.Textarea(attrs={"rows": 4})}

    def clean_avatar(self):
        f = self.cleaned_data.get("avatar")
        return clean_image(f) if f and hasattr(f, "content_type") else f

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        if value and not re.fullmatch(r"\+?[\d\s()\-]{7,22}", value):
            raise forms.ValidationError("Проверьте номер телефона.")
        return value


class MultiInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultiImages(forms.FileField):
    widget = MultiInput

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else ([data] if data else [])
        if len(files) > 8:
            raise forms.ValidationError("Можно добавить не более 8 фотографий.")
        return [clean_image(f) for f in files]


class ListingForm(forms.ModelForm):
    photos = MultiImages(
        label="Фотографии",
        required=False,
        help_text="До 8 фотографий, каждая до 8 МБ. JPG, PNG или WebP. Можно выбирать по одной — они добавятся к уже выбранным.",
        widget=MultiInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )

    class Meta:
        model = Listing
        fields = [
            "title",
            "category",
            "price",
            "negotiable",
            "condition",
            "city",
            "district",
            "description",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 7}),
            "price": forms.NumberInput(attrs={"min": 0, "max": 999999999}),
        }

    def clean_price(self):
        price = self.cleaned_data["price"]
        if price > 999999999:
            raise forms.ValidationError("Максимальная цена — 999 999 999 ₽.")
        return price


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ["body", "image"]

    def clean_image(self):
        f = self.cleaned_data.get("image")
        return clean_image(f) if f and hasattr(f, "content_type") else f

    def clean(self):
        cleaned = super().clean()
        body = (cleaned.get("body") or "").strip()
        cleaned["body"] = body
        if not body and not cleaned.get("image"):
            raise forms.ValidationError("Напишите сообщение или прикрепите фотографию.")
        return cleaned


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 5})}


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ["reason", "details"]
        widgets = {"details": forms.Textarea(attrs={"rows": 4})}


class SearchForm(forms.Form):
    q = forms.CharField(max_length=100, required=False)
    category = forms.CharField(max_length=60, required=False)
    city = forms.CharField(max_length=80, required=False)
    min_price = forms.IntegerField(min_value=0, max_value=999999999, required=False)
    max_price = forms.IntegerField(min_value=0, max_value=999999999, required=False)
    condition = forms.ChoiceField(
        choices=[("", "Любое"), ("used", "Б/у"), ("new", "Новое")], required=False
    )
    sort = forms.ChoiceField(
        choices=[("", "Сначала новые"), ("cheap", "Дешевле"), ("expensive", "Дороже")],
        required=False,
    )

    def clean(self):
        d = super().clean()
        if (
            d.get("min_price") is not None
            and d.get("max_price") is not None
            and d["min_price"] > d["max_price"]
        ):
            raise forms.ValidationError("Цена «от» не должна быть больше цены «до».")
        return d
