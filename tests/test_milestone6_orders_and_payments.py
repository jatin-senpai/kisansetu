"""
Milestone 6 unit & integration tests for Atomic Offer Acceptance, Overselling Prevention,
Idempotent Order Creation, Cancellation Quantity Restoration, and Off-Platform Payments.
"""

from __future__ import annotations

from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from tests.test_milestone2_auth_rbac_profiles import InMemoryRTDB
from tests.test_milestone5_offers_and_negotiations import _offer_rtdb_tree


class OrderAndAcceptanceTests(SimpleTestCase):
    """Test atomic acceptance transactions, overselling prevention, idempotency, and payments."""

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
                "apps.offers.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                run_transaction=self._run_transaction,
                delete_node=self._delete_node,
            ),
            patch.multiple(
                "apps.orders.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                run_transaction=self._run_transaction,
                delete_node=self._delete_node,
            ),
        )

    def _create_offer(self, buyer_uid: str, qty: int, price_paise: int, idem_key: str) -> str:
        with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": buyer_uid}):
            res = self.api.post(
                reverse("offers_api:offer_list"),
                {
                    "listingId": "lst_wheat_active",
                    "offeredQuantity": qty,
                    "offeredPricePerUnitPaise": price_paise,
                    "deliveryPreference": "farm_pickup",
                    "proposedPickupDate": "2099-01-15",
                    "buyerNotes": "Test bid",
                    "idempotencyKey": idem_key,
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer buyer_tok",
            )
            self.assertEqual(res.status_code, 201)
            return res.data["offer"]["offerId"]

    def test_accept_offer_creates_immutable_order_reserves_qty_and_is_idempotent(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            oid = self._create_offer("uid_buyer_1", qty=30, price_paise=242000, idem_key="idem_off_m6_1")

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                res1 = self.api.post(
                    reverse("offers_api:offer_accept", kwargs={"offer_id": oid}),
                    {"idempotencyKey": "idem_acc_m6_1"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(res1.status_code, 201)
                self.assertFalse(res1.data["idempotentReplay"])
                order_id = res1.data["order"]["orderId"]

                # Verify listing reservation & status
                listing = self.rtdb.read("/listings/lst_wheat_active")
                self.assertEqual(listing["availableQuantity"], 20)
                self.assertEqual(listing["reservedQuantity"], 30)
                self.assertEqual(listing["listingStatus"], "partially_sold")
                self.assertEqual(
                    self.rtdb.read(f"/indexes/listingsByCrop/crop_wheat/lst_wheat_active/availableQuantity"),
                    20,
                )

                # Verify immutable snapshot & order indexes & events
                snapshot = res1.data["order"]["acceptedOfferSnapshot"]
                self.assertEqual(snapshot["agreedPricePerUnitPaise"], 242000)
                self.assertEqual(snapshot["quantity"], 30)
                self.assertEqual(snapshot["totalOrderAmountPaise"], 7260000)
                self.assertIsNotNone(self.rtdb.read(f"/indexes/ordersByFarmer/uid_farmer_1/{order_id}"))
                self.assertIsNotNone(self.rtdb.read(f"/indexes/ordersByBuyer/uid_buyer_1/{order_id}"))
                self.assertTrue(self.rtdb.read(f"/orderEvents/{order_id}"))
                self.assertEqual(self.rtdb.read(f"/offers/{oid}/offerStatus"), "accepted")

                # Idempotent replay does NOT double-reserve quantity or create a second order
                res2 = self.api.post(
                    reverse("offers_api:offer_accept", kwargs={"offer_id": oid}),
                    {"idempotencyKey": "idem_acc_m6_1"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(res2.status_code, 200)
                self.assertTrue(res2.data["idempotentReplay"])
                self.assertEqual(res2.data["order"]["orderId"], order_id)
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/availableQuantity"), 20)

    def test_concurrent_competing_offers_prevent_overselling_and_revert_lock(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            # Listing has 50 QTL. Buyer 1 bids 35 QTL, Buyer 2 bids 25 QTL (35+25 = 60 > 50).
            o1 = self._create_offer("uid_buyer_1", qty=35, price_paise=245000, idem_key="idem_race_b1")
            o2 = self._create_offer("uid_buyer_2", qty=25, price_paise=246000, idem_key="idem_race_b2")

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                ok_res = self.api.post(
                    reverse("offers_api:offer_accept", kwargs={"offer_id": o1}),
                    {"idempotencyKey": "idem_acc_race_1"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(ok_res.status_code, 201)
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/availableQuantity"), 15)

                # Accepting o2 (25 QTL) when only 15 remain -> 409 Conflict
                fail_res = self.api.post(
                    reverse("offers_api:offer_accept", kwargs={"offer_id": o2}),
                    {"idempotencyKey": "idem_acc_race_2"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(fail_res.status_code, 409)
                # Ensure o2 is reverted back to 'pending' (not stuck in 'accepting')
                self.assertEqual(self.rtdb.read(f"/offers/{o2}/offerStatus"), "pending")
                # Ensure listing was not oversold
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/availableQuantity"), 15)

    def test_order_cancellation_restores_listing_quantity_and_permissions_enforced(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            oid = self._create_offer("uid_buyer_1", qty=50, price_paise=245000, idem_key="idem_cancel_1")

            # Buyer cannot accept own offer -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_accept", kwargs={"offer_id": oid}),
                        {"idempotencyKey": "idem_buyer_try_accept"},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer b1",
                    ).status_code,
                    403,
                )

            # Authorised FPO operator accepts full 50 QTL -> listing becomes 'sold'
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_fpo_1"}):
                acc_res = self.api.post(
                    reverse("offers_api:offer_accept", kwargs={"offer_id": oid}),
                    {"idempotencyKey": "idem_fpo_acc_1"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer fpo1",
                )
                self.assertEqual(acc_res.status_code, 201)
                order_id = acc_res.data["order"]["orderId"]
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/listingStatus"), "sold")
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/availableQuantity"), 0)

            # Unrelated Farmer 2 cannot view or cancel order -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_2"}):
                self.assertEqual(
                    self.api.get(
                        reverse("orders_api:order_detail", kwargs={"order_id": order_id}),
                        HTTP_AUTHORIZATION="Bearer f2",
                    ).status_code,
                    403,
                )

            # Farmer 1 cancels pre-dispatch -> quantity restored & listing returns to 'active'
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                cancel_res = self.api.post(
                    reverse("orders_api:order_cancel", kwargs={"order_id": order_id}),
                    {"reason": "Buyer requested reschedule"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(cancel_res.status_code, 200)
                self.assertEqual(cancel_res.data["order"]["orderStatus"], "cancelled")
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/availableQuantity"), 50)
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/reservedQuantity"), 0)
                self.assertEqual(self.rtdb.read("/listings/lst_wheat_active/listingStatus"), "active")

    def test_off_platform_payment_declaration_settlement_and_order_completion(self):
        p1, p2, p3, p4 = self._patch_all()
        with p1, p2, p3, p4:
            oid = self._create_offer("uid_buyer_1", qty=30, price_paise=242000, idem_key="idem_pay_flow")

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                order_id = self.api.post(
                    reverse("offers_api:offer_accept", kwargs={"offer_id": oid}),
                    {"idempotencyKey": "idem_acc_pay_1"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                ).data["order"]["orderId"]

            # Buyer declares off-platform NEFT payment
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                pay_res = self.api.post(
                    reverse("orders_api:declare_payment", kwargs={"order_id": order_id}),
                    {
                        "paymentMethod": "neft",
                        "amountPaise": 7260000,
                        "transactionReference": "NEFT261204009911",
                        "idempotencyKey": "idem_pay_decl_1",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                )
                self.assertEqual(pay_res.status_code, 201)
                pay_id = pay_res.data["payment"]["paymentId"]
                self.assertEqual(self.rtdb.read(f"/orders/{order_id}/paymentStatus"), "pending")

                # Buyer cannot self-verify settlement -> 403
                self.assertEqual(
                    self.api.post(
                        reverse(
                            "orders_api:settle_payment",
                            kwargs={"order_id": order_id, "payment_id": pay_id},
                        ),
                        {},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer b1",
                    ).status_code,
                    403,
                )

            # Farmer verifies settlement & marks order completed
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                settle_res = self.api.post(
                    reverse(
                        "orders_api:settle_payment",
                        kwargs={"order_id": order_id, "payment_id": pay_id},
                    ),
                    {},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(settle_res.status_code, 200)
                self.assertEqual(settle_res.data["payment"]["paymentStatus"], "settled")
                self.assertEqual(self.rtdb.read(f"/orders/{order_id}/paymentStatus"), "paid")

                comp_res = self.api.post(
                    reverse("orders_api:order_complete", kwargs={"order_id": order_id}),
                    {},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(comp_res.status_code, 200)
                self.assertEqual(comp_res.data["order"]["orderStatus"], "completed")

            # Web order detail renders snapshot & payment status cleanly
            self.client.cookies[SESSION_COOKIE_NAME] = "buyer_cookie"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_buyer_1"}):
                page = self.client.get(
                    reverse("orders:buyer_order_detail", kwargs={"order_id": order_id})
                )
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, "Immutable Accepted Offer Snapshot")
                self.assertContains(page, "NEFT261204009911")
