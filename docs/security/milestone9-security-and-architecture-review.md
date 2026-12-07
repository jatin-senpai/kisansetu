# Milestone 9 Security & Architecture Review

## 1. Firebase-Only Database Architecture Compliance
- **`DATABASES = {}`** in `config/settings.py` resolves to `django.db.backends.dummy`.
- **Zero Django ORM models:** `django.apps.apps.get_models()` returns `[]`. `django.contrib.auth`, `django.contrib.admin`, `django.contrib.contenttypes`, and `django.contrib.sessions` are omitted from `INSTALLED_APPS`.
- **Stateless session/CSRF:** Messages use `CookieStorage`, CSRF uses double-submit cookies (`CsrfViewMiddleware`), and authenticated web/API sessions verify Firebase Session Cookies (`ks_session`, `HttpOnly`) or Firebase ID tokens (`Bearer <idToken>`).
- **Runtime verification:** `GET /health/` reports `databaseBackend: "firebase_rtdb"` and `ormDatabasesConfigured: false` without exposing secrets.

## 2. Role-Based Access Control (RBAC) & Tenant Isolation
| Capability | `farmer` | `buyer` | `fpo_operator` | `transporter` | `admin` |
|---|:---:|:---:|:---:|:---:|:---:|
| Public Catalogue & Mandi Prices | Read | Read | Read | Read | Read/Write |
| Own Profile (`/api/profiles/<uid>/`) | Read/Write | Read/Write | Read/Write | Read/Write | Read any |
| Produce Listings (`/api/listings/`) | Own CRUD | Denied (use `/api/marketplace/`) | Authorised FPO members only (`active` check) | Denied | Moderate / Read all |
| Buyer Discovery (`/api/marketplace/`) | Denied | Read active sanitized lots | Denied | Denied | Read |
| Offers & Counteroffers (`/api/offers/`) | Respond/Counter/Compare own | Create/Withdraw/Counter own | Authorised FPO lots only | Denied | Read |
| Orders & Payments (`/api/orders/`) | Settle payment, Complete/Cancel own | Declare payment, Cancel own | Authorised FPO orders | Denied (use `/api/logistics/`) | Dispute / Cancel / Read |
| Transport Jobs (`/api/logistics/`) | Assign & view own order jobs | Assign & view own order jobs | Assign & view org order jobs | **Assigned jobs only** | All jobs |
| Notifications (`/api/notifications/`) | Own `/notifications/{uid}` | Own `/notifications/{uid}` | Own `/notifications/{uid}` | Own `/notifications/{uid}` | Own `/notifications/{uid}` |
| Audit Logs (`/api/audit/events/`) | `403` | `403` | `403` | `403` | Read all partitions |

## 3. Data Integrity & Concurrency Controls
- **Monetary Precision:** All amounts use integer `paise` (never floating point in RTDB persistence).
- **Transactional Overselling Guard:** `accept_offer_and_create_order` executes RTDB Compare-And-Swap transactions on `/idempotencyKeys`, `/offers/{offerId}`, and `/listings/{listingId}` (`availableQuantity`), reverting lock flags automatically on contention or insufficient quantity.
- **No Fabricated Live Data:** When `FIREBASE_*` or `AGMARKNET_API_KEY` env vars are absent, Django surfaces honest configuration notices or `MarketDataUnavailableError` and falls back only to admin-entered RTDB prices (`ADMIN_MANUAL`).
- **Privacy Stripping:** `sanitize_listing_for_buyer` removes `minAcceptablePricePerUnitPaise`, `farmId`, and private user/payout metadata before returning marketplace responses.
