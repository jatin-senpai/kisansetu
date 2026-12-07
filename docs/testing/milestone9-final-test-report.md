# Milestone 9 Final End-to-End & Regression Test Report

**Test Module Added:** `tests/test_milestone9_e2e_and_security.py`  
**Scope:** Milestones 1–9 full test suite (`tests/`), Django system checks, security/RBAC regression matrix, and live HTTP server probe.

> **Important Note on Test Isolation:** All 51 automated tests execute offline against `InMemoryRTDB` and mocked Firebase Auth (`verify_id_token` / `verify_session_cookie`). Live end-to-end persistence against Firebase RTDB requires configuring real `.env` credentials (`FIREBASE_DATABASE_URL`, `FIREBASE_CREDENTIALS_PATH` or `FIREBASE_CREDENTIALS_JSON`, `FIREBASE_WEB_API_KEY`).

## Milestone 1–9 Test Suite Summary

| Suite File | Scope Covered |
|---|---|
| `tests/test_milestone1_pages.py` | Public pages, hero copy, zero-SQL dummy engine check |
| `tests/test_milestone2_auth_rbac_profiles.py` | Firebase config errors, registration/login, cookies, Bearer tokens, RBAC, profiles |
| `tests/test_milestone3_crops_and_listings.py` | Bilingual crop catalogue seed, listing CRUD, state machine, FPO member isolation, indexes |
| `tests/test_milestone4_buyer_discovery.py` | Buyer marketplace filters, index-scoped search, hidden paused/draft lots, privacy sanitization |
| `tests/test_milestone5_offers_and_negotiations.py` | Offers, idempotency, immutable `offerVersions`, counteroffers, offer comparison |
| `tests/test_milestone6_orders_and_payments.py` | Atomic offer acceptance, overselling CAS guard, cancellation restoration, off-platform payments |
| `tests/test_milestone7_mandi_and_admin.py` | Mandi prices, freshness badges, AGMARKNET availability honesty, admin portal RBAC |
| `tests/test_milestone8_logistics_notifications_audit.py` | Transport assignment, cross-transporter isolation, POD validation, notifications, audit logs |
| `tests/test_milestone9_e2e_and_security.py` | Zero-ORM & `/health/` check, full seed-to-delivery E2E lifecycle, unauth/CSRF/RBAC matrix, responsive UI checks |
