"""
Milestone 2 unit & integration tests (using mocked Firebase Admin / Auth / RTDB).

NOTE: These tests mock Firebase network calls so they run offline without live
Firebase credentials. Live end-to-end verification against a real Firebase project
requires configuring `.env` with real service-account credentials and Web API key.
"""

from __future__ import annotations

import copy
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.constants import SESSION_COOKIE_NAME
from apps.accounts.serializers import RegisterSerializer
from services.firebase.client import (
    get_firebase_app,
    get_firebase_status,
    is_firebase_configured,
    reset_firebase_app_for_tests,
)
from services.firebase.exceptions import FirebaseAuthError, FirebaseNotConfiguredError


class InMemoryRTDB:
    """Simple in-memory JSON tree mimicking Firebase RTDB paths for mocked tests."""

    def __init__(self, initial: dict | None = None):
        self.tree = copy.deepcopy(initial or {})

    def read(self, path: str, shallow: bool = False):
        parts = [p for p in path.strip("/").split("/") if p]
        node = self.tree
        for part in parts:
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return copy.deepcopy(node)

    def update(self, updates: dict):
        for raw_path, value in updates.items():
            parts = [p for p in raw_path.strip("/").split("/") if p]
            node = self.tree
            for part in parts[:-1]:
                if part not in node or not isinstance(node[part], dict):
                    node[part] = {}
                node = node[part]
            node[parts[-1]] = copy.deepcopy(value)

    def query_by_child(self, path: str, child_key: str, equal_to=None, **kwargs):
        data = self.read(path)
        if not isinstance(data, dict):
            return {}
        out = {}
        for k, v in data.items():
            if isinstance(v, dict) and v.get(child_key) == equal_to:
                out[k] = copy.deepcopy(v)
        return out


class FirebaseInitializationTests(SimpleTestCase):
    """Verify graceful failure when Firebase credentials are missing (never faking live state)."""

    def tearDown(self):
        reset_firebase_app_for_tests()

    @override_settings(
        FIREBASE_DATABASE_URL="",
        FIREBASE_CREDENTIALS_PATH="",
        FIREBASE_CREDENTIALS_JSON="",
        FIREBASE_WEB_API_KEY="",
    )
    def test_missing_credentials_reported_honestly(self):
        reset_firebase_app_for_tests()
        self.assertFalse(is_firebase_configured())
        status_info = get_firebase_status(check_live=True)
        self.assertFalse(status_info["configured"])
        self.assertFalse(status_info["connected"])
        self.assertIsNotNone(status_info["error"])
        with self.assertRaises(FirebaseNotConfiguredError):
            get_firebase_app()

    @override_settings(
        FIREBASE_DATABASE_URL="https://demo-project.firebaseio.com",
        FIREBASE_CREDENTIALS_PATH="nonexistent/path/serviceAccount.json",
        FIREBASE_CREDENTIALS_JSON="",
    )
    def test_missing_credentials_file_raises_not_configured(self):
        reset_firebase_app_for_tests()
        with self.assertRaises(FirebaseNotConfiguredError):
            get_firebase_app()

    @override_settings(
        FIREBASE_DATABASE_URL="https://demo-project.firebaseio.com",
        FIREBASE_CREDENTIALS_JSON="{invalid-json",
        FIREBASE_CREDENTIALS_PATH="",
    )
    def test_invalid_json_credentials_raises_not_configured(self):
        reset_firebase_app_for_tests()
        with self.assertRaises(FirebaseNotConfiguredError):
            get_firebase_app()


