"""
Milestone 4 unit & integration tests for Buyer Discovery & Search/Filters (Mocked RTDB).
"""

from __future__ import annotations

from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from apps.crops.services import seed_demo_catalogue
from tests.test_milestone2_auth_rbac_profiles import InMemoryRTDB
from tests.test_milestone3_crops_and_listings import _base_rtdb_tree


def _discovery_rtdb_tree() -> dict:
    tree = _base_rtdb_tree()
    tree["users"]["uid_farmer_1"]["phoneNumber"] = "+919876500001"
    tree["users"]["uid_farmer_1"]["email"] = "private_farmer_email@example.in"
    tree["farmerProfiles"] = {
        "uid_farmer_1": {
            "uid": "uid_farmer_1",
            "payoutAccountMasked": "UPI: secret****@oksbi",
        }
    }
    tree["publicProfiles"]["uid_farmer_1"] = {
        "displayName": "Gurpreet Singh G.",
        "role": "farmer",
        "stateCode": "PB",
        "stateName": "Punjab",
        "districtName": "Ludhiana",
        "orgId": "org_fpo_1",
        "orgName": "Satluj Kisan FPO",
        "verificationBadge": "verified",
        "completedOrdersCount": 14,
    }
    tree["listings"] = {
        "lst_wheat_active": {
            "schemaVersion": 1,
            "listingId": "lst_wheat_active",
            "farmerUid": "uid_farmer_1",
            "orgId": "org_fpo_1",
            "farmId": "frm_secret_001",
            "cropId": "crop_wheat",
            "cropName": "Wheat",
            "varietyId": "var_wheat_hd3086",
            "varietyName": "HD-3086 (Pusa Gautami)",
            "gradeId": "grd_faq",
            "gradeCode": "FAQ",
            "title": "Fresh HD-3086 Wheat - Ludhiana",
            "description": "Dry machine harvested wheat.",
            "totalQuantity": 50,
            "availableQuantity": 50,
            "reservedQuantity": 0,
            "unitId": "unit_qtl",
            "unitCode": "QTL",
            "askingPricePerUnitPaise": 245000,
            "minAcceptablePricePerUnitPaise": 230000,
            "currency": "INR",
            "stateCode": "PB",
            "stateName": "Punjab",
            "districtName": "Ludhiana",
            "districtSlug": "ludhiana",
            "pickupLocationSummary": "Jagraon Block, Ludhiana",
            "harvestDate": "2026-11-25",
            "listingStatus": "active",
            "expiresAt": "2099-12-31T23:59:59Z",
            "createdAt": "2026-12-01T06:00:00Z",
            "updatedAt": "2026-12-01T06:00:00Z",
        },
        "lst_basmati_partial": {
            "schemaVersion": 1,
            "listingId": "lst_basmati_partial",
            "farmerUid": "uid_farmer_1",
            "orgId": "org_fpo_1",
            "farmId": "frm_secret_001",
            "cropId": "crop_basmati",
            "cropName": "Basmati Paddy",
            "varietyId": "var_basmati_1121",
            "varietyName": "Pusa Basmati 1121",
            "gradeId": "grd_grade_a",
            "gradeCode": "GRADE_A",
            "title": "Export Quality 1121 Basmati - Karnal",
            "description": "Low moisture 1121 lot.",
            "totalQuantity": 100,
            "availableQuantity": 80,
            "reservedQuantity": 20,
            "unitId": "unit_qtl",
            "unitCode": "QTL",
            "askingPricePerUnitPaise": 398000,
            "minAcceptablePricePerUnitPaise": 385000,
            "currency": "INR",
            "stateCode": "HR",
            "stateName": "Haryana",
            "districtName": "Karnal",
            "districtSlug": "karnal",
            "pickupLocationSummary": "Gharaunda Block, Karnal",
            "harvestDate": "2026-11-22",
            "listingStatus": "partially_sold",
            "expiresAt": "2099-12-31T23:59:59Z",
            "createdAt": "2026-12-02T08:00:00Z",
            "updatedAt": "2026-12-02T08:00:00Z",
        },
        "lst_wheat_paused": {
            "schemaVersion": 1,
            "listingId": "lst_wheat_paused",
            "farmerUid": "uid_farmer_1",
            "cropId": "crop_wheat",
            "cropName": "Wheat",
            "varietyId": "var_wheat_hd3086",
            "varietyName": "HD-3086",
            "gradeId": "grd_faq",
            "gradeCode": "FAQ",
            "title": "Paused Wheat Lot",
            "totalQuantity": 30,
            "availableQuantity": 30,
            "reservedQuantity": 0,
            "unitId": "unit_qtl",
            "unitCode": "QTL",
            "askingPricePerUnitPaise": 240000,
            "minAcceptablePricePerUnitPaise": 225000,
            "currency": "INR",
            "stateCode": "PB",
            "stateName": "Punjab",
            "districtName": "Ludhiana",
            "districtSlug": "ludhiana",
            "pickupLocationSummary": "Samrala Block, Ludhiana",
            "harvestDate": "2026-11-20",
            "listingStatus": "paused",
            "expiresAt": "2099-12-31T23:59:59Z",
            "createdAt": "2026-12-01T05:00:00Z",
            "updatedAt": "2026-12-01T05:00:00Z",
        },
        "lst_wheat_draft": {
            "schemaVersion": 1,
            "listingId": "lst_wheat_draft",
            "farmerUid": "uid_farmer_1",
            "cropId": "crop_wheat",
            "cropName": "Wheat",
            "varietyId": "var_wheat_hd3086",
            "varietyName": "HD-3086",
            "gradeId": "grd_faq",
            "gradeCode": "FAQ",
            "title": "Draft Hidden Wheat Lot",
            "totalQuantity": 20,
            "availableQuantity": 20,
            "reservedQuantity": 0,
            "unitId": "unit_qtl",
            "unitCode": "QTL",
            "askingPricePerUnitPaise": 210000,
            "currency": "INR",
            "stateCode": "PB",
            "stateName": "Punjab",
            "districtName": "Ludhiana",
            "districtSlug": "ludhiana",
            "pickupLocationSummary": "Ludhiana",
            "harvestDate": "2026-11-20",
            "listingStatus": "draft",
            "expiresAt": "2099-12-31T23:59:59Z",
            "createdAt": "2026-12-01T04:00:00Z",
            "updatedAt": "2026-12-01T04:00:00Z",
        },
    }
    tree["indexes"] = {
        "listingsByCrop": {
            "crop_wheat": {
                "lst_wheat_active": {"listingStatus": "active"},
                "lst_wheat_paused": {"listingStatus": "paused"},
                "lst_wheat_draft": {"listingStatus": "draft"},
            },
            "crop_basmati": {
                "lst_basmati_partial": {"listingStatus": "partially_sold"},
            },
        },
        "listingsByDistrict": {
            "PB_ludhiana": {
                "lst_wheat_active": {"listingStatus": "active"},
                "lst_wheat_paused": {"listingStatus": "paused"},
            },
            "HR_karnal": {
                "lst_basmati_partial": {"listingStatus": "partially_sold"},
            },
        },
    }
    return tree


