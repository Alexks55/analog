import hashlib
from django.conf import settings
from datetime import timedelta
from functools import wraps
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, F, Avg
from django.db.models.functions import Lower
from django.urls import reverse
from django.http import HttpResponse, JsonResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import (
    User,
    Category,
    Listing,
    Photo,
    Favorite,
    Conversation,
    Review,
    Report,
    RateBucket,
)
from .forms import (
    SignupForm,
    ProfileForm,
    ListingForm,
    MessageForm,
    ReviewForm,
    ReportForm,
    SearchForm,
)


def limited(scope, limit, seconds=60):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method == "POST":
                remote = request.META.get("REMOTE_ADDR", "unknown")
                if settings.TRUST_PROXY and remote in ("127.0.0.1", "::1"):
                    remote = request.META.get("HTTP_X_REAL_IP", remote)
                identity = str(request.user.pk) if request.user.is_authenticated else remote
                key = hashlib.sha256(f"{scope}:{identity}".encode()).hexdigest()
                with transaction.atomic():
                    bucket, _ = RateBucket.objects.get_or_create(
                        key=key, defaults={"started_at": timezone.now()}
                    )
                    bucket = RateBucket.objects.select_for_update().get(pk=bucket.pk)
                    if bucket.started_at < timezone.now() - timedelta(seconds=seconds):
                        bucket.hits = 0
                        bucket.started_at = timezone.now()
                    if bucket.hits >= limit:
                        response = render(
                            request,
                            "market/error.html",
                            {
                                "title": "Немного подождите",
                                "detail": "Слишком много попыток. Попробуйте через минуту.",
                            },
                            status=429,
                        )
                        response["Retry-After"] = str(seconds)
                        return response
                    bucket.hits += 1
                    bucket.save()
            return view(request, *args, **kwargs)

        return wrapped

    return decorate


