"""
Milestone 8 unit & integration tests for Transporter Workflow, Notifications,
and Admin-Only Audit Logs (using mocked Firebase Auth & InMemoryRTDB).

NOTE: All tests here run offline against InMemoryRTDB and mocked Firebase Auth.
Live Firebase RTDB end-to-end verification requires real `.env` credentials.
"""

from __future__ import annotations

from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from apps.crops.services import seed_demo_catalogue
from tests.test_milestone2_auth_rbac_profiles import InMemoryRTDB
from tests.test_milestone6_orders_and_payments import _offer_rtdb_tree


def _m8_rtdb_tree() -> dict:
    tree = _offer_rtdb_tree()
    tree["users"]["uid_transporter_1"] = {
        "schemaVersion": 1,
        "uid": "uid_transporter_1",
        "role": "transporter",
        "accountStatus": "active",
        "fullName": "Harpreet Logistics",
        "email": "harpreet@example.com",
        "phoneNumber": "+919876500111",
        "stateCode": "PB",
        "districtName": "Ludhiana",
        "orgId": None,
        "preferredLanguage": "en",
        "createdAt": "2026-12-01T08:00:00Z",
        "updatedAt": "2026-12-01T08:00:00Z",
    }
    tree["users"]["uid_transporter_2"] = {
        "schemaVersion": 1,
        "uid": "uid_transporter_2",
        "role": "transporter",
        "accountStatus": "active",
        "fullName": "Satnam Freight",
        "email": "satnam@example.com",
        "phoneNumber": "+919876500222",
        "stateCode": "HR",
        "districtName": "Karnal",
        "orgId": None,
        "preferredLanguage": "en",
        "createdAt": "2026-12-01T08:00:00Z",
        "updatedAt": "2026-12-01T08:00:00Z",
    }
    tree["users"]["uid_buyer_other"] = {
        "schemaVersion": 1,
        "uid": "uid_buyer_other",
        "role": "buyer",
        "accountStatus": "active",
        "fullName": "Other Buyer",
        "email": "otherbuyer@example.com",
        "phoneNumber": "+919876500333",
        "stateCode": "HR",
        "districtName": "Ambala",
        "orgId": None,
        "preferredLanguage": "en",
        "createdAt": "2026-12-01T08:00:00Z",
        "updatedAt": "2026-12-01T08:00:00Z",
    }
    tree["orders"] = {
        "ord_m8_1": {
            "schemaVersion": 1,
            "orderId": "ord_m8_1",
            "listingId": "lst_wheat_active",
            "offerId": "off_m8_1",
            "farmerUid": "uid_farmer_1",
            "buyerUid": "uid_buyer_1",
            "orgId": "org_fpo_1",
            "quantity": 12,
            "unitId": "unit_qtl",
            "unitCode": "QTL",
            "agreedPricePerUnitPaise": 245000,
            "totalOrderAmountPaise": 2940000,
            "currency": "INR",
            "orderStatus": "confirmed",
            "paymentStatus": "unpaid",
            "deliveryPreference": "farm_pickup",
            "pickupLocationSummary": "Samrala, Ludhiana, PB",
            "deliveryDestinationSummary": "Sector 12 Grain Market, Karnal, HR",
            "acceptedOfferSnapshot": {"cropName": "Wheat"},
            "idempotencyKey": "idem_ord_m8_1",
            "createdAt": "2026-12-01T10:00:00Z",
            "updatedAt": "2026-12-01T10:00:00Z",
        }
    }
    tree["indexes"]["ordersByFarmer"] = {"uid_farmer_1": {"ord_m8_1": {"orderStatus": "confirmed"}}}
    tree["indexes"]["ordersByBuyer"] = {"uid_buyer_1": {"ord_m8_1": {"orderStatus": "confirmed"}}}
    tree["indexes"]["ordersByStatus"] = {"confirmed": {"ord_m8_1": True}}
    return tree


