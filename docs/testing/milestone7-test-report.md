# Milestone 7 Test Report (`milestone7-test-report.md`)

## 1. Automated Tests (`tests/test_milestone7_mandi_and_admin.py`)

Uses `InMemoryRTDB` + `unittest.mock.patch` to verify offline:
- Price freshness classification (`fresh` <= 2d, `outdated` 3–7d, `stale` > 7d).
- AGMARKNET adapter honesty (`MarketDataUnavailableError` when `AGMARKNET_API_KEY` is absent; zero fabricated prices from starter seed).
- Mandi price validation (`modal` within `[min, max]`, integer `paise`, non-future date) and atomic updates to `/marketPrices` + `/indexes/marketPricesByCropMarketDate`.
- Admin RBAC enforcement (`403` for non-admins on all admin endpoints), verification approval syncing `/users`, `/publicProfiles`, and `/farmerProfiles`, user suspension revoking Firebase tokens, listing moderation updating indexes, and order dispute tracking.
- Rendering of all 6 admin web pages (`/admin-portal/dashboard/`, `users/`, `verifications/`, `listings/`, `orders/`, `mandi-prices/`).
