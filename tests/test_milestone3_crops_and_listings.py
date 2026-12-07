"""
Milestone 3 unit & integration tests (Mocked Firebase RTDB).

NOTE: Automated tests use InMemoryRTDB + unittest.mock so they execute cleanly
offline without live Firebase credentials. Live RTDB persistence requires `.env`
credentials against a real Firebase project.
"""

from __future__ import annotations

from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from apps.crops.services import seed_demo_catalogue
from apps.listings.serializers import rupees_to_paise
from tests.test_milestone2_auth_rbac_profiles import InMemoryRTDB


def _base_rtdb_tree() -> dict:
    return {
        "users": {
            "uid_farmer_1": {
                "schemaVersion": 1,
                "uid": "uid_farmer_1",
                "username": "farmer_one",
                "fullName": "Gurpreet Singh Gill",
                "role": "farmer",
                "accountStatus": "active",
                "phoneNumber": "+919876500001",
                "email": "farmer1@example.in",
                "preferredLanguage": "pa",
                "stateCode": "PB",
                "districtName": "Ludhiana",
                "orgId": "org_fpo_1",
                "verificationStatus": "verified",
            },
            "uid_farmer_2": {
                "schemaVersion": 1,
                "uid": "uid_farmer_2",
                "username": "farmer_two",
                "fullName": "Balwinder Singh",
                "role": "farmer",
                "accountStatus": "active",
                "phoneNumber": "+919876500002",
                "email": "farmer2@example.in",
                "preferredLanguage": "pa",
                "stateCode": "PB",
                "districtName": "Patiala",
                "orgId": None,
                "verificationStatus": "verified",
            },
            "uid_buyer_1": {
                "schemaVersion": 1,
                "uid": "uid_buyer_1",
                "username": "buyer_one",
                "fullName": "Rajeshwar Aggarwal",
                "role": "buyer",
                "accountStatus": "active",
                "phoneNumber": "+919812000044",
                "email": "buyer1@example.in",
                "preferredLanguage": "hi",
                "stateCode": "HR",
                "districtName": "Karnal",
                "orgId": None,
                "verificationStatus": "verified",
            },
            "uid_fpo_1": {
                "schemaVersion": 1,
                "uid": "uid_fpo_1",
                "username": "fpo_lead_1",
                "fullName": "Harpreet Kaur",
                "role": "fpo_operator",
                "accountStatus": "active",
                "phoneNumber": "+919814000012",
                "email": "fpo1@example.in",
                "preferredLanguage": "pa",
                "stateCode": "PB",
                "districtName": "Ludhiana",
                "orgId": "org_fpo_1",
                "verificationStatus": "verified",
            },
            "uid_admin_1": {
                "schemaVersion": 1,
                "uid": "uid_admin_1",
                "username": "platform_admin",
                "fullName": "KisanSetu Admin",
                "role": "admin",
                "accountStatus": "active",
                "phoneNumber": "+919811100000",
                "email": "admin@example.in",
                "preferredLanguage": "en",
                "stateCode": "PB",
                "districtName": "Ludhiana",
                "orgId": None,
                "verificationStatus": "verified",
            },
        },
        "publicProfiles": {
            "uid_farmer_1": {"displayName": "Gurpreet Singh G.", "role": "farmer"},
            "uid_farmer_2": {"displayName": "Balwinder S.", "role": "farmer"},
            "uid_buyer_1": {"displayName": "Rajeshwar A.", "role": "buyer"},
            "uid_fpo_1": {"displayName": "Harpreet K.", "role": "fpo_operator"},
            "uid_admin_1": {"displayName": "KisanSetu A.", "role": "admin"},
        },
        "organisations": {
            "org_fpo_1": {
                "schemaVersion": 1,
                "orgId": "org_fpo_1",
                "orgName": "Satluj Kisan FPO",
                "orgType": "fpo",
                "leadAdminUid": "uid_fpo_1",
                "accountStatus": "active",
            }
        },
        "organisationMembers": {
            "org_fpo_1": {
                "uid_fpo_1": {
                    "orgId": "org_fpo_1",
                    "uid": "uid_fpo_1",
                    "memberRole": "president",
                    "membershipStatus": "active",
                },
                "uid_farmer_1": {
                    "orgId": "org_fpo_1",
                    "uid": "uid_farmer_1",
                    "memberRole": "member",
                    "membershipStatus": "active",
                },
            }
        },
    }


