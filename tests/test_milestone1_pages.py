"""Milestone 1 smoke and layout tests for KisanSetu public pages."""

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse


class Milestone1PublicPagesTests(SimpleTestCase):
    """Verify public pages, navigation, required hero copy, and zero-SQL config."""

    def test_no_relational_database_configured(self):
        self.assertEqual(
            settings.DATABASES["default"]["ENGINE"],
            "django.db.backends.dummy",
        )

    def test_landing_page_renders_required_content(self):
        response = self.client.get(reverse("core:landing"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "KisanSetu")
        self.assertContains(response, "Your Harvest Deserves a Better Market.")
        self.assertContains(response, "Start Selling")
        self.assertContains(response, "Explore Crops")
        self.assertContains(response, "List your crop")
        self.assertContains(response, "Receive offers")
        self.assertContains(response, "Compare")
        self.assertContains(response, "Connect and sell")
        self.assertContains(response, "Demo Preview Data")
        self.assertContains(response, "Illustrative Sample Only")

    def test_all_public_routes_return_200(self):
        route_names = [
            "core:landing",
            "core:about",
            "core:how_it_works",
            "core:browse_crops",
            "core:mandi_prices",
            "accounts:login",
            "accounts:register",
            "core:contact",
        ]
        for name in route_names:
            with self.subTest(route=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)

    def test_browse_crops_preview_filter(self):
        response = self.client.get(reverse("core:browse_crops"), {"state": "Punjab"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Wheat")
        self.assertNotContains(response, "Karnal")

    def test_register_role_preselection(self):
        response = self.client.get(reverse("accounts:register"), {"role": "buyer"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<option value="buyer" selected>', html=False)
