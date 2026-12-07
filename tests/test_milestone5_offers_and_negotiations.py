"""
Milestone 5 unit & integration tests for Offers, Counteroffers, Version History,
Idempotency, and Side-by-Side Offer Comparison (Mocked Firebase RTDB).
"""

from __future__ import annotations

from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from tests.test_milestone2_auth_rbac_profiles import InMemoryRTDB
from tests.test_milestone4_buyer_discovery import _discovery_rtdb_tree


def _offer_rtdb_tree() -> dict:
    tree = _discovery_rtdb_tree()
    tree["users"]["uid_buyer_2"] = {
        "schemaVersion": 1,
        "uid": "uid_buyer_2",
        "username": "buyer_two",
        "fullName": "Vikramjit Trading Co",
        "role": "buyer",
        "accountStatus": "active",
        "phoneNumber": "+919812099999",
        "email": "buyer2@example.in",
        "preferredLanguage": "en",
        "stateCode": "PB",
        "districtName": "Patiala",
        "orgId": None,
        "verificationStatus": "verified",
    }
    tree["publicProfiles"]["uid_buyer_2"] = {
        "displayName": "Vikramjit T.",
        "role": "buyer",
        "stateName": "Punjab",
        "districtName": "Patiala",
        "verificationBadge": "verified",
        "completedOrdersCount": 6,
    }
    tree["publicProfiles"]["uid_buyer_1"]["stateName"] = "Haryana"
    tree["publicProfiles"]["uid_buyer_1"]["districtName"] = "Karnal"
    tree["publicProfiles"]["uid_buyer_1"]["verificationBadge"] = "verified"
    return tree


