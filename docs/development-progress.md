# Development Progress (`development-progress.md`)

## Milestone Status Summary

| Milestone | Scope | Status |
| :--- | :--- | :--- |
| **Milestone 0** | Complete Firebase RTDB database schema & 8 architecture docs | Completed |
| **Milestone 1** | Project setup, base layout, landing page, navigation & responsive design | Completed |
| **Milestone 2** | Firebase connection, authentication, role permissions & profiles | Completed |
| **Milestone 3** | Crop catalogue and farmer listing management | Completed |
| **Milestone 4** | Buyer discovery and search/filter functionality | Completed |
| **Milestone 5** | Offers, counteroffers and offer comparison | Completed |
| **Milestone 6** | Offer acceptance and order creation | Completed |
| **Milestone 7** | Mandi prices and admin management | Completed |
| **Milestone 8** | Transporter workflow, notifications and audit logs | Completed |
| **Milestone 9** | Testing, security review, responsiveness & final docs | Completed |

---

## Milestone 3 Completion Log

### Schema Updates Approved & Applied Before Implementation
1. Updated `listings.listingStatus` in `docs/database/data-dictionary.md`, `security-rules.md`, and `transaction-strategy.md` to support `draft`, `pending_review`, `active`, `paused`, `reserved`, `partially_sold`, `sold`, `closed`, `expired`, and `rejected`.
2. Made `listings.farmId` optional (`String | Null`) in `docs/database/data-dictionary.md` while supporting `/farms/{farmId}` registration.
3. Added `/indexes/listingsByOrg/{orgId}/{listingId}` to `docs/database/rtdb-schema.md`, `indexing-strategy.md`, and `security-rules.md` for FPO organisation listing queries.

### Completed
- **Crop Catalogue (`apps/crops/`):**
  - RTDB reads/writes for `crops`, `cropVarieties`, `units`, and `qualityGrades`.
  - Public Crop Catalogue (`/crops/`, `/crops/<crop_id>/`) with English, Hindi, and Punjabi search and category filters.
  - Admin Crop Catalogue panel (`/admin-portal/catalogue/`) + idempotent `seed_demo_catalogue` management command & API endpoints (`/api/crops/`, `/api/units/`, `/api/quality-grades/`).
- **Produce Listings & FPO Management (`apps/listings/`):**
  - Farmer listing CRUD (`/farmer/listings/`, `/create/`, `/<id>/`, `/edit/`, `/pause/`, `/activate/`, `/close/`) + optional Farm parcel registration (`/farmer/farms/create/`).
  - FPO member authorization (`/fpo/members/`) and FPO listing management (`/fpo/listings/`, `/create/`, `/<id>/`, `/edit/`, transitions) restricted strictly to active members under `/organisationMembers/{orgId}/{uid}` with audit logging.
  - Explicit state machine preventing arbitrary status changes and protected-field tampering, plus atomic multi-path index maintenance across `listingsByFarmer`, `listingsByCrop`, `listingsByDistrict`, and `listingsByOrg`.
- **Tests & Docs:** Added `tests/test_milestone3_crops_and_listings.py`, `docs/api/milestone3-crops-and-listings-api.md`, and `docs/testing/milestone3-test-report.md`.

---

## Milestone 4 Completion Log

### Completed
- **Buyer Discovery Services (`apps/listings/discovery_services.py`, `discovery_serializers.py`):**
  - Index-aware discovery using `/indexes/listingsByCrop/{cropId}`, `/indexes/listingsByDistrict/{stateCode}_{districtSlug}`, and `orderByChild("listingStatus")` (`active`, `partially_sold`) with expiry and positive-stock checks.
  - Multi-filter support: keyword search, crop, variety, quality grade, state, district, min/max quantity, min/max price (INR converted to integer paise), and sorting (`newest`, `price_asc`, `price_desc`, `quantity_desc`).
  - Strict privacy sanitization (`sanitize_listing_for_buyer`) removing `minAcceptablePricePerUnitPaise`, `farmId`, and private farmer contact/payout details while attaching `/publicProfiles/{farmerUid}`.
- **Buyer Discovery UI & APIs:**
  - Buyer web routes `/buyer/browse/` & `/buyer/listings/<listing_id>/` (`@role_required("buyer")`), updated `/browse/` public route to use live RTDB when configured (with demo fallback when unconfigured), and DRF endpoints `GET /api/marketplace/listings/` & `GET /api/marketplace/listings/<listing_id>/`.
- **Tests & Docs:** Added `tests/test_milestone4_buyer_discovery.py`, `docs/api/milestone4-buyer-discovery-api.md`, and `docs/testing/milestone4-test-report.md`.

---

## Milestone 5 Completion Log

### Completed
- **Offers & Negotiations (`apps/offers/`):**
  - Structured offer submission (`/buyer/listings/<id>/offer/`, `POST /api/offers/`) with RTDB transaction-backed `/idempotencyKeys/offer_create/{key}` duplicate protection and server-computed `totalOfferAmountPaise`.
  - Immutable negotiation history under `/offerVersions/{offerId}/v1, v2...` for `created`, `countered`, `rejected`, and `withdrawn`.
  - Atomic multi-path updates across `offersByListing`, `offersByBuyer`, `offersByFarmer`, `listings.activeOfferCount`, per-user `notifications`, and `auditEvents`.
  - Side-by-side Offer Comparison UI (`/farmer/listings/<id>/compare/`, `/fpo/listings/<id>/compare/`, `GET /api/offers/compare/<id>/`) highlighting highest open bid and delta against asking price.
