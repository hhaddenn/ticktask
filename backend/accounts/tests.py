from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from .models import UserSettings


class AuthApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "password"
        cls.username = "test"
        cls.user = get_user_model().objects.create_user(
            username=cls.username, password=cls.password
        )

    def test_me_without_session(self):
        response = self.client.get(reverse("me"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_login(self):
        response = self.client.post(
            reverse("login"), {"username": self.username, "password": self.password}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data.get("id"), self.user.id)
        self.assertEqual(response.data.get("username"), self.user.username)

    def test_me_after_login(self):
        self.client.post(reverse("login"), {"username": self.username, "password": self.password})
        response = self.client.get(reverse("me"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_with_wrong_password(self):
        response = self.client.post(
            reverse("login"), {"username": self.username, "password": "wrong"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_with_session_and__me_after(self):
        self.client.post(reverse("login"), {"username": self.username, "password": self.password})
        response = self.client.post(reverse("logout"))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        response = self.client.get(reverse("me"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_logout_without_session(self):
        response = self.client.post(reverse("logout"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # The CSRF tests below use their own client: self.client skips CSRF checks,
    # so it would let these requests through.

    # Regression guard: if this fails, @csrf_protect was probably moved above
    # @api_view in login_view, which silently disables it.
    def test_login_without_token(self):
        client = APIClient(enforce_csrf_checks=True)
        response = client.post(
            reverse("login"), {"username": self.username, "password": self.password}
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_login_with_token(self):
        client = APIClient(enforce_csrf_checks=True)
        # Same flow as the React app: /me/ sets the csrftoken cookie (even on 403),
        # then the token is copied into the X-CSRFToken header.
        client.get(reverse("me"))
        token = client.cookies["csrftoken"].value
        response = client.post(
            reverse("login"),
            {"username": self.username, "password": self.password},
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_logout_with_session_without_token(self):
        client = APIClient(enforce_csrf_checks=True)
        # client.login() creates the session without going through login_view.
        client.login(username=self.username, password=self.password)
        # Rejected by DRF's SessionAuthentication, which checks CSRF for
        # authenticated users (logout_view has no @csrf_protect).
        response = client.post(reverse("logout"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class UserSettingsModelTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "password"
        cls.username = "test"
        cls.user = get_user_model().objects.create_user(
            username=cls.username, password=cls.password
        )

    def test_defaults_to_fifteen_minutes(self):
        settings = UserSettings.objects.create(user=self.user)
        self.assertEqual(settings.rounding_minutes, 15)

    def test_rejects_block_outside_choices(self):
        settings = UserSettings.objects.create(user=self.user, rounding_minutes=7)
        with self.assertRaises(ValidationError):
            settings.full_clean()


class UserSettingsApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "password"
        cls.username = "test"
        cls.user = get_user_model().objects.create_user(
            username=cls.username, password=cls.password
        )
        cls.other_user = get_user_model().objects.create_user(
            username="otheruser", password=cls.password
        )

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def test_get_creates_default_settings(self):
        response = self.client.get(reverse("user-settings"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["rounding_minutes"], 15)
        self.assertTrue(UserSettings.objects.filter(user=self.user).exists())

    def test_get_returns_existing_settings(self):
        UserSettings.objects.create(user=self.user, rounding_minutes=30)
        response = self.client.get(reverse("user-settings"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["rounding_minutes"], 30)
        self.assertEqual(UserSettings.objects.count(), 1)

    def test_patch_updates_block(self):
        response = self.client.patch(
            reverse("user-settings"), {"rounding_minutes": 30}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["rounding_minutes"], 30)
        self.assertEqual(UserSettings.objects.get(user=self.user).rounding_minutes, 30)

    def test_patch_rejects_block_outside_choices(self):
        response = self.client.patch(
            reverse("user-settings"), {"rounding_minutes": 7}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("rounding_minutes", response.data)

    def test_settings_are_per_user(self):
        UserSettings.objects.create(user=self.other_user, rounding_minutes=60)
        response = self.client.get(reverse("user-settings"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["rounding_minutes"], 15)

    def test_requires_authentication(self):
        self.client.force_authenticate()
        response = self.client.get(reverse("user-settings"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