def action_login(view):
    @wraps(view)
    def wrapped(request, pk, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(reverse("login") + "?next=" + reverse("listing", args=[pk]))
        return view(request, pk, *args, **kwargs)

    return wrapped


def cards():
    return Listing.objects.select_related("seller", "category").prefetch_related("photos")


def page(request, qs, size=12):
    return Paginator(qs, size).get_page(request.GET.get("page"))


def home(request):
    form = SearchForm(request.GET)
    qs = (
        cards()
        .filter(status=Listing.Status.ACTIVE, seller__is_active=True)
        .annotate(
            title_lower=Lower("title"),
            description_lower=Lower("description"),
            city_lower=Lower("city"),
        )
    )
    if form.is_valid():
        d = form.cleaned_data
        if d["q"]:
            qs = qs.filter(
                Q(title_lower__contains=d["q"].lower())
                | Q(description_lower__contains=d["q"].lower())
            )
        if d["category"]:
            qs = qs.filter(category__slug=d["category"])
        if d["city"]:
            qs = qs.filter(city_lower=d["city"].lower())
        if d["min_price"] is not None:
            qs = qs.filter(price__gte=d["min_price"])
        if d["max_price"] is not None:
            qs = qs.filter(price__lte=d["max_price"])
        if d["condition"]:
            qs = qs.filter(condition=d["condition"])
        qs = qs.order_by(
            {"cheap": "price", "expensive": "-price"}.get(d["sort"], "-created_at"), "-id"
        )
    else:
        qs = qs.none()
    return render(
        request,
        "market/home.html",
        {
            "page_obj": page(request, qs),
            "search_form": form,
            "cities": Listing.objects.filter(status="active")
            .order_by("city")
            .values_list("city", flat=True)
            .distinct(),
            "filtered": any(
                request.GET.get(k)
                for k in ["q", "category", "city", "condition", "min_price", "max_price"]
            ),
            "selected_category": Category.objects.filter(slug=request.GET.get("category")).first(),
        },
    )


@limited("signup", 5)
def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("profile_edit")
    return render(
        request,
        "market/form.html",
        {
            "form": form,
            "title": "Создать аккаунт",
            "subtitle": "Сохраняйте находки, общайтесь и продавайте.",
            "submit": "Зарегистрироваться",
            "kind": "signup",
        },
    )


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Профиль обновлён.")
        return redirect(request.user)
    return render(
        request,
        "market/form.html",
        {
            "form": form,
            "title": "Настройки профиля",
            "submit": "Сохранить изменения",
            "kind": "settings",
        },
    )


def profile(request, username):
    person = get_object_or_404(User, username=username, is_active=True)
    tab = request.GET.get("tab", "active")
    listings = cards().filter(seller=person)
    archive_states = (
        ["archived", "sold", "hidden"] if request.user == person else ["archived", "sold"]
    )
    if tab == "archive":
        listings = listings.filter(status__in=archive_states)
    else:
        listings = listings.filter(status="active")
    reviews = person.reviews.select_related("author", "listing")
    return render(
        request,
        "market/profile.html",
        {
            "person": person,
            "tab": tab,
            "page_obj": page(request, reviews if tab == "reviews" else listings),
            "review_count": reviews.count(),
            "rating": reviews.aggregate(value=Avg("rating"))["value"],
            "active_count": person.listings.filter(status="active").count(),
            "archive_count": person.listings.filter(status__in=archive_states).count(),
        },
    )


def listing(request, pk):
    item = get_object_or_404(cards(), pk=pk)
    if item.status == "hidden" and request.user != item.seller:
        raise Http404
    key = f"viewed_{pk}"
    if request.user != item.seller and not request.session.get(key):
        Listing.objects.filter(pk=pk).update(views=F("views") + 1)
        request.session[key] = True
        item.views += 1
    reviewable = (
        request.user.is_authenticated
        and item.buyer_id == request.user.pk
        and item.status == "sold"
        and not Review.objects.filter(listing=item).exists()
    )
    return render(
        request,
        "market/listing.html",
        {
            "item": item,
            "rating": item.seller.reviews.aggregate(value=Avg("rating"))["value"],
            "review_count": item.seller.reviews.count(),
            "related": cards().filter(category=item.category, status="active").exclude(pk=pk)[:4],
            "buyers": item.conversations.select_related("buyer")
            .filter(messages__sender=F("buyer"))
            .distinct()
            if request.user == item.seller
            else [],
            "reviewable": reviewable,
        },
    )


@login_required
@limited("publish", 12)
def listing_edit(request, pk=None):
    item = get_object_or_404(Listing, pk=pk, seller=request.user) if pk else None
    if item and item.status == "hidden":
        return render(
            request,
            "market/error.html",
            {"title": "Объявление скрыто", "detail": "Для изменения обратитесь к администратору."},
            status=403,
        )
    form = ListingForm(
        request.POST or None,
        request.FILES or None,
        instance=item,
        initial={"city": request.user.city} if not item else None,
    )
    if request.method == "POST" and form.is_valid():
        existing = list(item.photos.all()) if item else []
        delete_ids = set(request.POST.getlist("delete_photos"))
        keep = [p for p in existing if str(p.pk) not in delete_ids]
        uploads = form.cleaned_data["photos"]
        if not keep and not uploads:
            form.add_error("photos", "Добавьте хотя бы одну фотографию.")
        elif len(keep) + len(uploads) > 8:
            form.add_error("photos", "В объявлении может быть не более 8 фотографий.")
        else:
            with transaction.atomic():
                obj = form.save(commit=False)
                obj.seller = request.user
                obj.save()
                for p in existing:
                    if str(p.pk) in delete_ids:
                        p.delete()
                for i, photo in enumerate(uploads):
                    Photo.objects.create(listing=obj, image=photo, position=max((p.position for p in keep), default=-1) + 1 + i)
            messages.success(
                request, "Изменения сохранены." if item else "Объявление опубликовано."
            )
            return redirect(obj)
    return render(
        request,
        "market/form.html",
        {
            "form": form,
            "title": "Редактировать объявление" if item else "Новое объявление",
            "subtitle": "Хорошие фотографии и подробности помогут найти покупателя.",
            "submit": "Сохранить" if item else "Опубликовать",
            "item": item,
            "kind": "listing",
        },
    )


@action_login
@require_POST
def listing_state(request, pk):
    with transaction.atomic():
        item = get_object_or_404(Listing.objects.select_for_update(), pk=pk, seller=request.user)
        if item.status == "hidden":
            return HttpResponse(status=403)
        state = request.POST.get("status")
        if state not in ["active", "archived", "sold"]:
            return HttpResponse(status=400)
        if state == "sold":
            if item.status != "active":
                return HttpResponse(status=400)
            buyer_id = request.POST.get("buyer")
            if buyer_id:
                if not buyer_id.isdigit():
                    return HttpResponse(status=400)
                conv = get_object_or_404(Conversation, listing=item, buyer_id=buyer_id)
                if not conv.messages.filter(sender=conv.buyer).exists():
                    return HttpResponse(status=400)
                item.buyer = conv.buyer
            else:
                item.buyer = None
        elif item.status == "sold":
            messages.error(
                request, "Проданную вещь нельзя опубликовать заново. Создайте новое объявление."
            )
            return redirect(item)
        item.status = state
        item.save()
    messages.success(request, "Объявление обновлено.")
    return redirect(item)


@action_login
@require_POST
def favorite(request, pk):
    item = get_object_or_404(Listing, pk=pk)
    if item.status == "hidden":
        return HttpResponse(status=404)
    obj, created = Favorite.objects.get_or_create(user=request.user, listing=item)
    if not created:
        obj.delete()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"saved": created})
    return redirect("favorites")


