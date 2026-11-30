from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    pass


# No signal creates this row: it is created on first use with get_or_create,
# which also covers users that existed before this model.
class UserSettings(models.Model):
    class RoundingBlock(models.IntegerChoices):
        NONE = 1, "No rounding"
        FIVE = 5, "5 min"
        SIX = 6, "6 min (1/10 h)"
        TEN = 10, "10 min (1/6 h)"
        FIFTEEN = 15, "15 min (1/4 h)"
        THIRTY = 30, "30 min (1/2 h)"
        SIXTY = 60, "1 h"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="settings")
    rounding_minutes = models.PositiveIntegerField(
        choices=RoundingBlock, default=RoundingBlock.FIFTEEN
    )

    def __str__(self):
        return f"Settings for {self.user.username}"

    @classmethod
    def for_user(cls, user):
        user_settings, _ = cls.objects.get_or_create(user=user)
        return user_settings
