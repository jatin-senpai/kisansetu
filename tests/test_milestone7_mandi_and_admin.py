"""
Milestone 7 unit & integration tests for Mandi Prices, Freshness Indicators,
AGMARKNET Adapter Honesty, and Admin Management Portal (Mocked RTDB).
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from apps.crops.services import seed_demo_catalogue
from apps.market_prices.services import compute_price_freshness, seed_starter_mandis_and_sources
from services.market_data.agmarknet import (
    MarketDataUnavailableError,
    fetch_authorised_agmarknet_prices,
)
from tests.test_milestone2_auth_rbac_profiles import InMemoryRTDB
from tests.test_milestone6_orders_and_payments import _offer_rtdb_tree


def _m7_rtdb_tree() -> dict:
    tree = _offer_rtdb_tree()
    tree["farmerProfiles"]["uid_farmer_1"]["verificationStatus"] = "pending"
    tree["verificationRecords"] = {
        "ver_farmer_1": {
            "schemaVersion": 1,
            "verificationId": "ver_farmer_1",
            "subjectType": "farmer",
            "subjectId": "uid_farmer_1",
            "ownerUid": "uid_farmer_1",
            "documentType": "aadhaar_masked",
            "documentRefMasked": "XXXX-XXXX-4821",
            "verificationStatus": "pending",
            "submittedAt": "2026-12-01T10:00:00Z",
            "reviewedByUid": None,
            "reviewedAt": None,
            "rejectionReason": None,
            "updatedAt": "2026-12-01T10:00:00Z",
        }
    }
    tree["orders"] = {
        "ord_admin_1": {
            "schemaVersion": 1,
            "orderId": "ord_admin_1",
            "listingId": "lst_wheat_active",
            "offerId": "off_admin_1",
            "farmerUid": "uid_farmer_1",
            "buyerUid": "uid_buyer_1",
            "orgId": "org_fpo_1",
            "quantity": 10,
            "unitId": "unit_qtl",
            "unitCode": "QTL",
            "agreedPricePerUnitPaise": 245000,
            "totalOrderAmountPaise": 2450000,
            "currency": "INR",
            "orderStatus": "confirmed",
            "paymentStatus": "unpaid",
            "deliveryPreference": "farm_pickup",
            "pickupLocationSummary": "Ludhiana",
            "deliveryDestinationSummary": "Karnal",
            "acceptedOfferSnapshot": {"cropName": "Wheat"},
            "idempotencyKey": "idem_ord_adm_1",
            "createdAt": "2026-12-01T10:00:00Z",
            "updatedAt": "2026-12-01T10:00:00Z",
        }
    }
    return tree


class MandiPriceAndAdminTests(SimpleTestCase):
    """Test mandi price validation, freshness indicators, AGMARKNET honesty, and admin RBAC."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(_m7_rtdb_tree())
        self.api = APIClient()
        with (
            patch.multiple(
                "apps.crops.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            ),
            patch.multiple(
                "apps.market_prices.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            ),
        ):
            seed_demo_catalogue()
            seed_starter_mandis_and_sources()

    def _run_transaction(self, path: str, update_fn):
        current = self.rtdb.read(path)
        new_val = update_fn(current)
        self.rtdb.update({path: new_val})
        return new_val

    def _patch_all(self):
        return (
            patch.multiple(
                "apps.accounts.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            ),
            patch.multiple(
                "apps.accounts.admin_services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            ),
            patch.multiple(
                "apps.crops.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            ),
            patch.multiple(
                "apps.market_prices.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            ),
            patch.multiple(
                "apps.orders.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                run_transaction=self._run_transaction,
            ),
        )

    def test_price_freshness_indicators_and_agmarknet_never_fabricates(self):
        ref = date(2026, 12, 4)
        self.assertEqual(compute_price_freshness("2026-12-03", today=ref)["freshness"], "fresh")
        self.assertEqual(compute_price_freshness("2026-11-30", today=ref)["freshness"], "outdated")
        self.assertEqual(compute_price_freshness("2026-11-20", today=ref)["freshness"], "stale")

        with patch.dict(os.environ, {"AGMARKNET_API_KEY": ""}, clear=False):
            with self.assertRaises(MarketDataUnavailableError):
                fetch_authorised_agmarknet_prices("Punjab")

        # Starter seed must NOT fabricate any marketPrices records
        self.assertIsNone(self.rtdb.read("/marketPrices"))

    def test_mandi_price_admin_creation_validation_and_index_query(self):
        p1, p2, p3, p4, p5 = self._patch_all()
        with p1, p2, p3, p4, p5:
            # Non-admin blocked from adding mandi prices -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                self.assertEqual(
                    self.api.post(
                        reverse("market_prices_api:market_price_list"),
                        {},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer f1",
                    ).status_code,
                    403,
                )

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_admin_1"}):
                # Invalid modal > max rejected -> 400
                bad_res = self.api.post(
                    reverse("market_prices_api:market_price_list"),
                    {
                        "mandiId": "mnd_pb_khanna",
                        "cropId": "crop_wheat",
                        "varietyId": "var_wheat_hd3086",
                        "unitId": "unit_qtl",
                        "priceSourceId": "src_admin_manual",
                        "minPricePaise": 238000,
                        "maxPricePaise": 248000,
                        "modalPricePaise": 260000,
                        "observedDate": "2026-12-03",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer adm1",
                )
                self.assertEqual(bad_res.status_code, 400)

                # Valid verified mandi price -> 201 + index populated
                ok_res = self.api.post(
                    reverse("market_prices_api:market_price_list"),
                    {
                        "mandiId": "mnd_pb_khanna",
                        "cropId": "crop_wheat",
                        "varietyId": "var_wheat_hd3086",
                        "unitId": "unit_qtl",
                        "priceSourceId": "src_admin_manual",
                        "minPricePaise": 238000,
                        "maxPricePaise": 248000,
                        "modalPricePaise": 243500,
                        "observedDate": "2026-12-03",
                        "notes": "Verified daily bulletin.",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer adm1",
                )
                self.assertEqual(ok_res.status_code, 201)
                pid = ok_res.data["marketPrice"]["priceId"]
                self.assertIsNotNone(
                    self.rtdb.read(
                        f"/indexes/marketPricesByCropMarketDate/crop_wheat/mnd_pb_khanna/2026-12-03/{pid}"
                    )
                )

            # Public GET /api/mandi-prices/ retrieves verified price via crop+mandi index
            pub_res = self.api.get(
                reverse("market_prices_api:market_price_list"),
                {"cropId": "crop_wheat", "mandiId": "mnd_pb_khanna", "fromDate": "2026-12-01"},
            )
            self.assertEqual(pub_res.status_code, 200)
            self.assertEqual(pub_res.data["count"], 1)
            self.assertEqual(pub_res.data["results"][0]["sourceCode"], "ADMIN_MANUAL")

    def test_admin_user_verification_moderation_and_dispute_controls(self):
        p1, p2, p3, p4, p5 = self._patch_all()
        with p1, p2, p3, p4, p5:
            # Non-admin blocked from admin endpoints -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                self.assertEqual(
                    self.api.get(
                        reverse("accounts_api:admin_users"),
                        HTTP_AUTHORIZATION="Bearer b1",
                    ).status_code,
                    403,
                )

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_admin_1"}):
                # 1. Approve verification -> syncs user, publicProfile, farmerProfile, notification
                ver_res = self.api.post(
                    reverse(
                        "accounts_api:admin_review_verification",
                        kwargs={"verification_id": "ver_farmer_1"},
                    ),
                    {"decision": "approved"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer adm1",
                )
                self.assertEqual(ver_res.status_code, 200)
                self.assertEqual(self.rtdb.read("/users/uid_farmer_1/verificationStatus"), "verified")
                self.assertEqual(
                    self.rtdb.read("/publicProfiles/uid_farmer_1/verificationBadge"), "verified"
                )
                self.assertEqual(
                    self.rtdb.read("/farmerProfiles/uid_farmer_1/verificationStatus"), "verified"
                )

                # 2. Suspend user -> revokes tokens
                with patch("apps.accounts.admin_services.revoke_user_tokens") as mock_rev:
                    susp_res = self.api.post(
                        reverse("accounts_api:admin_user_status", kwargs={"uid": "uid_buyer_2"}),
                        {"accountStatus": "suspended"},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer adm1",
                    )
                self.assertEqual(susp_res.status_code, 200)
                mock_rev.assert_called_once_with("uid_buyer_2")
                self.assertEqual(self.rtdb.read("/users/uid_buyer_2/accountStatus"), "suspended")

                # 3. Moderate listing -> rejected updates listing & indexes
                mod_res = self.api.post(
                    reverse(
                        "accounts_api:admin_moderate_listing",
                        kwargs={"listing_id": "lst_wheat_active"},
                    ),
                    {"newStatus": "rejected", "reason": "Duplicate entry"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer adm1",
                )
                self.assertEqual(mod_res.status_code, 200)
                self.assertEqual(
                    self.rtdb.read("/indexes/listingsByCrop/crop_wheat/lst_wheat_active/listingStatus"),
                    "rejected",
                )

                # 4. Flag order disputed -> records orderEvent
                disp_res = self.api.post(
                    reverse("accounts_api:admin_order_dispute", kwargs={"order_id": "ord_admin_1"}),
                    {"targetStatus": "disputed", "reason": "Quality mismatch reported"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer adm1",
                )
                self.assertEqual(disp_res.status_code, 200)
                self.assertEqual(self.rtdb.read("/orders/ord_admin_1/orderStatus"), "disputed")

            # Admin web pages render cleanly
            self.client.cookies[SESSION_COOKIE_NAME] = "admin_cookie"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_admin_1"}):
                for route_name in (
                    "accounts:admin_dashboard",
                    "accounts:admin_users",
                    "accounts:admin_verifications",
                    "accounts:admin_listings",
                    "accounts:admin_orders",
                    "market_prices:admin_mandi_prices",
                ):
                    self.assertEqual(self.client.get(reverse(route_name)).status_code, 200)