class LogisticsNotificationsAuditTests(SimpleTestCase):
    """Test transport job lifecycle, cross-transporter isolation, notifications, and audit RBAC."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(_m8_rtdb_tree())
        self.api = APIClient()
        with patch.multiple(
            "apps.crops.services",
            read_node=self.rtdb.read,
            update_paths=self.rtdb.update,
            query_by_child=self.rtdb.query_by_child,
        ):
            seed_demo_catalogue()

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
                "apps.orders.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
                run_transaction=self._run_transaction,
            ),
            patch.multiple(
                "apps.logistics.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            ),
            patch.multiple(
                "apps.notifications.services",
                read_node=self.rtdb.read,
                update_paths=self.rtdb.update,
            ),
            patch.multiple(
                "apps.audit.services",
                read_node=self.rtdb.read,
            ),
        )

    def _assign_sample_job(self) -> str:
        with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
            res = self.api.post(
                reverse("logistics_api:api_assign_order_transport", kwargs={"order_id": "ord_m8_1"}),
                {
                    "transporterUid": "uid_transporter_1",
                    "vehicleNumber": "PB-10-GH-4421",
                    "vehicleType": "truck_16t",
                    "scheduledPickupAt": "2026-12-07T09:00:00Z",
                    "freightFeePaise": 250000,
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer b1",
            )
            self.assertEqual(res.status_code, 201)
            return res.data["job"]["jobId"]

    def test_assign_transporter_validation_indexes_and_authorisation(self):
        p1, p2, p3, p4, p5 = self._patch_all()
        with p1, p2, p3, p4, p5:
            # Unrelated buyer cannot assign transport -> 403
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_other"}):
                unauth = self.api.post(
                    reverse("logistics_api:api_assign_order_transport", kwargs={"order_id": "ord_m8_1"}),
                    {
                        "transporterUid": "uid_transporter_1",
                        "vehicleNumber": "PB-10-GH-4421",
                        "vehicleType": "truck_16t",
                        "scheduledPickupAt": "2026-12-07T09:00:00Z",
                        "freightFeePaise": 250000,
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b_other",
                )
                self.assertEqual(unauth.status_code, 403)

            # Assigning non-transporter UID rejected -> 400
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}):
                bad = self.api.post(
                    reverse("logistics_api:api_assign_order_transport", kwargs={"order_id": "ord_m8_1"}),
                    {
                        "transporterUid": "uid_farmer_1",
                        "vehicleNumber": "PB-10-GH-4421",
                        "vehicleType": "truck_16t",
                        "scheduledPickupAt": "2026-12-07T09:00:00Z",
                        "freightFeePaise": 250000,
                    },
                    format="json",
                    HTTP_AUTHORIZATION="Bearer b1",
                )
                self.assertEqual(bad.status_code, 400)

            job_id = self._assign_sample_job()

            # Indexes and order status updated atomically
            self.assertIsNotNone(self.rtdb.read(f"/transportJobs/{job_id}"))
            self.assertIsNotNone(self.rtdb.read(f"/indexes/transportJobsByTransporter/uid_transporter_1/{job_id}"))
            self.assertTrue(self.rtdb.read(f"/indexes/transportJobsByOrder/ord_m8_1/{job_id}"))
            self.assertEqual(self.rtdb.read("/orders/ord_m8_1/orderStatus"), "transport_assigned")
            self.assertEqual(
                self.rtdb.read("/indexes/ordersByFarmer/uid_farmer_1/ord_m8_1/orderStatus"),
                "transport_assigned",
            )
            self.assertEqual(
                self.rtdb.read("/indexes/ordersByBuyer/uid_buyer_1/ord_m8_1/orderStatus"),
                "transport_assigned",
            )

            # Assigned transporter received notification
            ntfs = self.rtdb.read("/notifications/uid_transporter_1") or {}
            self.assertEqual(len(ntfs), 1)
            ntf_doc = next(iter(ntfs.values()))
            self.assertEqual(ntf_doc["notificationType"], "transport_assigned")
            self.assertEqual(ntf_doc["entityId"], job_id)

    def test_transporter_cross_job_isolation_and_delivery_state_machine(self):
        p1, p2, p3, p4, p5 = self._patch_all()
        with p1, p2, p3, p4, p5:
            job_id = self._assign_sample_job()

            # Transporter 2 cannot see or update Transporter 1's job
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_transporter_2"}):
                list_res = self.api.get(reverse("logistics_api:api_jobs_list"), HTTP_AUTHORIZATION="Bearer t2")
                self.assertEqual(list_res.status_code, 200)
                self.assertEqual(list_res.data["count"], 0)

                detail_res = self.api.get(
                    reverse("logistics_api:api_job_detail", kwargs={"job_id": job_id}),
                    HTTP_AUTHORIZATION="Bearer t2",
                )
                self.assertEqual(detail_res.status_code, 403)

                upd_res = self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "picked_up"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t2",
                )
                self.assertEqual(upd_res.status_code, 403)

            # Transporter 1 drives full valid workflow and is blocked on invalid skips
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_transporter_1"}):
                own_list = self.api.get(reverse("logistics_api:api_jobs_list"), HTTP_AUTHORIZATION="Bearer t1")
                self.assertEqual(own_list.status_code, 200)
                self.assertEqual(own_list.data["count"], 1)

                # Cannot skip directly from assigned -> delivered
                bad_skip = self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "delivered", "proofOfDeliveryRef": "POD-SKIP"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )
                self.assertEqual(bad_skip.status_code, 400)

                # assigned -> picked_up
                s1 = self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "picked_up", "notes": "Loaded 12 QTL wheat bags."},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )
                self.assertEqual(s1.status_code, 200)
                self.assertEqual(self.rtdb.read("/orders/ord_m8_1/orderStatus"), "in_transit")
                self.assertIsNotNone(s1.data["job"]["actualPickupAt"])

                # picked_up -> in_transit
                s2 = self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "in_transit"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )
                self.assertEqual(s2.status_code, 200)

                # delivered without POD reference rejected -> 400
                no_pod = self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "delivered"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )
                self.assertEqual(no_pod.status_code, 400)

                # in_transit -> delivered with POD
                s3 = self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "delivered", "proofOfDeliveryRef": "POD-KNL-8891"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )
                self.assertEqual(s3.status_code, 200)
                self.assertEqual(s3.data["job"]["proofOfDeliveryRef"], "POD-KNL-8891")
                self.assertIsNotNone(s3.data["job"]["actualDeliveryAt"])
                self.assertEqual(self.rtdb.read("/orders/ord_m8_1/orderStatus"), "delivered")
                self.assertEqual(
                    self.rtdb.read(f"/indexes/transportJobsByTransporter/uid_transporter_1/{job_id}/transportStatus"),
                    "delivered",
                )

                # Further transitions from delivered rejected -> 400
                after_done = self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "in_transit"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )
                self.assertEqual(after_done.status_code, 400)

    def test_notifications_ownership_mark_read_and_admin_only_audit_logs(self):
        p1, p2, p3, p4, p5 = self._patch_all()
        with p1, p2, p3, p4, p5:
            job_id = self._assign_sample_job()

            # Deliver so farmer & buyer receive notifications
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_transporter_1"}):
                self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "picked_up"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )
                self.api.post(
                    reverse("logistics_api:api_job_status", kwargs={"job_id": job_id}),
                    {"targetStatus": "delivered", "proofOfDeliveryRef": "POD-01"},
                    format="json",
                    HTTP_AUTHORIZATION="Bearer t1",
                )

            # Transporter reads & marks own notification read; farmer cannot read transporter's notification
            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_transporter_1"}):
                t_list = self.api.get(reverse("notifications_api:api_list"), HTTP_AUTHORIZATION="Bearer t1")
                self.assertEqual(t_list.status_code, 200)
                self.assertEqual(t_list.data["unreadCount"], 1)
                t_nid = t_list.data["results"][0]["notificationId"]

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}):
                # Farmer cannot mark transporter's notification read -> 404 (isolated under /notifications/{uid})
                cross_read = self.api.post(
                    reverse("notifications_api:api_mark_read", kwargs={"notification_id": t_nid}),
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(cross_read.status_code, 404)

                # Farmer reads and marks all own notifications read
                f_list = self.api.get(reverse("notifications_api:api_list"), HTTP_AUTHORIZATION="Bearer f1")
                self.assertEqual(f_list.status_code, 200)
                self.assertEqual(f_list.data["unreadCount"], 1)

                mark_all = self.api.post(reverse("notifications_api:api_mark_all_read"), HTTP_AUTHORIZATION="Bearer f1")
                self.assertEqual(mark_all.status_code, 200)
                self.assertEqual(mark_all.data["markedCount"], 1)

                f_after = self.api.get(
                    reverse("notifications_api:api_list") + "?unread=1",
                    HTTP_AUTHORIZATION="Bearer f1",
                )
                self.assertEqual(f_after.data["unreadCount"], 0)
                self.assertEqual(len(f_after.data["results"]), 0)

            # Audit logs strictly admin-only
            for uid in ("uid_farmer_1", "uid_buyer_1", "uid_transporter_1", "uid_fpo_1"):
                with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": uid}):
                    denied = self.api.get(reverse("audit_api:api_events"), HTTP_AUTHORIZATION=f"Bearer {uid}")
                    self.assertEqual(denied.status_code, 403)

            with patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_admin_1"}):
                adm_res = self.api.get(
                    reverse("audit_api:api_events"),
                    {"action": "transport."},
                    HTTP_AUTHORIZATION="Bearer adm1",
                )
                self.assertEqual(adm_res.status_code, 200)
                self.assertGreaterEqual(adm_res.data["count"], 3)
                actions = {ev["action"] for ev in adm_res.data["results"]}
                self.assertIn("transport.assigned", actions)
                self.assertIn("transport.status_updated", actions)

    def test_web_views_transporter_notifications_and_admin_audit_logs(self):
        p1, p2, p3, p4, p5 = self._patch_all()
        with p1, p2, p3, p4, p5:
            job_id = self._assign_sample_job()

            # Transporter dashboard, assigned jobs list, job detail & notification inbox
            self.client.cookies[SESSION_COOKIE_NAME] = "sess_t1"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_transporter_1"}):
                jobs_page = self.client.get(reverse("logistics:transporter_jobs"))
                self.assertEqual(jobs_page.status_code, 200)
                self.assertContains(jobs_page, job_id)

                detail_page = self.client.get(reverse("logistics:transporter_job_detail", kwargs={"job_id": job_id}))
                self.assertEqual(detail_page.status_code, 200)
                self.assertContains(detail_page, "PB-10-GH-4421")

                ntf_page = self.client.get(reverse("notifications:inbox"))
                self.assertEqual(ntf_page.status_code, 200)
                self.assertContains(ntf_page, "New pickup assigned")

                # Non-admin blocked from /admin-panel/audit-logs/ -> 403
                audit_denied = self.client.get(reverse("audit:admin_logs"))
                self.assertEqual(audit_denied.status_code, 403)

            # Admin views /admin-panel/audit-logs/ -> 200
            self.client.cookies[SESSION_COOKIE_NAME] = "sess_adm"
            with patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_admin_1"}):
                audit_page = self.client.get(reverse("audit:admin_logs"))
                self.assertEqual(audit_page.status_code, 200)
                self.assertContains(audit_page, "transport.assigned")
