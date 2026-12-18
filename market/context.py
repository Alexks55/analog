from django.db.models import Q
from .models import Category, Favorite, Message


def common(request):
    return {
        "categories": Category.objects.all(),
        "favorite_ids": set(
            Favorite.objects.filter(user=request.user).values_list("listing_id", flat=True)
        )
        if request.user.is_authenticated
        else set(),
        "unread_count": Message.objects.filter(
            Q(conversation__buyer=request.user) | Q(conversation__listing__seller=request.user),
            read_at__isnull=True,
        )
        .exclude(sender=request.user)
        .count()
        if request.user.is_authenticated
        else 0,
    }