class BuyerDiscoveryTests(SimpleTestCase):
    """Verify buyer search, filters, sorting, visibility rules, and farmer privacy protection."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(_discovery_rtdb_tree())
        self.api = APIClient()
        with patch.multiple(
            "apps.crops.services",
            read_node=self.rtdb.read,
            update_paths=self.rtdb.update,
            query_by_child=self.rtdb.query_by_child,
        ):
            seed_demo_catalogue()

    def _patch_all(self):
        return (
            patch.multiple(
                "apps.accounts.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            ),
            patch.multiple(
                "apps.crops.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            ),
            patch.multiple(
                "apps.listings.discovery_services",
                read_node=self.rtdb.read,
                query_by_child=self.rtdb.query_by_child,
            ),
        )

    def test_unauthenticated_marketplace_api_rejected(self):
        self.assertEqual(self.api.get(reverse("marketplace_api:listing_search")).status_code, 401)
        self.assertEqual(
            self.api.get(
                reverse("marketplace_api:listing_detail", kwargs={"listing_id": "lst_wheat_active"})
            ).status_code,
            401,
        )

    def test_paused_and_draft_listings_never_appear_and_privacy_enforced(self):
        p1, p2, p3 = self._patch_all()
        with p1, p2, p3, patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
            res = self.api.get(
                reverse("marketplace_api:listing_search"),
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(res.status_code, 200)
            ids = [item["listingId"] for item in res.data["results"]]
            self.assertEqual(set(ids), {"lst_wheat_active", "lst_basmati_partial"})
            self.assertNotIn("lst_wheat_paused", ids)
            self.assertNotIn("lst_wheat_draft", ids)

            # Verify sensitive fields are stripped from every result
            for item in res.data["results"]:
                self.assertNotIn("minAcceptablePricePerUnitPaise", item)
                self.assertNotIn("farmId", item)
                self.assertNotIn("phoneNumber", item["sellerPublicProfile"])
                self.assertNotIn("email", item["sellerPublicProfile"])

            # Direct detail call to paused listing must return 404
            paused_detail = self.api.get(
                reverse("marketplace_api:listing_detail", kwargs={"listing_id": "lst_wheat_paused"}),
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(paused_detail.status_code, 404)

            # Active detail response hides private farmer data
            ok_detail = self.api.get(
                reverse("marketplace_api:listing_detail", kwargs={"listing_id": "lst_wheat_active"}),
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(ok_detail.status_code, 200)
            payload_str = str(ok_detail.data)
            self.assertNotIn("minAcceptablePricePerUnitPaise", payload_str)
            self.assertNotIn("9876500001", payload_str)
            self.assertNotIn("private_farmer_email", payload_str)
            self.assertNotIn("secret****@oksbi", payload_str)

    def test_crop_district_quantity_price_filters_and_sorting(self):
        p1, p2, p3 = self._patch_all()
        with p1, p2, p3, patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
            # Crop index filter
            res_crop = self.api.get(
                reverse("marketplace_api:listing_search"),
                {"cropId": "crop_wheat"},
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(res_crop.status_code, 200)
            self.assertEqual([x["listingId"] for x in res_crop.data["results"]], ["lst_wheat_active"])

            # District index filter
            res_dist = self.api.get(
                reverse("marketplace_api:listing_search"),
                {"stateCode": "HR", "districtName": "Karnal"},
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(res_dist.status_code, 200)
            self.assertEqual([x["listingId"] for x in res_dist.data["results"]], ["lst_basmati_partial"])

            # Price range in INR + Min quantity + Sort price_desc
            res_range = self.api.get(
                reverse("marketplace_api:listing_search"),
                {"minPriceInr": "2400", "maxPriceInr": "4000", "minQuantity": 60, "sort": "price_desc"},
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(res_range.status_code, 200)
            self.assertEqual([x["listingId"] for x in res_range.data["results"]], ["lst_basmati_partial"])

            # Invalid price range rejected (400)
            res_bad = self.api.get(
                reverse("marketplace_api:listing_search"),
                {"minPriceInr": "5000", "maxPriceInr": "2000"},
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(res_bad.status_code, 400)

    def test_buyer_web_discovery_pages_and_rbac(self):
        p1, p2, p3 = self._patch_all()
        with p1, p2, p3:
            # Farmer blocked from buyer browse page -> 403
            self.client.cookies[SESSION_COOKIE_NAME] = "farmer_cookie"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_farmer_1"}):
                self.assertEqual(self.client.get(reverse("listings:buyer_browse")).status_code, 403)

            # Buyer allowed on browse & detail pages
            self.client.cookies[SESSION_COOKIE_NAME] = "buyer_cookie"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_buyer_1"}):
                browse_res = self.client.get(reverse("listings:buyer_browse"), {"cropId": "crop_wheat"})
                self.assertEqual(browse_res.status_code, 200)
                self.assertContains(browse_res, "Fresh HD-3086 Wheat - Ludhiana")
                self.assertNotContains(browse_res, "Paused Wheat Lot")

                detail_res = self.client.get(
                    reverse("listings:buyer_listing_detail", kwargs={"listing_id": "lst_wheat_active"})
                )
                self.assertEqual(detail_res.status_code, 200)
                self.assertContains(detail_res, "Gurpreet Singh G.")
                self.assertNotContains(detail_res, "9876500001")
                self.assertNotContains(detail_res, "230000")