@login_required
def favorites(request):
    return render(
        request,
        "market/collection.html",
        {
            "title": "Избранное",
            "subtitle": "Вещи, к которым хочется вернуться.",
            "page_obj": page(
                request, cards().filter(favorites__user=request.user).exclude(status="hidden")
            ),
        },
    )


@action_login
@require_POST
@limited("start_chat", 20)
def start_chat(request, pk):
    item = get_object_or_404(Listing, pk=pk, status="active")
    if item.seller == request.user:
        return redirect(item)
    conv, _ = Conversation.objects.get_or_create(listing=item, buyer=request.user)
    return redirect("conversation", pk=conv.pk)


@login_required
@limited("message", 30)
def inbox(request, pk=None):
    threads = (
        Conversation.objects.filter(Q(buyer=request.user) | Q(listing__seller=request.user))
        .select_related("buyer", "listing__seller")
        .prefetch_related("listing__photos", "messages")
    )
    active = get_object_or_404(threads, pk=pk) if pk else None
    error = None
    if active:
        if request.method == "POST":
            form = MessageForm(request.POST, request.FILES)
            if active.listing.status == "hidden":
                error = "Переписка по скрытому объявлению приостановлена."
            elif form.is_valid():
                message = form.save(commit=False)
                message.conversation = active
                message.sender = request.user
                message.save()
                Conversation.objects.filter(pk=active.pk).update(updated_at=timezone.now())
                return redirect("conversation", pk=active.pk)
            else:
                error = " ".join(
                    msg for messages in form.errors.values() for msg in messages
                )
        active.messages.exclude(sender=request.user).filter(read_at__isnull=True).update(
            read_at=timezone.now()
        )
    return render(
        request,
        "market/inbox.html",
        {
            "threads": threads,
            "active": active,
            "chat_messages": active.messages.select_related("sender") if active else [],
            "chat_error": error,
        },
    )


@action_login
@require_POST
def phone(request, pk):
    item = get_object_or_404(Listing, pk=pk, status="active", seller__show_phone=True)
    return JsonResponse({"phone": item.seller.phone})


@login_required
@limited("review", 5)
def review(request, pk):
    item = get_object_or_404(Listing, pk=pk, buyer=request.user, status="sold")
    if Review.objects.filter(listing=item).exists():
        return redirect(item.seller)
    form = ReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            Listing.objects.select_for_update().get(pk=item.pk)
            if not Review.objects.filter(listing=item).exists():
                obj = form.save(commit=False)
                obj.author = request.user
                obj.seller = item.seller
                obj.listing = item
                obj.save()
        messages.success(request, "Спасибо! Отзыв опубликован.")
        return redirect(item.seller.get_absolute_url() + "?tab=reviews")
    return render(
        request,
        "market/form.html",
        {
            "title": "Как прошла покупка?",
            "subtitle": item.title,
            "form": form,
            "submit": "Оставить отзыв",
        },
    )


@login_required
@require_POST
def review_reply(request, pk):
    obj = get_object_or_404(Review, pk=pk, seller=request.user)
    reply = request.POST.get("reply", "").strip()
    if not 1 <= len(reply) <= 1500:
        messages.error(request, "Ответ должен содержать от 1 до 1500 символов.")
    else:
        obj.reply = reply
        obj.save(update_fields=["reply"])
    return redirect(request.user.get_absolute_url() + "?tab=reviews")


@login_required
@limited("report", 5)
def report(request, pk):
    item = get_object_or_404(Listing, pk=pk)
    if item.seller == request.user:
        return redirect(item)
    form = ReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        Report.objects.get_or_create(
            listing=item, reporter=request.user, defaults=form.cleaned_data
        )
        messages.success(request, "Жалоба отправлена на рассмотрение.")
        return redirect(item)
    return render(
        request,
        "market/form.html",
        {
            "form": form,
            "title": "Пожаловаться на объявление",
            "subtitle": item.title,
            "submit": "Отправить жалобу",
        },
    )


def info(request):
    return render(request, "market/info.html")
