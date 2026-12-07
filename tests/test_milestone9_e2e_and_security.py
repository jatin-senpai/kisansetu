"""
Milestone 9 final end-to-end integration, security/RBAC audit, zero-ORM
verification, and responsive HTML integrity tests (Mocked Firebase Auth & RTDB).

NOTE: Automated tests run offline against InMemoryRTDB and mocked Firebase Auth.
Live Firebase RTDB end-to-end verification requires real `.env` credentials.
"""

from __future__ import annotations

from contextlib import ExitStack
from unittest.mock import patch

from django.apps import apps as django_apps
from django.conf import settings
from django.test import Client, SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from apps.crops.services import seed_demo_catalogue
from apps.market_prices.services import seed_starter_mandis_and_sources
from tests.test_milestone2_auth_rbac_profiles import InMemoryRTDB
from tests.test_milestone8_logistics_notifications_audit import _m8_rtdb_tree


class Milestone9SecurityAndEndToEndTests(SimpleTestCase):
    """Full trade lifecycle E2E test + platform architecture, security & responsive UI checks."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(_m8_rtdb_tree())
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

    def _enter_all_patches(self, stack: ExitStack) -> None:
        stack.enter_context(
            patch.multiple(
                "apps.accounts.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.accounts.admin_services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.crops.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.listings.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                query_by_child=self.rtdb.query_by_child,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.listings.discovery_services",
                read_node=self.rtdb.read,
                query_by_child=self.rtdb.query_by_child,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.offers.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                run_transaction=self._run_transaction,
                delete_node=self._delete_node,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.orders.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                run_transaction=self._run_transaction,
                delete_node=self._delete_node,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.market_prices.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.logistics.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.notifications.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            )
        )
        stack.enter_context(
            patch.multiple(
                "apps.audit.services",
                read_node=self.rtdb.read,
            )
        )

    def test_architecture_zero_orm_and_health_endpoint(self):
        self.assertEqual(settings.DATABASES["default"]["ENGINE"], "django.db.backends.dummy")
        self.assertNotIn("django.contrib.auth", settings.INSTALLED_APPS)
        self.assertNotIn("django.contrib.admin", settings.INSTALLED_APPS)
        self.assertNotIn("django.contrib.sessions", settings.INSTALLED_APPS)
        self.assertEqual(list(django_apps.get_models()), [])

        health = self.client.get(reverse("core:health"))
        self.assertEqual(health.status_code, 200)
        payload = health.json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["databaseBackend"], "firebase_rtdb")
        self.assertFalse(payload["ormDatabasesConfigured"])

    def test_full_marketplace_lifecycle_seed_to_delivery_and_audit(self):
        with ExitStack() as stack:
            self._enter_all_patches(stack)
            seed_demo_catalogue()
            seed_starter_mandis_and_sources()

            # 1. Farmer creates an active wheat listing
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                create_listing = self.api.post(
                    reverse("listings_api:listing_list"),
                    {
                        "cropId": "crop_wheat",
                        "varietyId": "var_wheat_hd3086",
                        "gradeId": "grd_faq",
                        "unitId": "unit_qtl",
                        "title": "E2E Ludhiana Wheat Lot",
                        "description": "Clean Grade FAQ wheat ready for pickup.",
                        "totalQuantity": 40,
                        "askingPricePerUnitPaise": 250000,
                        "minAcceptablePricePerUnitPaise": 238000,
                        "stateCode": "PB",
                        "districtName": "Ludhiana",
                        "pickupLocationSummary": "Samrala Road, Ludhiana",
                        "harvestDate": "2026-12-01",
                        "listingStatus": "active",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(create_listing.status_code, 201)
                listing_id = create_listing.data["listing"]["listingId"]

            # 2. Buyer searches marketplace & sees sanitized listing without private min price
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                search_res = self.api.get(
                    reverse("marketplace_api:listing_search"),
                    {"cropId": "crop_wheat", "stateCode": "PB"},
                    HTTP_AUTHORIZATION="Bearer b1",
                )
                self.assertEqual(search_res.status_code, 200)
                matched = [item for item in search_res.data["results"] if item["listingId"] == listing_id]
                self.assertEqual(len(matched), 1)
                self.assertNotIn("minAcceptablePricePerUnitPaise", matched[0])

                # 3. Buyer places offer for 15 QTL @ 2420 INR
                offer_res = self.api.post(
                    reverse("offers_api:offer_list"),
                    {
                        "listingId": listing_id,
                        "offeredQuantity": 15,
                        "offeredPricePerUnitPaise": 242000,
                        "deliveryPreference": "farm_pickup",
                        "proposedPickupDate": "2099-02-10",
                        "buyerNotes": "Electronic weighbridge slip at loading.",
                        "idempotencyKey": "idem_e2e_offer_1",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                )
                self.assertEqual(offer_res.status_code, 201)
                offer_id = offer_res.data["offer"]["offerId"]

            # 4. Farmer counters to 2460 INR, then accepts offer atomically -> Order created
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                counter_res = self.api.post(
                    reverse("offers_api:offer_counter", kwargs={"offer_id": offer_id}),
                    {
                        "offeredQuantity": 15,
                        "offeredPricePerUnitPaise": 246000,
                        "notes": "2460/QTL loaded on farm trolley.",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(counter_res.status_code, 200)
                self.assertEqual(counter_res.data["offer"]["offerStatus"], "countered")

                accept_res = self.api.post(
                    reverse("offers_api:offer_accept", kwargs={"offer_id": offer_id}),
                    {
                        "deliveryDestinationSummary": "Karnal Grain Mandi, HR",
                        "idempotencyKey": "idem_e2e_accept_1",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(accept_res.status_code, 201)
                order_id = accept_res.data["order"]["orderId"]

            # Listing availableQuantity reduced cleanly from 40 -> 25
            self.assertEqual(self.rtdb.read(f"/listings/{listing_id}/availableQuantity"), 25)
            self.assertEqual(self.rtdb.read(f"/listings/{listing_id}/listingStatus"), "partially_sold")

            # 5. Buyer declares off-platform payment & assigns transporter
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                pay_res = self.api.post(
                    reverse("orders_api:declare_payment", kwargs={"order_id": order_id}),
                    {
                        "paymentMethod": "neft",
                        "amountPaise": 15 * 246000,
                        "transactionReference": "NEFT202612060099",
                        "idempotencyKey": "idem_e2e_pay_1",
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                )
                self.assertEqual(pay_res.status_code, 201)
                payment_id = pay_res.data["payment"]["paymentId"]

                assign_res = self.api.post(
                    reverse("logistics_api:api_assign_order_transport", kwargs={"order_id": order_id}),
                    {
                        "transporterUid": "uid_transporter_1",
                        "vehicleNumber": "PB-10-XY-9001",
                        "vehicleType": "truck_16t",
                        "scheduledPickupAt": "2026-12-08T08:00:00Z",
                        "freightFeePaise": 300000,
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                )
                self.assertEqual(assign_res.status_code, 201)
                job_id = assign_res.data["job"]["jobId"]

            # 6. Farmer settles off-platform payment
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                settle_res = self.api.post(
                    reverse(
                        "orders_api:settle_payment",
                        kwargs={"order_id": order_id, "payment_id": payment_id},
                    ),
                    {},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(settle_res.status_code, 200)
                self.assertEqual(self.rtdb.read(f"/orders/{order_id}/paymentStatus"), "paid")

            # 7. Transporter completes pickup -> transit -> delivery with POD
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_transporter_1"}):
                for status_payload in (
                    {"targetStatus": "picked_up"},
                    {"targetStatus": "in_transit"},
                    {"targetStatus": "delivered", "proofOfDeliveryRef": "POD-E2E-2026"},
                ):
                    upd = self.api.post(
                        reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                        status_payload,
                        format="json",
                        HTTP_AUTHORIZATION="Bearer t1",
                    )
                    self.assertEqual(upd.status_code, 200)

            self.assertEqual(self.rtdb.read(f"/orders/{order_id}/orderStatus"), "delivered")

            # 8. Farmer completes order & checks notifications
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                comp = self.api.post(
                    reverse("orders_api:order_complete", kwargs={"order_id": order_id}),
                    {},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(comp.status_code, 200)
                self.assertEqual(self.rtdb.read(f"/orders/{order_id}/orderStatus"), "completed")

                f_ntf = self.api.get(reverse("notifications_api:api_list"), HTTP_AUTHORIZATION="Bearer f1")
                self.assertEqual(f_ntf.status_code, 200)
                self.assertGreaterEqual(f_ntf.data["unreadCount"], 2)

            # 9. Admin inspects full audit trail
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_admin_1"}):
                audit_res = self.api.get(reverse("audit_api:api_events"), HTTP_AUTHORIZATION="Bearer adm1")
                self.assertEqual(audit_res.status_code, 200)
                actions = {ev["action"] for ev in audit_res.data["results"]}
                self.assertIn("listing.created", actions)
                self.assertIn("transport.assigned", actions)
                self.assertIn("transport.status_updated", actions)

    def test_unauthenticated_and_csrf_and_cross_role_rbac_matrix(self):
        with ExitStack() as stack:
            self._enter_all_patches(stack)

            # Unauthenticated API endpoints must deny (401/403)
            for route_name in (
                "listings_api:listing_list",
                "marketplace_api:listing_search",
                "offers_api:offer_list",
                "orders_api:order_list",
                "logistics_api:api_jobs_list",
                "notifications_api:api_list",
                "audit_api:api_events",
            ):
                res = self.api.get(reverse(route_name))
                self.assertIn(res.status_code, (401, 403), msg=f"{route_name} leaked without auth")

            # Unauthenticated protected web routes redirect to login
            for web_name in (
                "profiles:farmer_dashboard",
                "listings:buyer_browse",
                "organisations:fpo_dashboard",
                "logistics:transporter_jobs",
                "notifications:inbox",
                "accounts:admin_dashboard",
                "audit:admin_logs",
            ):
                res = self.client.get(reverse(web_name))
                self.assertEqual(res.status_code, 302, msg=f"{web_name} did not redirect anonymous user")

            # CSRF enforcement on cookie-authenticated POST without CSRF token
            csrf_client = Client(enforce_csrf_checks=True)
            csrf_client.cookies[SESSION_COOKIE_NAME] = "sess_f1"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_farmer_1"}):
                csrf_fail = csrf_client.post(reverse("notifications:mark_all_read"))
                self.assertEqual(csrf_fail.status_code, 403)

            # Cross-role vertical & horizontal access denied
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                self.assertEqual(
                    self.api.get(reverse("audit_api:api_events"), HTTP_AUTHORIZATION="Bearer f1").status_code,
                    403,
                )
                self.assertEqual(
                    self.api.post(
                        reverse("market_prices_api:market_price_list"),
                        {},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer f1",
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    self.api.get(reverse("logistics_api:api_jobs_list"), HTTP_AUTHORIZATION="Bearer f1").status_code,
                    403,
                )

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_transporter_1"}):
                self.assertEqual(
                    self.api.post(
                        reverse("offers_api:offer_list"),
                        {},
                        format="json",
                        HTTP_AUTHORIZATION="Bearer t1",
                    ).status_code,
                    403,
                )

    def test_responsive_viewport_and_no_stale_milestone_badges(self):
        with ExitStack() as stack:
            self._enter_all_patches(stack)
            seed_demo_catalogue()

            for url_name in ("core:landing", "crops:catalogue_list", "accounts:login"):
                resp = self.client.get(reverse(url_name))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, 'name="viewport"')
                self.assertContains(resp, "bootstrap@5.3.3")
                self.assertContains(resp, "navbar-toggler")

            self.client.cookies[SESSION_COOKIE_NAME] = "sess_b1"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_buyer_1"}):
                buyer_page = self.client.get(reverse("listings:buyer_browse"))
                self.assertEqual(buyer_page.status_code, 200)
                self.assertNotContains(buyer_page, ">M5<")
                self.assertContains(buyer_page, reverse("offers:buyer_offers"))
                self.assertContains(buyer_page, reverse("orders:buyer_orders"))
