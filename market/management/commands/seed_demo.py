import secrets
from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from market.models import User, Category, Listing, Photo, Conversation, Message, Review, Favorite


class Command(BaseCommand):
    help = "Создать демонстрационный каталог (только DEBUG). Повторный запуск не меняет данные."

    def handle(self, *args, **kwargs):
        if not settings.DEBUG:
            raise CommandError("Демо разрешено только при DEBUG=1.")
        if User.objects.filter(username="demo").exists():
            self.stdout.write("Демонстрационный каталог уже создан.")
            return
        password = secrets.token_urlsafe(12)
        owners = []
        for username, name, city in [
            ("demo", "Александр", "Москва"),
            ("maria", "Мария", "Москва"),
            ("nikita", "Никита", "Санкт-Петербург"),
            ("anna", "Анна", "Казань"),
        ]:
            user = User.objects.create_user(
                username=username,
                password=password if username in ["demo", "maria"] else None,
                email=f"{username}@example.test",
                display_name=name,
                city=city,
                about="Бережно отношусь к вещам. Продаю то, чем больше не пользуюсь. На вопросы отвечу в сообщениях.",
            )
            User.objects.filter(pk=user.pk).update(
                date_joined=timezone.now() - timedelta(days=350 + len(owners) * 71)
            )
            owners.append(user)
        data = [
            ("Кресло для неспешных вечеров", 8500, "home", "chair", 0, "Сокол"),
            ("Фотоаппарат Canon с объективом", 32000, "electronics", "camera", 2, "Петроградская"),
            ("Городской велосипед", 14500, "hobby", "bike", 0, "Аэропорт"),
            ("Беспроводные наушники", 6900, "electronics", "headphones", 1, "Таганская"),
            ("Диван, зелёный велюр", 24000, "home", "sofa", 1, "Таганская"),
            ("Настольная лампа", 2300, "home", "lamp", 3, "Центр"),
            ("Кроссовки Nike, размер 42", 4500, "fashion", "sneakers", 2, "Петроградская"),
            ("Акустическая гитара", 11000, "hobby", "guitar", 2, "Петроградская"),
            ("Смартфон, 128 ГБ", 18000, "electronics", "phone", 0, "Сокол"),
            ("Наручные часы", 5200, "fashion", "watch", 3, "Центр"),
            ("Растение в керамическом кашпо", 900, "home", "plant", 1, "Таганская"),
            ("Ноутбук для работы и учёбы", 39000, "electronics", "laptop", 0, "Сокол"),
        ]
        descriptions = [
            "Удобное кресло в хорошем состоянии. Ткань без пятен, ножки крепкие. Продаю после переезда.\n\nМожно посмотреть вечером в будни. Самовывоз, помогу вынести.",
            "Исправная камера для первых серьёзных снимков. В комплекте объектив, аккумулятор и зарядка. Всё можно проверить при встрече.",
            "Велосипед для города. Тормоза и переключатели настроены, колёса ровные. Есть следы обычного использования.",
            "Хороший звук, мягкие амбушюры. Аккумулятор держит заряд. Кабель в комплекте.",
            "Компактный диван для гостиной. Обивка чистая, без запахов. Дома нет животных.",
            "Лампа с тёплым светом. Работает без нареканий. Подойдёт для рабочего стола.",
            "Носил несколько раз, размер немного не подошёл. Коробка сохранилась. Можно примерить при встрече.",
            "Недавно заменены струны. Гриф ровный. В комплекте мягкий чехол.",
            "Телефон в рабочем состоянии. Экран целый. Отвяжу аккаунты и сброшу настройки при покупателе.",
            "Аккуратные часы на каждый день. Механизм работает. Продаю, потому что редко ношу.",
            "Здоровое комнатное растение вместе с кашпо. Расскажу, как ухаживать.",
            "Ноутбук в хорошем состоянии. Подойдёт для документов, браузера и учёбы. Зарядное устройство в комплекте.",
        ]

        def add_photo(obj, name):
            path = Path(settings.BASE_DIR) / "static" / "demo" / f"{name}.jpg"
            if path.exists():
                Photo.objects.create(
                    listing=obj, image=ContentFile(path.read_bytes(), name=f"{name}.jpg")
                )

        items = []
        for i, (title, price, cat, photo, owner, district) in enumerate(data):
            obj = Listing.objects.create(
                seller=owners[owner],
                category=Category.objects.get(slug=cat),
                title=title,
                price=price,
                city=owners[owner].city,
                district=district,
                description=descriptions[i],
                negotiable=i % 3 == 0,
                condition="new" if i == 5 else "used",
            )
            Listing.objects.filter(pk=obj.pk).update(
                created_at=timezone.now() - timedelta(hours=i * 4)
            )
            add_photo(obj, photo)
            items.append(obj)
        archived = Listing.objects.create(
            seller=owners[0],
            category=Category.objects.get(slug="home"),
            title="Кресло для чтения",
            price=6000,
            city="Москва",
            description="Продано. Спасибо за интерес!",
            status="sold",
            buyer=owners[1],
        )
        add_photo(archived, "chair")
        Review.objects.create(
            listing=archived,
            author=owners[1],
            seller=owners[0],
            rating=5,
            body="Всё как на фотографиях. Быстро договорились, Александр помог донести кресло до машины. Спасибо!",
            reply="Мария, спасибо! Пусть служит долго.",
        )
        conv = Conversation.objects.create(listing=items[0], buyer=owners[1])
        Message.objects.create(
            conversation=conv,
            sender=owners[1],
            body="Здравствуйте! Кресло ещё продаётся? Можно посмотреть в выходные?",
        )
        Message.objects.create(
            conversation=conv,
            sender=owners[0],
            body="Здравствуйте! Да, продаётся. В субботу после 12 буду дома, приезжайте.",
        )
        Favorite.objects.create(user=owners[0], listing=items[3])
        Favorite.objects.create(user=owners[0], listing=items[7])
        (Path(settings.BASE_DIR) / "DEMO.md").write_text(
            f"# Локальные демонстрационные аккаунты\n\nНикнеймы: `demo` (Александр), `maria` (Мария).\n\nПароль для обоих: `{password}`\n\nВымышленные профили и объявления для проверки интерфейса. Аккаунты без доступа к админке. Не используйте эту базу при публичном запуске.\n"
        )
        self.stdout.write(self.style.SUCCESS("Каталог создан. Данные для входа в DEMO.md."))
