from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Category, Listing, Photo, Review, Report


@admin.register(User)
class AccountAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Профиль", {"fields": ("display_name", "avatar", "city", "about", "phone", "show_phone")}),
    )


class PhotoInline(admin.TabularInline):
    model = Photo
    extra = 0


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ["title", "seller", "price", "status", "city", "created_at"]
    list_filter = ["status", "category", "city"]
    search_fields = ["title", "seller__username"]
    inlines = [PhotoInline]
    actions = ["hide_listings"]

    @admin.action(description="Скрыть выбранные объявления")
    def hide_listings(self, request, queryset):
        queryset.update(status="hidden")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["listing", "reporter", "reason", "resolved", "created_at"]
    list_filter = ["resolved", "reason"]
    actions = ["resolve", "hide_reported"]

    @admin.action(description="Отметить рассмотренными")
    def resolve(self, request, queryset):
        queryset.update(resolved=True)

    @admin.action(description="Скрыть объявления и закрыть жалобы")
    def hide_reported(self, request, queryset):
        Listing.objects.filter(pk__in=queryset.values("listing_id")).update(status="hidden")
        queryset.update(resolved=True)


admin.site.register(Category)
admin.site.register(Review)
