# Milestone 7 API Reference: Mandi Prices & Admin Portal (`milestone7-mandi-and-admin-api.md`)

## 1. Mandi & Price Endpoints

| Method & Path | Permission | Purpose |
| :--- | :--- | :--- |
| `GET /api/mandis/?stateCode=` | Public (`AllowAny`) | List active Punjab & Haryana mandis. |
| `POST /api/mandis/` | `admin` only | Add or update a regulated mandi. |
| `GET /api/price-sources/` | Public (`AllowAny`) | List configured price sources (`AGMARKNET_API`, `ADMIN_MANUAL`, `STATE_MANDI_BOARD`). |
| `POST /api/price-sources/` | `admin` only | Add or update a price source. |
| `GET /api/mandi-prices/?stateCode=&cropId=&mandiId=&fromDate=&toDate=` | Public (`AllowAny`) | Query verified mandi prices using `/indexes/marketPricesByCropMarketDate` or state/month partitions, returning freshness indicators (`fresh`, `outdated`, `stale`). |
| `POST /api/mandi-prices/` | `admin` only | Record a verified mandi price in integer `paise` with observation date and source attribution. |

## 2. Admin Management Endpoints (All `IsPlatformAdmin`)

| Method & Path | Purpose |
| :--- | :--- |
| `GET /api/auth/admin/users/?role=&status=` | List user accounts by role or status. |
| `POST /api/auth/admin/users/<uid>/status/` | Activate or suspend an account (revokes Firebase refresh tokens on suspension). |
| `GET /api/auth/admin/verifications/?status=` | List KYC / FPO / Farm / Transporter verification requests. |
| `POST /api/auth/admin/verifications/<id>/review/` | Approve or reject verification and sync `/users`, `/publicProfiles`, and role profile/org status. |
| `POST /api/auth/admin/listings/<listing_id>/moderate/` | Approve, pause, reject, or close a listing and update all indexes. |
| `POST /api/auth/admin/orders/<order_id>/dispute/` | Flag an order `disputed` or resolve (`confirmed`, `completed`, `cancelled`). |
