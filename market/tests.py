import tempfile
from io import BytesIO
from pathlib import Path
from PIL import Image
from django.test import TestCase, Client, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core import mail
from django.urls import reverse
from .models import User, Listing, Category, Photo, Favorite, Conversation, Message, Review, Report
from .forms import SignupForm


class MarketTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user(
            username="seller",
            email="seller@test.example",
            password="VerySafePass734!",
            display_name="Продавец",
            phone="+7 999 123-45-67",
            show_phone=True,
        )
        cls.buyer = User.objects.create_user(
            username="buyer",
            email="buyer@test.example",
            password="VerySafePass734!",
            display_name="Покупатель",
        )
        cls.stranger = User.objects.create_user(
            username="stranger", email="stranger@test.example", password="VerySafePass734!"
        )
        cls.category = Category.objects.get(slug="home")
        cls.item = Listing.objects.create(
            seller=cls.seller,
            category=cls.category,
            title="Кресло из дерева",
            description="Хорошее состояние",
            price=5000,
            city="Москва",
        )

    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.override = override_settings(MEDIA_ROOT=self.media.name)
        self.override.enable()
        self.addCleanup(self.media.cleanup)
        self.addCleanup(self.override.disable)

    def image(self):
        out = BytesIO()
        Image.new("RGB", (50, 50), "red").save(out, format="PNG")
        return SimpleUploadedFile("photo.png", out.getvalue(), content_type="image/png")

    def payload(self, **kwargs):
        data = {
            "title": "Новая лампа",
            "category": self.category.pk,
            "price": 2000,
            "condition": "used",
            "city": "Москва",
            "description": "Рабочая лампа",
            "photos": self.image(),
        }
        data.update(kwargs)
        return data

    def chat(self):
        conv = Conversation.objects.create(listing=self.item, buyer=self.buyer)
        Message.objects.create(conversation=conv, sender=self.buyer, body="Здравствуйте")
        return conv

    def test_public_pages_and_404(self):
        for path in [
            "/",
            self.item.get_absolute_url(),
            self.seller.get_absolute_url(),
            self.seller.get_absolute_url() + "?tab=archive",
            self.seller.get_absolute_url() + "?tab=reviews",
            "/login/",
            "/join/",
            "/about/",
            "/password/reset/",
        ]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/items/999999/").status_code, 404)

    def test_private_pages_require_login(self):
        for path in ["/new/", "/settings/", "/favorites/", "/messages/"]:
            self.assertEqual(self.client.get(path).status_code, 302)

    def test_cyrillic_search_and_filters(self):
        self.assertContains(self.client.get("/", {"q": "кРеСлО"}), self.item.title)
        self.assertNotContains(self.client.get("/", {"max_price": 1000}), self.item.title)
        self.assertContains(self.client.get("/", {"city": "москва"}), self.item.title)
        response = self.client.get("/", {"min_price": "broken"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.count, 0)
        self.assertContains(self.client.get("/", {"min_price": 9000, "max_price": 1}), "Цена «от»")

    def test_archived_not_in_catalog_but_in_public_profile(self):
        self.item.status = "archived"
        self.item.save()
        self.assertNotContains(self.client.get("/"), self.item.title)
        self.assertContains(
            self.client.get(self.seller.get_absolute_url() + "?tab=archive"), self.item.title
        )

    def test_hidden_not_public(self):
        self.item.status = "hidden"
        self.item.save()
        self.assertEqual(self.client.get(self.item.get_absolute_url()).status_code, 404)
        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(self.item.get_absolute_url()).status_code, 200)

    def test_profile_does_not_expose_private_fields(self):
        response = self.client.get(self.seller.get_absolute_url())
        self.assertNotContains(response, self.seller.email)
        self.assertNotContains(response, self.seller.phone)

    def test_account_creation_password_hash_and_duplicate_email(self):
        data = {
            "username": "newperson",
            "display_name": "Новый",
            "email": "NEW@Test.Example",
            "city": "Москва",
            "password1": "GoodNewPassword883!",
            "password2": "GoodNewPassword883!",
        }
        response = self.client.post("/join/", data)
        self.assertRedirects(response, "/settings/")
        user = User.objects.get(username="newperson")
        self.assertTrue(user.check_password(data["password1"]))
        self.assertEqual(user.email, "new@test.example")
        data.update(username="another", email="new@TEST.example")
        form = SignupForm(data)
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_create_listing_and_reencode_image(self):
        self.client.force_login(self.seller)
        response = self.client.post("/new/", self.payload())
        self.assertEqual(response.status_code, 302)
        item = Listing.objects.get(title="Новая лампа")
        self.assertEqual(item.seller, self.seller)
        self.assertEqual(item.photos.count(), 1)
        with Image.open(item.cover.image.path) as image:
            self.assertEqual(image.format, "JPEG")

    def test_create_listing_with_multiple_photos(self):
        self.client.force_login(self.seller)
        second = self.image()
        second.name = "second.png"
        response = self.client.post(
            "/new/", self.payload(photos=[self.image(), second]), format="multipart"
        )
        self.assertEqual(response.status_code, 302)
        item = Listing.objects.get(title="Новая лампа")
        self.assertEqual(item.photos.count(), 2)
        self.assertEqual(
            [p.position for p in item.photos.all()],
            [0, 1],
        )

    def test_requires_photo_and_rejects_bad_upload(self):
        self.client.force_login(self.seller)
        response = self.client.post("/new/", self.payload(photos=[]))
        self.assertContains(response, "хотя бы одну фотографию")
        response = self.client.post(
            "/new/",
            self.payload(
                photos=SimpleUploadedFile(
                    "hack.svg", b'<svg onload="alert(1)"></svg>', content_type="image/svg+xml"
                )
            ),
        )
        self.assertContains(response, "Не удалось прочитать изображение")
        self.assertFalse(Listing.objects.filter(title="Новая лампа").exists())

    def test_rejects_more_than_eight_photos(self):
        self.client.force_login(self.seller)
        response = self.client.post("/new/", self.payload(photos=[self.image() for _ in range(9)]))
        self.assertContains(response, "не более 8")

    def test_cannot_edit_other_listing_or_change_seller(self):
        self.client.force_login(self.buyer)
        response = self.client.post(
            reverse("listing_edit", args=[self.item.pk]), self.payload(seller=self.buyer.pk)
        )
        self.assertEqual(response.status_code, 404)
        self.item.refresh_from_db()
        self.assertEqual(self.item.seller, self.seller)

    def test_edit_listing_photo_removal_validation(self):
        self.client.force_login(self.seller)
        photo = Photo.objects.create(listing=self.item, image=self.image())
        response = self.client.post(
            reverse("listing_edit", args=[self.item.pk]),
            self.payload(photos=[], delete_photos=[photo.pk]),
        )
        self.assertContains(response, "хотя бы одну фотографию")
        self.assertTrue(Photo.objects.filter(pk=photo.pk).exists())

    def test_archive_restore_and_state_ownership(self):
        url = reverse("listing_state", args=[self.item.pk])
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.post(url, {"status": "archived"}).status_code, 404)
        self.client.force_login(self.seller)
        for state in ["archived", "active"]:
            self.assertEqual(self.client.post(url, {"status": state}).status_code, 302)
            self.item.refresh_from_db()
            self.assertEqual(self.item.status, state)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_favorite_toggle_and_safe_login_return(self):
        url = reverse("favorite", args=[self.item.pk])
        self.assertEqual(self.client.post(url).url, "/login/?next=" + self.item.get_absolute_url())
        self.client.force_login(self.buyer)
        self.assertEqual(
            self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json(), {"saved": True}
        )
        self.assertTrue(Favorite.objects.filter(user=self.buyer, listing=self.item).exists())
        self.assertEqual(
            self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json(), {"saved": False}
        )

    def test_chat_creation_idempotent_and_self_chat_disallowed(self):
        url = reverse("start_chat", args=[self.item.pk])
        self.client.force_login(self.seller)
        self.client.post(url)
        self.assertEqual(Conversation.objects.count(), 0)
        self.client.force_login(self.buyer)
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(Conversation.objects.count(), 1)

    def test_conversation_privacy_send_and_read(self):
        conv = self.chat()
        url = reverse("conversation", args=[conv.pk])
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"body": "hack"}).status_code, 404)
        self.client.force_login(self.seller)
        self.assertContains(self.client.get(url), "Здравствуйте")
        self.assertIsNotNone(conv.messages.first().read_at)
        self.client.post(url, {"body": "Добрый день!", "sender": self.buyer.pk})
        self.assertEqual(conv.messages.last().sender, self.seller)

    def test_message_validation_and_html_escaping(self):
        conv = self.chat()
        url = reverse("conversation", args=[conv.pk])
        self.client.force_login(self.buyer)
        self.assertContains(
            self.client.post(url, {"body": " "}), "Напишите сообщение или прикрепите фотографию"
        )
        self.assertContains(self.client.post(url, {"body": "я" * 3001}), "3000")
        self.client.post(url, {"body": "<script>alert(1)</script>"})
        response = self.client.get(url)
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")

    def test_message_photo_with_caption_and_photo_only(self):
        conv = self.chat()
        url = reverse("conversation", args=[conv.pk])
        self.client.force_login(self.buyer)
        response = self.client.post(url, {"body": "  Вот состояние  ", "image": self.image()})
        self.assertEqual(response.status_code, 302)
        with_caption = conv.messages.last()
        self.assertEqual(with_caption.body, "Вот состояние")
        self.assertTrue(with_caption.image.name.endswith(".jpg"))
        self.assertContains(self.client.get(url), with_caption.image.url)

        self.client.post(url, {"body": "", "image": self.image()})
        photo_only = conv.messages.last()
        self.assertEqual(photo_only.body, "")
        self.assertTrue(photo_only.image)
        self.assertContains(self.client.get(url), photo_only.image.url)
        self.assertContains(self.client.get(reverse("inbox")), "Фотография")

    def test_message_invalid_image_and_cleanup_on_conversation_delete(self):
        conv = self.chat()
        url = reverse("conversation", args=[conv.pk])
        self.client.force_login(self.buyer)
        bad = SimpleUploadedFile("evil.svg", b"<svg onload=alert(1)>", content_type="image/svg+xml")
        before = conv.messages.count()
        self.assertContains(self.client.post(url, {"body": "", "image": bad}), "JPG, PNG или WebP")
        self.assertEqual(conv.messages.count(), before)

        self.client.post(url, {"body": "", "image": self.image()})
        image_path = conv.messages.last().image.path
        self.assertTrue(Path(image_path).exists())
        with self.captureOnCommitCallbacks(execute=True):
            conv.delete()
        self.assertFalse(Path(image_path).exists())

    def test_phone_privacy(self):
        url = reverse("phone", args=[self.item.pk])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.post(url).json()["phone"], self.seller.phone)
        self.seller.show_phone = False
        self.seller.save()
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_sale_and_review_and_reply_full_flow(self):
        self.chat()
        self.client.force_login(self.seller)
        self.assertEqual(
            self.client.post(
                reverse("listing_state", args=[self.item.pk]),
                {"status": "sold", "buyer": self.buyer.pk},
            ).status_code,
            302,
        )
        self.item.refresh_from_db()
        self.assertEqual(self.item.buyer, self.buyer)
        self.client.force_login(self.buyer)
        self.assertEqual(
            self.client.post(
                reverse("review", args=[self.item.pk]), {"rating": 5, "body": "Всё отлично"}
            ).status_code,
            302,
        )
        review = Review.objects.get(listing=self.item)
        self.assertEqual(review.seller, self.seller)
        self.client.post(reverse("review", args=[self.item.pk]), {"rating": 1, "body": "Дубликат"})
        self.assertEqual(Review.objects.count(), 1)
        self.client.force_login(self.seller)
        self.client.post(reverse("review_reply", args=[review.pk]), {"reply": "Спасибо!"})
        review.refresh_from_db()
        self.assertEqual(review.reply, "Спасибо!")

    def test_review_only_confirmed_buyer_and_valid_rating(self):
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.get(reverse("review", args=[self.item.pk])).status_code, 404)
        self.item.status = "sold"
        self.item.buyer = self.buyer
        self.item.save()
        self.assertEqual(
            self.client.post(
                reverse("review", args=[self.item.pk]), {"rating": 6, "body": "Ошибка"}
            ).status_code,
            200,
        )
        self.assertFalse(Review.objects.exists())
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(reverse("review", args=[self.item.pk])).status_code, 404)

    def test_sale_requires_buyer_message_and_sold_is_final(self):
        self.client.force_login(self.seller)
        url = reverse("listing_state", args=[self.item.pk])
        Conversation.objects.create(listing=self.item, buyer=self.buyer)
        self.assertEqual(
            self.client.post(url, {"status": "sold", "buyer": self.buyer.pk}).status_code, 400
        )
        self.assertEqual(self.client.post(url, {"status": "sold", "buyer": "abc"}).status_code, 400)
        self.client.post(url, {"status": "sold"})
        self.client.post(url, {"status": "active"})
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, "sold")

    def test_report_and_unauthorized_reply(self):
        self.client.force_login(self.buyer)
        url = reverse("report", args=[self.item.pk])
        for _ in range(2):
            self.client.post(url, {"reason": "fraud", "details": "Проверить"})
        self.assertEqual(Report.objects.count(), 1)
        review = Review.objects.create(
            listing=self.item, author=self.buyer, seller=self.seller, rating=4, body="Текст"
        )
        self.assertEqual(
            self.client.post(
                reverse("review_reply", args=[review.pk]), {"reply": "Поддельный ответ"}
            ).status_code,
            404,
        )

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_email(self):
        response = self.client.post("/password/reset/", {"email": self.seller.email})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/password/reset/", mail.outbox[0].body)
        self.client.post("/password/reset/", {"email": "unknown@example.test"})
        self.assertEqual(len(mail.outbox), 1)

    def test_csrf_enforced(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.buyer)
        self.assertEqual(client.post(reverse("favorite", args=[self.item.pk])).status_code, 403)

    def test_login_rate_limit(self):
        for _ in range(10):
            self.client.post("/login/", {"username": "none", "password": "wrong"})
        response = self.client.post("/login/", {"username": "none", "password": "wrong"})
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response)

    def test_owner_pages_render(self):
        self.client.force_login(self.seller)
        self.chat()
        for path in [
            "/settings/",
            "/new/",
            "/favorites/",
            "/messages/",
            self.seller.get_absolute_url(),
            self.item.get_absolute_url(),
            reverse("listing_edit", args=[self.item.pk]),
            "/password/change/",
        ]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_removed_photo_file_deleted_after_commit(self):
        from pathlib import Path

        photo = Photo.objects.create(listing=self.item, image=self.image())
        path = Path(photo.image.path)
        self.assertTrue(path.exists())
        with self.captureOnCommitCallbacks(execute=True):
            photo.delete()
        self.assertFalse(path.exists())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_link_changes_password(self):
        import re

        self.client.post("/password/reset/", {"email": self.seller.email})
        url = re.search(r"http://testserver([^\s]+)", mail.outbox[0].body).group(1)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        new_password = "BrandNewPassword992!"
        self.assertEqual(
            self.client.post(
                response.url, {"new_password1": new_password, "new_password2": new_password}
            ).status_code,
            302,
        )
        self.seller.refresh_from_db()
        self.assertTrue(self.seller.check_password(new_password))