class OfferAndNegotiationTests(SimpleTestCase):
    """Test offer creation, idempotency, immutable versions, comparison, and RBAC."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(_offer_rtdb_tree())
        self.api = APIClient()

    def _run_transaction(self, path: str, update_fn):
        current = self.rtdb.read(path)
        new_val = update_fn(current)
        self.rtdb.update({path: new_val})
        return new_val

    def _delete_node(self, path: str):
        parts = [p for p in path.strip("/").split("/") if p]
        node = self.rtdb.tree
        for part in parts[:-1]:
            if not isinstance(node, dict) or part not in node:
                return
            node = node[part]
        if isinstance(node, dict):
            node.pop(parts[-1], None)

    def _patch_all(self):
        return (
            patch.multiple(
                "apps.accounts.services",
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
            patch.multiple(
                "apps.listings.discovery_services",
                read_node=self.rtdb.read,
                query_by_child=self.rtdb.query_by_child,
            ),
            patch.multiple(
                "apps.offers.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                run_transaction=self._run_transaction,
                delete_node=self._delete_node,
            ),
        )

    def _valid_offer_payload(self, **overrides):
        data = {
            "listingId": "lst_wheat_active",
            "offeredQuantity": 30,
            "offeredPricePerUnitPaise": 242000,
            "deliveryPreference": "farm_pickup",
            "proposedPickupDate": "2099-01-15",
            "buyerNotes": "10-ton truck with electronic weighbridge slip.",
            "idempotencyKey": "idem_test_offer_001",
        }
        data.update(overrides)
        return data

    def test_offer_creation_idempotency_and_indexes(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4, patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
            res1 = self.api.post(
                reverse("offers_api:offer_list"),
                self._valid_offer_payload(),
                format="json",
                HTTP_AUTHORIZATION="Bearer b1",
            )
            self.assertEqual(res1.status_code, 201)
            self.assertFalse(res1.data["idempotentReplay"])
            oid = res1.data["offer"]["offerId"]
            self.assertEqual(res1.data["offer"]["totalOfferAmountPaise"], 7260000)
            self.assertEqual(res1.data["offer"]["unitCode"], "QTL")

            # Verify indexes, v1 version, notification, and activeOfferCount
            self.assertIsNotNone(self.rtdb.read(f"/offerVersions/{oid}/v1"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/offersByListing/lst_wheat_active/{oid}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/offersByBuyer/uid_buyer_1/{oid}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/offersByFarmer/uid_farmer_1/{oid}"))
            self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/activeOfferCount"), 1)
            self.assertTrue(self.rtdb.read("/notifications/uid_farmer_1"))

            # Duplicate request with same idempotencyKey replays same offer (200)
            res2 = self.api.post(
                reverse("offers_api:offer_list"),
                self._valid_offer_payload(),
                format="json",
                HTTP_AUTHORIZATION="Bearer b1",
            )
            self.assertEqual(res2.status_code, 200)
            self.assertTrue(res2.data["idempotentReplay"])
            self.assertEqual(res2.data["offer"]["offerId"], oid)

    def test_offer_validation_and_role_restrictions(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            # Farmer cannot submit offer -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_list"),
                        self._valid_offer_payload(),
                        format="json",
                        HTTP_AUTHORIZATION="Bearer f1",
                    ).status_code,
                    403,
                )

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                # Exceeds available quantity (50) -> 400
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_list"),
                        self._valid_offer_payload(offeredQuantity=60, idempotencyKey="idem_too_much_qty"),
                        format="json",
                        HTTP_AUTHORIZATION="Bearer b1",
                    ).status_code,
                    400,
                )
                # Paused listing -> 400
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_list"),
                        self._valid_offer_payload(listingId="lst_wheat_paused", idempotencyKey="idem_paused_lst"),
                        format="json",
                        HTTP_AUTHORIZATION="Bearer b1",
                    ).status_code,
                    400,
                )

    def test_counteroffer_preserves_versions_and_comparison_highlights_best_bid(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            # Buyer 1 submits 2,420/QTL
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                o1 = self.api.post(
                    reverse("offers_api:offer_list"),
                    self._valid_offer_payload(offeredPricePerUnitPaise=242000, idempotencyKey="idem_b1_001"),
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                ).data["offer"]["offerId"]

            # Buyer 2 submits higher bid 2,480/QTL
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_2"}):
                o2 = self.api.post(
                    reverse("offers_api:offer_list"),
                    self._valid_offer_payload(offeredPricePerUnitPaise=248000, idempotencyKey="idem_b2_001"),
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b2",
                ).data["offer"]["offerId"]

            # Farmer counters Buyer 1's offer at 2,460/QTL
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                c_res = self.api.post(
                    reverse("offers_api:offer_counter", kwargs={"offer_id": o1}),
                    {"offeredQuantity": 30, "offeredPricePerUnitPaise": 246000, "notes": "Meet at 2,460/QTL."},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(c_res.status_code, 200)
                self.assertEqual(c_res.data["offer"]["currentVersion"], 2)
                self.assertEqual(c_res.data["offer"]["offerStatus"], "countered")

                # Verify v1 was NOT overwritten and v2 was appended
                detail = self.api.get(
                    reverse("offers_api:offer_detail", kwargs={"offer_id": o1}),
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(len(detail.data["versions"]), 2)
                self.assertEqual(detail.data["versions"][0]["offeredPricePerUnitPaise"], 242000)
                self.assertEqual(detail.data["versions"][1]["offeredPricePerUnitPaise"], 246000)

                # Side-by-side comparison marks o2 (2,480/QTL) as highest open bid
                cmp_res = self.api.get(
                    reverse("offers_api:offer_compare", kwargs={"listing_id": "lst_wheat_active"}),
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(cmp_res.status_code, 200)
                self.assertEqual(cmp_res.data["offers"][0]["offerId"], o2)
                self.assertTrue(cmp_res.data["offers"][0]["isBestOpenPrice"])
                self.assertFalse(cmp_res.data["offers"][1]["isBestOpenPrice"])

    def test_cross_user_offer_isolation_reject_and_withdraw(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                oid = self.api.post(
                    reverse("offers_api:offer_list"),
                    self._valid_offer_payload(idempotencyKey="idem_isolation_1"),
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                ).data["offer"]["offerId"]

            # Buyer 2 cannot view or withdraw Buyer 1's offer -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_2"}):
                self.assertEqual(
                    self.api.get(
                        reverse("offers_api:offer_detail", kwargs={"offer_id": oid}),
                        HTTP_AUTHORIZATION="Bearer b2",
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_withdraw", kwargs={"offer_id": oid}),
                        {},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer b2",
                    ).status_code,
                    403,
                )

            # Farmer 2 cannot view, reject, or compare Farmer 1's listing -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_2"}):
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_reject", kwargs={"offer_id": oid}),
                        {},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer f2",
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    self.api.get(
                        reverse("offers_api:offer_compare", kwargs={"listing_id": "lst_wheat_active"}),
                        HTTP_AUTHORIZATION="Bearer f2",
                    ).status_code,
                    403,
                )

            # Authorised FPO operator CAN view and reject member farmer's offer
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_fpo_1"}):
                rej_res = self.api.post(
                    reverse("offers_api:offer_reject", kwargs={"offer_id": oid}),
                    {"notes": "Price too low for FPO lot."},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer fpo1",
                )
                self.assertEqual(rej_res.status_code, 200)
                self.assertEqual(rej_res.data["offer"]["offerStatus"], "rejected")
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/activeOfferCount"), 0)

            # Cannot counter an already-rejected offer -> 400
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_counter", kwargs={"offer_id": oid}),
                        {"offeredQuantity": 30, "offeredPricePerUnitPaise": 250000},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer b1",
                    ).status_code,
                    400,
                )

    def test_web_offer_compare_and_detail_pages_render_for_roles(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                oid = self.api.post(
                    reverse("offers_api:offer_list"),
                    self._valid_offer_payload(idempotencyKey="idem_web_page_1"),
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                ).data["offer"]["offerId"]

            self.client.cookies[SESSION_COOKIE_NAME] = "farmer_cookie"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_farmer_1"}):
                cmp_page = self.client.get(
                    reverse("offers:farmer_compare_offers", kwargs={"listing_id": "lst_wheat_active"})
                )
                self.assertEqual(cmp_page.status_code, 200)
                self.assertContains(cmp_page, "Highest Open Bid")

                detail_page = self.client.get(
                    reverse("offers:farmer_offer_detail", kwargs={"offer_id": oid})
                )
                self.assertEqual(detail_page.status_code, 200)
                self.assertContains(detail_page, "Offer Versions")