class CropCatalogueTests(SimpleTestCase):
    """Test crop catalogue retrieval, multilingual search, idempotent seeding, and admin RBAC."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(_base_rtdb_tree())
        self.api = APIClient()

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
        )

    def test_seed_demo_catalogue_is_idempotent_and_retrievable(self):
        p1, p2 = self._patch_all()
        with p1, p2:
            first_counts = seed_demo_catalogue()
            self.assertGreater(first_counts["crops"], 0)
            self.assertGreater(first_counts["cropVarieties"], 0)

            # Rerunning must insert zero duplicate records
            second_counts = seed_demo_catalogue()
            self.assertEqual(sum(second_counts.values()), 0)

            # Search in Punjabi/Hindi/English
            res_all = self.api.get(reverse("crops_api:crop_list"))
            self.assertEqual(res_all.status_code, 200)
            self.assertEqual(res_all.data["count"], first_counts["crops"])

            res_pa = self.api.get(reverse("crops_api:crop_list"), {"search": "Kanak"})
            self.assertEqual(res_pa.status_code, 200)
            self.assertEqual(res_pa.data["results"][0]["cropId"], "crop_wheat")

            res_var = self.api.get(
                reverse("crops_api:crop_varieties", kwargs={"crop_id": "crop_wheat"})
            )
            self.assertEqual(res_var.status_code, 200)
            self.assertGreaterEqual(res_var.data["count"], 2)

            self.assertEqual(self.api.get(reverse("crops_api:unit_list")).status_code, 200)
            self.assertEqual(self.api.get(reverse("crops_api:grade_list")).status_code, 200)

            # Public web pages
            self.assertEqual(self.client.get(reverse("crops:catalogue_list")).status_code, 200)
            self.assertEqual(
                self.client.get(reverse("crops:crop_detail", kwargs={"crop_id": "crop_wheat"})).status_code,
                200,
            )

    def test_non_admin_cannot_modify_crop_catalogue(self):
        p1, p2 = self._patch_all()
        with p1, p2, patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
            res = self.api.post(
                reverse("crops_api:crop_list"),
                {
                    "cropCode": "BARLEY",
                    "cropName": "Barley",
                    "category": "grain",
                    "defaultUnitId": "unit_qtl",
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer farmer_tok",
            )
        self.assertEqual(res.status_code, 403)


class ListingAndFPOManagementTests(SimpleTestCase):
    """Test listing validation, ownership, transitions, FPO checks, and index consistency."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(_base_rtdb_tree())
        self.api = APIClient()
        with (
            patch.multiple(
                "apps.crops.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            ),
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
                "apps.listings.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            ),
        )

    def _valid_listing_payload(self, **overrides):
        data = {
            "cropId": "crop_wheat",
            "varietyId": "var_wheat_hd3086",
            "gradeId": "grd_faq",
            "unitId": "unit_qtl",
            "title": "Fresh HD-3086 Wheat - Ludhiana Lot",
            "description": "Cleaned wheat stored dry.",
            "totalQuantity": 50,
            "askingPricePerUnitPaise": 245000,
            "minAcceptablePricePerUnitPaise": 235000,
            "stateCode": "PB",
            "districtName": "Ludhiana",
            "pickupLocationSummary": "Jagraon Block, Ludhiana",
            "harvestDate": "2026-11-25",
            "listingStatus": "active",
        }
        data.update(overrides)
        return data

    def test_rupees_to_paise_exact_conversion(self):
        self.assertEqual(rupees_to_paise("2450"), 245000)
        self.assertEqual(rupees_to_paise("2450.75"), 245075)
        with self.assertRaises(ValueError):
            rupees_to_paise("-10")
        with self.assertRaises(ValueError):
            rupees_to_paise("10.123")

    def test_invalid_crop_variety_quantity_and_price_rejected(self):
        p1, p2, p3 = self._patch_all()
        with p1, p2, p3, patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
            # Mismatched variety (Basmati variety under Wheat crop)
            res_var = self.api.post(
                reverse("listings_api:listing_list"),
                self._valid_listing_payload(varietyId="var_basmati_1121"),
                format="json",
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(res_var.status_code, 400)

            # Non-positive quantity & float price
            res_bad = self.api.post(
                reverse("listings_api:listing_list"),
                self._valid_listing_payload(totalQuantity=0, askingPricePerUnitPaise=2450.5),
                format="json",
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(res_bad.status_code, 400)

            # Negative price
            res_neg = self.api.post(
                reverse("listings_api:listing_list"),
                self._valid_listing_payload(askingPricePerUnitPaise=-100),
                format="json",
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(res_neg.status_code, 400)

    def test_listing_lifecycle_edit_pause_activate_close_and_indexes(self):
        p1, p2, p3 = self._patch_all()
        with p1, p2, p3, patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
            # 1. Create active listing
            create_res = self.api.post(
                reverse("listings_api:listing_list"),
                self._valid_listing_payload(),
                format="json",
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(create_res.status_code, 201)
            lid = create_res.data["listing"]["listingId"]

            # Verify all 4 secondary indexes created atomically
            self.assertIsNotNone(self.rtdb.read(f"/indexes/listingsByFarmer/uid_farmer_1/{lid}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/listingsByCrop/crop_wheat/{lid}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/listingsByDistrict/PB_ludhiana/{lid}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/listingsByOrg/org_fpo_1/{lid}"))

            # 2. Protected fields cannot be tampered on edit
            tamper_res = self.api.patch(
                reverse("listings_api:listing_detail", kwargs={"listing_id": lid}),
                {"listingStatus": "sold", "farmerUid": "uid_farmer_2"},
                format="json",
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(tamper_res.status_code, 400)

            # 3. Valid edit changing crop & district cleans stale indexes and updates new ones
            edit_res = self.api.patch(
                reverse("listings_api:listing_detail", kwargs={"listing_id": lid}),
                {
                    "cropId": "crop_mustard",
                    "varietyId": "var_mustard_rh749",
                    "stateCode": "HR",
                    "districtName": "Karnal",
                    "askingPricePerUnitPaise": 565000,
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(edit_res.status_code, 200)
            self.assertIsNone(self.rtdb.read(f"/indexes/listingsByCrop/crop_wheat/{lid}"))
            self.assertIsNone(self.rtdb.read(f"/indexes/listingsByDistrict/PB_ludhiana/{lid}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/listingsByCrop/crop_mustard/{lid}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/listingsByDistrict/HR_karnal/{lid}"))

            # 4. Pause -> Activate -> Close transitions
            pause_res = self.api.post(
                reverse("listings_api:listing_pause", kwargs={"listing_id": lid}),
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(pause_res.status_code, 200)
            self.assertEqual(pause_res.data["listing"]["listingStatus"], "paused")
            self.assertEqual(
                self.rtdb.read(f"/indexes/listingsByFarmer/uid_farmer_1/{lid}/listingStatus"),
                "paused",
            )

            act_res = self.api.post(
                reverse("listings_api:listing_activate", kwargs={"listing_id": lid}),
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(act_res.status_code, 200)
            self.assertEqual(act_res.data["listing"]["listingStatus"], "active")

            close_res = self.api.post(
                reverse("listings_api:listing_close", kwargs={"listing_id": lid}),
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(close_res.status_code, 200)
            self.assertEqual(close_res.data["listing"]["listingStatus"], "closed")

            # Cannot reactivate a closed listing
            bad_act = self.api.post(
                reverse("listings_api:listing_activate", kwargs={"listing_id": lid}),
                HTTP_AUTHORIZATION="Bearer f1",
            )
            self.assertEqual(bad_act.status_code, 400)

    def test_listing_ownership_and_unauthorised_access_prevented(self):
        p1, p2, p3 = self._patch_all()
        with p1, p2, p3:
            # Unauthenticated -> 401
            self.assertEqual(self.api.get(reverse("listings_api:listing_list")).status_code, 401)

            # Farmer 1 creates listing
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                create_res = self.api.post(
                    reverse("listings_api:listing_list"),
                    self._valid_listing_payload(),
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
            lid = create_res.data["listing"]["listingId"]

            # Farmer 2 cannot view, edit, or pause Farmer 1's listing -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_2"}):
                self.assertEqual(
                    self.api.get(
                        reverse("listings_api:listing_detail", kwargs={"listing_id": lid}),
                        HTTP_AUTHORIZATION="Bearer f2",
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    self.api.post(
                        reverse("listings_api:listing_pause", kwargs={"listing_id": lid}),
                        HTTP_AUTHORIZATION="Bearer f2",
                    ).status_code,
                    403,
                )

            # Buyer cannot create seller listings -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                self.assertEqual(
                    self.api.post(
                        reverse("listings_api:listing_list"),
                        self._valid_listing_payload(),
                        format="json",
                        HTTP_AUTHORIZATION="Bearer b1",
                    ).status_code,
                    403,
                )

    def test_fpo_operator_can_manage_only_authorised_member_listings(self):
        p1, p2, p3 = self._patch_all()
        with p1, p2, p3, patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_fpo_1"}):
            # Authorised member uid_farmer_1 -> 201 Created
            ok_res = self.api.post(
                reverse("listings_api:listing_list"),
                self._valid_listing_payload(farmerUid="uid_farmer_1"),
                format="json",
                HTTP_AUTHORIZATION="Bearer fpo1",
            )
            self.assertEqual(ok_res.status_code, 201)
            lid = ok_res.data["listing"]["listingId"]
            self.assertEqual(ok_res.data["listing"]["orgId"], "org_fpo_1")

            # Non-member uid_farmer_2 -> 403 Forbidden
            denied_res = self.api.post(
                reverse("listings_api:listing_list"),
                self._valid_listing_payload(farmerUid="uid_farmer_2"),
                format="json",
                HTTP_AUTHORIZATION="Bearer fpo1",
            )
            self.assertEqual(denied_res.status_code, 403)

            # Web FPO listings page renders cleanly for fpo_operator session
            self.client.cookies[SESSION_COOKIE_NAME] = "fpo_cookie"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_fpo_1"}):
                web_res = self.client.get(reverse("listings:fpo_listings"))
            self.assertEqual(web_res.status_code, 200)
            self.assertContains(web_res, lid)
