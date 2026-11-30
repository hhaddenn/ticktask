from django.contrib import admin
from django.urls import include, path

from accounts.views import UserSettingsView

from .views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("timesheets.urls")),
    path("api/", include("projects.urls")),
    path("api/settings/", UserSettingsView.as_view(), name="user-settings"),
]
