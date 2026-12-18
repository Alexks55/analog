from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from market import views as v

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", v.home, name="home"),
    path("join/", v.signup, name="signup"),
    path("login/", v.limited("login", 10)(auth.LoginView.as_view()), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path(
        "password/reset/",
        v.limited("reset", 4)(auth.PasswordResetView.as_view()),
        name="password_reset",
    ),
    path("password/reset/sent/", auth.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path(
        "password/reset/<uidb64>/<token>/",
        auth.PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "password/reset/done/",
        auth.PasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
    path("password/change/", auth.PasswordChangeView.as_view(), name="password_change"),
    path("password/changed/", auth.PasswordChangeDoneView.as_view(), name="password_change_done"),
    path("settings/", v.profile_edit, name="profile_edit"),
    path("u/<str:username>/", v.profile, name="profile"),
    path("new/", v.listing_edit, name="listing_create"),
    path("items/<int:pk>/", v.listing, name="listing"),
    path("items/<int:pk>/edit/", v.listing_edit, name="listing_edit"),
    path("items/<int:pk>/state/", v.listing_state, name="listing_state"),
    path("items/<int:pk>/favorite/", v.favorite, name="favorite"),
    path("items/<int:pk>/contact/", v.start_chat, name="start_chat"),
    path("items/<int:pk>/phone/", v.phone, name="phone"),
    path("items/<int:pk>/review/", v.review, name="review"),
    path("items/<int:pk>/report/", v.report, name="report"),
    path("reviews/<int:pk>/reply/", v.review_reply, name="review_reply"),
    path("favorites/", v.favorites, name="favorites"),
    path("messages/", v.inbox, name="inbox"),
    path("messages/<int:pk>/", v.inbox, name="conversation"),
    path("about/", v.info, name="info"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
admin.site.site_header = "Аналог · управление"
admin.site.site_title = "Аналог"