- **Tests & Docs:** Added `tests/test_milestone5_offers_and_negotiations.py`, `docs/api/milestone5-offers-api.md`, and `docs/testing/milestone5-test-report.md`.

---

## Milestone 6 Completion Log

### Completed
- **Offer Acceptance & Order Management (`apps/orders/`):**
  - 4-step atomic acceptance flow (`accept_offer_and_create_order`): `/idempotencyKeys/offer_accept` transaction lock, `/offers/{id}` status lock, `/listings/{id}` optimistic Compare-And-Swap quantity reservation (preventing overselling), and multi-path `update_paths` creating `/orders/{orderId}` with immutable `acceptedOfferSnapshot`, `orderEvents`, notifications, and audit logs.
  - Pre-dispatch cancellation restoring `availableQuantity` atomically via transaction, plus order completion flow.
  - Off-platform MVP payment declarations (`paymentRecords`, `paymentsByOrder`) and seller settlement verification (`partially_paid` / `paid`).
  - Integrated "Accept Offer & Create Order" buttons in offer pages and live Orders dashboards across Farmer, Buyer, and FPO workspaces.
- **Tests & Docs:** Added `tests/test_milestone6_orders_and_payments.py`, `docs/api/milestone6-orders-api.md`, and `docs/testing/milestone6-test-report.md`.

---

## Milestone 7 Completion Log

### Completed
- **Mandi Prices & Sources (`apps/market_prices/`, `services/market_data/agmarknet.py`):**
  - Partitioned storage (`/marketPrices/{stateCode}/{yearMonth}/{priceId}`) + `/indexes/marketPricesByCropMarketDate/{cropId}/{mandiId}/{observedDate}/{priceId}` updates.
  - Honest freshness indicators (`Recent`, `Outdated`, `Stale`) and authorised AGMARKNET adapter (`MarketDataUnavailableError` fallback to verified `ADMIN_MANUAL` entry without ever fabricating prices).
  - Idempotent `manage.py seed_demo_mandis` command for Punjab & Haryana mandis and official price sources.
- **Admin Management Portal (`apps/accounts/admin_*`, `templates/dashboards/admin_*.html`):**
  - Overview stats, User management (activate/suspend + token revocation), KYC/FPO/Farm/Transporter verification approvals, Listing moderation, Mandi price entry/verification, and Order dispute management.
- **Tests & Docs:** Added `tests/test_milestone7_mandi_and_admin.py`, `docs/api/milestone7-mandi-and-admin-api.md`, and `docs/testing/milestone7-test-report.md`.

---

## Milestone 8 Completion Log

### Completed
- **Transporter Workflow & Delivery Tracking (`apps/logistics/`):**
  - Explicit transport state machine (`assigned` → `en_route_pickup` → `picked_up` → `in_transit` → `delivered`, requiring `proofOfDeliveryRef` on delivery).
  - Order-integrated transporter assignment (`POST /orders/<id>/assign-transport/`, `POST /api/logistics/orders/<id>/assign/`) updating `transportJobs`, `/indexes/transportJobsByTransporter`, `/indexes/transportJobsByOrder`, order status (`transport_assigned` → `in_transit` → `delivered`), `orderEvents`, notifications, and audit events atomically.
  - Strict cross-transporter isolation across `/transporter/jobs/`, `/transporter/jobs/<job_id>/`, and `/api/logistics/jobs/*`.
- **In-App Notifications (`apps/notifications/`):**
  - Owner-isolated inbox (`/notifications/`, `/api/notifications/`) reading `/notifications/{uid}` with contextual navigation links, single mark-read, and atomic `read-all`.
- **Admin-Only Audit Logs (`apps/audit/`):**
  - Monthly partitioned audit log explorer (`/admin-panel/audit-logs/`, `GET /api/audit/events/`) guarded by `@role_required("admin")` and `IsPlatformAdmin`, supporting month partition, actor role, outcome, action prefix, and full-text filters.
- **Tests & Docs:** Added `tests/test_milestone8_logistics_notifications_audit.py`, `docs/api/milestone8-logistics-notifications-audit-api.md`, and `docs/testing/milestone8-test-report.md`.

---

## Milestone 9 Completion Log

### Completed
- **Security, Zero-ORM & Runtime Health Audit:**
  - Verified `DATABASES = {}` (`django.db.backends.dummy`) and zero Django ORM models across the repository (`django.apps.apps.get_models() == []`).
  - Added `GET /health/` (`apps/core/views.py`) exposing non-secret Firebase-only runtime readiness.
  - Resolved stale `M5` sidebar placeholder badge in `templates/listings/buyer_browse.html` to link directly to `offers:buyer_offers` and `orders:buyer_orders`.
- **End-to-End Integration, RBAC & Responsiveness Suite:**
  - Added `tests/test_milestone9_e2e_and_security.py` verifying seed-to-delivery end-to-end trade lifecycle, unauthenticated denials, CSRF enforcement, horizontal/vertical RBAC isolation, and responsive Bootstrap 5 layout integrity.
- **Final Docs:** Added `docs/security/milestone9-security-and-architecture-review.md` and `docs/testing/milestone9-final-test-report.md`, and updated `README.md`.
