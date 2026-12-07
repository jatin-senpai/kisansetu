# Milestone 4 API Reference: Buyer Discovery (`milestone4-buyer-discovery-api.md`)

## 1. Marketplace Discovery Endpoints

| Method & Path | Permission | Purpose |
| :--- | :--- | :--- |
| `GET /api/marketplace/listings/` | Authenticated (`IsFirebaseAuthenticated`) | Search and filter discoverable (`active`, `partially_sold`, `availableQuantity > 0`) listings using RTDB secondary indexes. |
| `GET /api/marketplace/listings/<listing_id>/` | Authenticated (`IsFirebaseAuthenticated`) | Retrieve buyer-safe details and seller `/publicProfiles/{farmerUid}` summary (`404` if hidden/paused/draft/closed). |

### Supported Query Parameters (`GET /api/marketplace/listings/`)
- `q` — Keyword search across title, crop name, variety name, district, and pickup summary.
- `cropId` — Queries `/indexes/listingsByCrop/{cropId}` first.
- `varietyId`, `gradeId` — Filter by crop variety and quality grade.
- `stateCode` (`PB` | `HR`), `districtName` — Queries `/indexes/listingsByDistrict/{stateCode}_{districtSlug}` when district + state are supplied without `cropId`.
- `minQuantity`, `maxQuantity` — Filter by `availableQuantity`.
- `minPriceInr`, `maxPriceInr` (or `minPricePaise`, `maxPricePaise`) — Exact integer `paise` price range filtering.
- `sort` — `newest` (default), `price_asc`, `price_desc`, `quantity_desc`.

## 2. Privacy Protection

All discovery endpoints pass records through `sanitize_listing_for_buyer()` (`apps/listings/discovery_services.py`), which:
- Strips `minAcceptablePricePerUnitPaise` (private farmer floor price) and `farmId`.
- Never reads or returns `/users/{farmerUid}` (`phoneNumber`, `email`) or `/farmerProfiles/{farmerUid}` (`payoutAccountMasked`).
- Exposes only `/publicProfiles/{farmerUid}` (`displayName`, `districtName`, `stateName`, `orgName`, `verificationBadge`, `completedOrdersCount`).
