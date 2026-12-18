from uuid import uuid4
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.urls import reverse


def image_path(instance, filename):
    return f"images/{uuid4().hex}.jpg"


class User(AbstractUser):
    email = models.EmailField("Электронная почта", unique=True)
    display_name = models.CharField("Имя в профиле", max_length=50)
    avatar = models.ImageField("Аватар", upload_to=image_path, blank=True)
    city = models.CharField("Город", max_length=80, blank=True)
    about = models.TextField("О себе", max_length=1500, blank=True)
    phone = models.CharField("Телефон", max_length=22, blank=True)
    show_phone = models.BooleanField(
        "Показывать телефон авторизованным пользователям", default=False
    )

    @property
    def name(self):
        return self.display_name or self.username

    def get_absolute_url(self):
        return reverse("profile", args=[self.username])

    def __str__(self):
        return self.name

    class Meta:
        constraints = [
            models.UniqueConstraint(models.functions.Lower("email"), name="unique_email_lower"),
            models.UniqueConstraint(
                models.functions.Lower("username"), name="unique_username_lower"
            ),
        ]


class Category(models.Model):
    name = models.CharField("Категория", max_length=60)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=30, default="grid")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Категории"


class Listing(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Активно"
        ARCHIVED = "archived", "В архиве"
        SOLD = "sold", "Продано"
        HIDDEN = "hidden", "Скрыто модератором"

    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="listings")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name="Категория")
    title = models.CharField("Название", max_length=100)
    description = models.TextField("Описание", max_length=7000)
    price = models.PositiveIntegerField("Цена, ₽", default=0)
    negotiable = models.BooleanField("Возможен торг", default=False)
    condition = models.CharField(
        "Состояние", max_length=12, choices=[("used", "Б/у"), ("new", "Новое")], default="used"
    )
    city = models.CharField("Город", max_length=80)
    district = models.CharField("Район или метро", max_length=100, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    buyer = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="purchases"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    views = models.PositiveIntegerField(default=0)

    def get_absolute_url(self):
        return reverse("listing", args=[self.pk])

    @property
    def cover(self):
        return next(iter(self.photos.all()), None)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "category", "city"]),
            models.Index(fields=["status", "price"]),
        ]
        verbose_name = "Объявление"
        verbose_name_plural = "Объявления"

    def __str__(self):
        return self.title


class Photo(models.Model):
    listing = models.ForeignKey(Listing, related_name="photos", on_delete=models.CASCADE)
    image = models.ImageField(upload_to=image_path)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]


class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="favorites")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "listing"], name="unique_favorite")]


class Conversation(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="conversations")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="conversations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["listing", "buyer"], name="unique_conversation")
        ]


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.TextField(max_length=3000, blank=True)
    image = models.ImageField(upload_to=image_path, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(body__gt="") | Q(image__gt=""), name="message_body_or_image"
            )
        ]


class Review(models.Model):
    listing = models.OneToOneField(Listing, on_delete=models.CASCADE, related_name="review")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="written_reviews")
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField("Оценка", choices=[(i, str(i)) for i in range(1, 6)])
    body = models.TextField("Отзыв", max_length=2000)
    reply = models.TextField("Ответ продавца", max_length=1500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name="rating_range")
        ]


class Report(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE)
    reporter = models.ForeignKey(User, on_delete=models.CASCADE)
    reason = models.CharField(
        "Причина",
        max_length=40,
        choices=[
            ("fraud", "Подозрение на мошенничество"),
            ("prohibited", "Запрещённый товар"),
            ("spam", "Спам или дубликат"),
            ("other", "Другое"),
        ],
    )
    details = models.TextField("Подробности", max_length=2000, blank=True)
    resolved = models.BooleanField("Рассмотрена", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["listing", "reporter"], name="unique_report")
        ]
        verbose_name_plural = "Жалобы"


class RateBucket(models.Model):
    key = models.CharField(max_length=64, unique=True)
    hits = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField()
