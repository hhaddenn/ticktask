from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, UserSettings


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ["username", "email"]


@admin.register(UserSettings)
class UserSettingsAdmin(admin.ModelAdmin):
    list_display = ["user", "rounding_minutes"]