class RegistrationAndLoginValidationTests(SimpleTestCase):
    """Verify serializer input validation and blocked admin self-registration."""

    def test_admin_self_registration_is_rejected(self):
        serializer = RegisterSerializer(
            data={
                "email": "attacker@example.in",
                "password": "StrongPassword123",
                "username": "admin_wannabe",
                "fullName": "Test User",
                "role": "admin",
                "phoneNumber": "+919876500001",
                "stateCode": "PB",
                "districtName": "Ludhiana",
            }
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("role", serializer.errors)

    def test_invalid_district_outside_punjab_haryana_rejected(self):
        serializer = RegisterSerializer(
            data={
                "email": "farmer@example.in",
                "password": "StrongPassword123",
                "username": "farmer_pune",
                "fullName": "Test Farmer",
                "role": "farmer",
                "phoneNumber": "+919876500001",
                "stateCode": "PB",
                "districtName": "Pune",
            }
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("non_field_errors", serializer.errors)

    def test_valid_fpo_operator_registration_payload(self):
        serializer = RegisterSerializer(
            data={
                "email": "lead@satlujfpo.example.in",
                "password": "StrongPassword123",
                "username": "satluj_lead_01",
                "fullName": "Manpreet Kaur",
                "role": "fpo_operator",
                "phoneNumber": "+919876500002",
                "stateCode": "PB",
                "districtName": "ludhiana",
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["districtName"], "Ludhiana")


class MockedAuthSessionAndRBACTests(SimpleTestCase):
    """Test Firebase Auth flow, HTTP-only session cookies, logout, RBAC, and profiles."""

    def setUp(self):
        self.rtdb = InMemoryRTDB(
            {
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
                        "orgId": None,
                        "verificationStatus": "unverified",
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
                        "verificationStatus": "unverified",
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
                        "verificationStatus": "unverified",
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
                        "orgId": None,
                        "verificationStatus": "unverified",
                    },
                    "uid_transporter_1": {
                        "schemaVersion": 1,
                        "uid": "uid_transporter_1",
                        "username": "transporter_1",
                        "fullName": "Harjinder Singh Sandhu",
                        "role": "transporter",
                        "accountStatus": "active",
                        "phoneNumber": "+919855000099",
                        "email": "trans1@example.in",
                        "preferredLanguage": "pa",
                        "stateCode": "PB",
                        "districtName": "Jalandhar",
                        "orgId": None,
                        "verificationStatus": "unverified",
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
                        "districtName": "Mohali" if False else "Ludhiana",
                        "orgId": None,
                        "verificationStatus": "verified",
                    },
                },
                "publicProfiles": {
                    "uid_farmer_1": {"displayName": "Gurpreet Singh G.", "role": "farmer"},
                    "uid_farmer_2": {"displayName": "Balwinder S.", "role": "farmer"},
                    "uid_buyer_1": {"displayName": "Rajeshwar A.", "role": "buyer"},
                    "uid_fpo_1": {"displayName": "Harpreet K.", "role": "fpo_operator"},
                    "uid_transporter_1": {"displayName": "Harjinder Singh S.", "role": "transporter"},
                    "uid_admin_1": {"displayName": "KisanSetu A.", "role": "admin"},
                },
            }
        )
        self.api = APIClient()

    def _patch_rtdb(self):
        return patch.multiple(
            "apps.accounts.services",
            read_node=self.rtdb.read,
            update_paths=self.rtdb.update,
            query_by_child=self.rtdb.query_by_child,
        )

    def _patch_profile_rtdb(self):
        return patch.multiple(
            "apps.profiles.services",
            read_node=self.rtdb.read,
            update_paths=self.rtdb.update,
        )

    def _patch_org_rtdb(self):
        return patch.multiple(
            "apps.organisations.services",
            read_node=self.rtdb.read,
            update_paths=self.rtdb.update,
        )

    def test_api_register_exchanges_custom_token_and_stores_no_password(self):
        with (
            self._patch_rtdb(),
            patch("apps.accounts.services.create_firebase_user", return_value=SimpleNamespace(uid="uid_new_farmer")),
            patch("apps.accounts.services.set_role_claims"),
            patch("apps.accounts.services.mint_custom_token", return_value="custom_tok_abc"),
            patch("apps.accounts.services.exchange_custom_token_for_id_token", return_value={"idToken": "id_tok_xyz_1234567890"}),
            patch("apps.accounts.services.verify_id_token", return_value={"uid": "uid_new_farmer"}),
            patch("apps.accounts.services.create_session_cookie", return_value="sess_cookie_new"),
        ):
            res = self.api.post(
                reverse("accounts_api:register"),
                {
                    "email": "newfarmer@example.in",
                    "password": "MySecretPassword99",
                    "username": "new_farmer_pb",
                    "fullName": "Sukhdev Singh Mann",
                    "role": "farmer",
                    "phoneNumber": "+919876511111",
                    "stateCode": "PB",
                    "districtName": "Sangrur",
                    "preferredLanguage": "pa",
                },
                format="json",
            )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.cookies[SESSION_COOKIE_NAME].value, "sess_cookie_new")
        self.assertTrue(res.cookies[SESSION_COOKIE_NAME]["httponly"])
        stored_user = self.rtdb.read("/users/uid_new_farmer")
        self.assertNotIn("password", stored_user)
        self.assertEqual(stored_user["role"], "farmer")
        self.assertTrue(self.rtdb.read("/auditEvents"))

    def test_api_login_sets_httponly_cookie_and_rejects_bad_password(self):
        with (
            self._patch_rtdb(),
            patch("apps.accounts.services.sign_in_with_password", return_value={"idToken": "id_tok_farmer_1234567890"}),
            patch("apps.accounts.services.verify_id_token", return_value={"uid": "uid_farmer_1"}),
            patch("apps.accounts.services.create_session_cookie", return_value="sess_farmer_1"),
        ):
            ok_res = self.api.post(
                reverse("accounts_api:login"),
                {"email": "farmer1@example.in", "password": "ValidPassword1"},
                format="json",
            )
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.cookies[SESSION_COOKIE_NAME].value, "sess_farmer_1")

        with patch(
            "apps.accounts.services.sign_in_with_password",
            side_effect=FirebaseAuthError("Invalid email or password.", code="INVALID_PASSWORD"),
        ):
            bad_res = self.api.post(
                reverse("accounts_api:login"),
                {"email": "farmer1@example.in", "password": "WrongPassword"},
                format="json",
            )
        self.assertEqual(bad_res.status_code, 401)

    def test_expired_or_invalid_bearer_token_and_stale_cookie_rejected(self):
        # 1. Invalid / expired Bearer token on DRF
        with patch(
            "apps.accounts.authentication.verify_id_token",
            side_effect=FirebaseAuthError("Authentication token has expired.", code="token_expired"),
        ):
            res = self.api.get(
                reverse("accounts_api:me"),
                HTTP_AUTHORIZATION="Bearer expired_fake_token",
            )
        self.assertEqual(res.status_code, 401)

        # 2. Stale / revoked session cookie cleared by middleware and blocked from dashboard
        self.client.cookies[SESSION_COOKIE_NAME] = "revoked_cookie_value"
        with patch(
            "apps.accounts.middleware.verify_session_cookie",
            side_effect=FirebaseAuthError("Session has been revoked.", code="session_revoked"),
        ):
            web_res = self.client.get(reverse("profiles:farmer_dashboard"))
        self.assertEqual(web_res.status_code, 302)
        self.assertIn(reverse("accounts:login"), web_res.url)
        self.assertEqual(web_res.cookies[SESSION_COOKIE_NAME].value, "")

    def test_unauthenticated_requests_denied(self):
        self.assertEqual(self.api.get(reverse("accounts_api:me")).status_code, 401)
        self.assertEqual(
            self.api.get(reverse("profiles_api:farmer_profile", kwargs={"uid": "uid_farmer_1"})).status_code,
            401,
        )
        web_res = self.client.get(reverse("profiles:buyer_dashboard"))
        self.assertEqual(web_res.status_code, 302)
        self.assertIn(reverse("accounts:login"), web_res.url)

    def test_session_exchange_endpoint_and_cookie_csrf_enforcement(self):
        with (
            self._patch_rtdb(),
            patch("apps.accounts.services.verify_id_token", return_value={"uid": "uid_farmer_1"}),
            patch("apps.accounts.services.create_session_cookie", return_value="sess_exchanged_1"),
        ):
            res = self.api.post(
                reverse("accounts_api:session"),
                {"idToken": "valid_client_sdk_id_token_1234567890"},
                format="json",
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.cookies[SESSION_COOKIE_NAME].value, "sess_exchanged_1")

        # Cookie-authenticated unsafe DRF call without CSRF token must be rejected (403)
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.cookies[SESSION_COOKIE_NAME] = "sess_exchanged_1"
        with (
            self._patch_rtdb(),
            patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_farmer_1"}),
        ):
            csrf_res = csrf_client.put(
                reverse("profiles_api:farmer_profile", kwargs={"uid": "uid_farmer_1"}),
                {"fullName": "Test"},
                format="json",
            )
        self.assertEqual(csrf_res.status_code, 403)

    def test_logout_revokes_tokens_and_requires_post(self):
        # GET /auth/logout/ must not be allowed (CSRF-safe POST only)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)

        self.client.cookies[SESSION_COOKIE_NAME] = "valid_farmer_cookie"
        with (
            self._patch_rtdb(),
            patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_farmer_1"}),
            patch("apps.accounts.services.revoke_user_tokens") as mock_revoke,
        ):
            res = self.client.post(reverse("accounts:logout"))
        self.assertEqual(res.status_code, 302)
        mock_revoke.assert_called_once_with("uid_farmer_1")
        self.assertEqual(res.cookies[SESSION_COOKIE_NAME].value, "")

    def test_role_based_access_control_enforced_server_side(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "valid_farmer_cookie"
        with (
            self._patch_rtdb(),
            self._patch_profile_rtdb(),
            patch("apps.accounts.middleware.verify_session_cookie", return_value={"uid": "uid_farmer_1"}),
        ):
            self.assertEqual(self.client.get(reverse("profiles:farmer_dashboard")).status_code, 200)
            self.assertEqual(self.client.get(reverse("profiles:buyer_dashboard")).status_code, 403)
            self.assertEqual(self.client.get(reverse("organisations:fpo_dashboard")).status_code, 403)
            self.assertEqual(self.client.get(reverse("profiles:transporter_dashboard")).status_code, 403)
            self.assertEqual(self.client.get(reverse("accounts:admin_dashboard")).status_code, 403)

    def test_cross_user_profile_access_prevented_and_admin_allowed(self):
        with (
            self._patch_rtdb(),
            self._patch_profile_rtdb(),
            patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}),
        ):
            # Farmer 1 trying to read Farmer 2's private profile via URL manipulation -> 403
            res_get = self.api.get(
                reverse("profiles_api:farmer_profile", kwargs={"uid": "uid_farmer_2"}),
                HTTP_AUTHORIZATION="Bearer token_farmer_1",
            )
            self.assertEqual(res_get.status_code, 403)

            # Farmer 1 trying to overwrite Buyer 1's profile -> 403
            res_put = self.api.put(
                reverse("profiles_api:buyer_profile", kwargs={"uid": "uid_buyer_1"}),
                {"businessName": "Hijack"},
                format="json",
                HTTP_AUTHORIZATION="Bearer token_farmer_1",
            )
            self.assertEqual(res_put.status_code, 403)

        # Admin accessing Farmer 2's profile -> 200
        with (
            self._patch_rtdb(),
            self._patch_profile_rtdb(),
            patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_admin_1"}),
        ):
            res_admin = self.api.get(
                reverse("profiles_api:farmer_profile", kwargs={"uid": "uid_farmer_2"}),
                HTTP_AUTHORIZATION="Bearer token_admin_1",
            )
            self.assertEqual(res_admin.status_code, 200)

    def test_farmer_buyer_fpo_and_transporter_profile_creation_and_editing(self):
        # 1. Farmer profile
        with (
            self._patch_rtdb(),
            self._patch_profile_rtdb(),
            patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_farmer_1"}),
        ):
            res = self.api.put(
                reverse("profiles_api:farmer_profile", kwargs={"uid": "uid_farmer_1"}),
                {
                    "fullName": "Gurpreet Singh Gill",
                    "phoneNumber": "+919876500001",
                    "stateCode": "PB",
                    "districtName": "Ludhiana",
                    "preferredLanguage": "pa",
                    "totalFarmsCount": 2,
                    "totalCultivatedAcres": 14,
                    "payoutAccountMasked": "gurpreet123@oksbi",
                    "primaryCropIds": ["crop_wheat"],
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer token_farmer_1",
            )
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.data["isComplete"])
            self.assertIn("****", res.data["farmerProfile"]["payoutAccountMasked"])

        # 2. Buyer profile
        with (
            self._patch_rtdb(),
            self._patch_profile_rtdb(),
            patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_buyer_1"}),
        ):
            res = self.api.put(
                reverse("profiles_api:buyer_profile", kwargs={"uid": "uid_buyer_1"}),
                {
                    "fullName": "Rajeshwar Aggarwal",
                    "phoneNumber": "+919812000044",
                    "stateCode": "HR",
                    "districtName": "Karnal",
                    "preferredLanguage": "hi",
                    "businessName": "Haryana Agro Grain Mills Pvt Ltd",
                    "buyerType": "miller",
                    "gstinMasked": "06AABCH1234A1Z5",
                    "mandiLicenseNumber": "HR-KNL-2024-8841",
                    "registeredStateCode": "HR",
                    "registeredDistrictName": "Karnal",
                    "operatingStates": ["PB", "HR"],
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer token_buyer_1",
            )
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.data["isComplete"])
            self.assertEqual(res.data["buyerProfile"]["gstinMasked"], "06AABCH****A1Z5")

        # 3. FPO organisation profile
        with (
            self._patch_rtdb(),
            self._patch_org_rtdb(),
            patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_fpo_1"}),
        ):
            res = self.api.put(
                reverse("organisations_api:fpo_profile", kwargs={"uid": "uid_fpo_1"}),
                {
                    "orgName": "Satluj Kisan Producer Organisation",
                    "orgType": "fpo",
                    "registrationNumber": "FPO-PB-LDH-2022-0194",
                    "stateCode": "PB",
                    "districtName": "Ludhiana",
                    "blockName": "Jagraon",
                    "contactPhoneMasked": "+919814000012",
                    "memberCount": 128,
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer token_fpo_1",
            )
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.data["isComplete"])
            org_id = res.data["organisation"]["orgId"]
            self.assertEqual(self.rtdb.read(f"/users/uid_fpo_1/orgId"), org_id)
            self.assertEqual(
                self.rtdb.read(f"/organisationMembers/{org_id}/uid_fpo_1/memberRole"),
                "president",
            )

        # 4. Transporter profile (uses approved /users, /publicProfiles, /verificationRecords)
        with (
            self._patch_rtdb(),
            self._patch_profile_rtdb(),
            patch("apps.accounts.authentication.verify_id_token", return_value={"uid": "uid_transporter_1"}),
        ):
            res = self.api.put(
                reverse("profiles_api:transporter_profile", kwargs={"uid": "uid_transporter_1"}),
                {
                    "fullName": "Harjinder Singh Sandhu",
                    "phoneNumber": "+919855000099",
                    "stateCode": "PB",
                    "districtName": "Jalandhar",
                    "preferredLanguage": "pa",
                    "drivingLicenseMasked": "PB102022004421",
                },
                format="json",
                HTTP_AUTHORIZATION="Bearer token_transporter_1",
            )
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.data["isComplete"])
            self.assertEqual(res.data["licenseVerification"]["documentType"], "driving_license_rc")
            self.assertIn("****", res.data["licenseVerification"]["documentRefMasked"])
