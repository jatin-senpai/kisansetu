# Milestone 3 API Reference: Crop Catalogue & Listings (`milestone3-crops-and-listings-api.md`)

## 1. Crop Catalogue Endpoints

| Method & Path | Permission | Purpose |
| :--- | :--- | :--- |
| `GET /api/crops/?search=&category=` | Public (`AllowAny`) | List active crops; searches English, Hindi, and Punjabi names (`cropName`, `localNameHi`, `localNamePa`, `cropCode`). |
| `POST /api/crops/` | `admin` only | Create or update a crop record in `/crops/{cropId}`. |
| `GET /api/crops/<crop_id>/` | Public (`AllowAny`) | Retrieve a single crop and its varieties. |
| `PUT/PATCH /api/crops/<crop_id>/` | `admin` only | Update a crop record. |
| `GET /api/crops/<crop_id>/varieties/` | Public (`AllowAny`) | List varieties belonging to `<crop_id>`. |
| `POST /api/crops/<crop_id>/varieties/` | `admin` only | Add a variety under `<crop_id>`. |
| `GET /api/units/` | Public (`AllowAny`) | List measurement units (`KG`, `QTL`, `MT`, `BAG_50KG`). |
| `POST /api/units/` | `admin` only | Add or update a measurement unit. |
| `GET /api/quality-grades/` | Public (`AllowAny`) | List quality grades (`FAQ`, `GRADE_A`, `GRADE_B`, `ORGANIC`). |
| `POST /api/quality-grades/` | `admin` only | Add or update a quality grade. |

---

## 2. Produce Listing Endpoints

| Method & Path | Permission | Purpose |
| :--- | :--- | :--- |
| `GET /api/listings/` | `farmer`, `fpo_operator`, `admin` | Farmer receives own listings (`/indexes/listingsByFarmer/{uid}`); FPO Operator receives active-member org listings (`/indexes/listingsByOrg/{orgId}`). |
| `POST /api/listings/` | `farmer` or authorised `fpo_operator` | Validate crop/variety/unit/grade, integer `paise`, Punjab/Haryana district, and create listing + all indexes atomically. |
| `GET /api/listings/<listing_id>/` | Owner Farmer, Authorised FPO, or `admin` | Fetch listing detail (`403` for unauthorised users). |
| `PUT/PATCH /api/listings/<listing_id>/` | Owner Farmer, Authorised FPO, or `admin` | Edit permitted fields; rejects protected fields (`farmerUid`, `orgId`, `reservedQuantity`, `listingStatus`, etc.) and cleans stale crop/district indexes. |
| `POST /api/listings/<listing_id>/pause/` | Owner Farmer, Authorised FPO, or `admin` | State transition: `active` / `partially_sold` → `paused`. |
| `POST /api/listings/<listing_id>/activate/` | Owner Farmer, Authorised FPO, or `admin` | State transition: `draft` / `paused` → `active` (or `partially_sold` if `reservedQuantity > 0`). |
| `POST /api/listings/<listing_id>/close/` | Owner Farmer, Authorised FPO, or `admin` | State transition: open/draft/paused/reserved → `closed`. |

---

## 3. Listing Lifecycle & Entity Relationships

- **Crops → Varieties → Listings:** Every listing references `cropId` (`/crops`), `varietyId` (`/cropVarieties`, verified to belong to `cropId`), `unitId` (`/units`), and `gradeId` (`/qualityGrades`).
- **Farmers & Farms → Listings:** Every listing is anchored to `farmerUid` (`/users/{farmerUid}`) and optionally `farmId` (`/farms/{farmId}` owned by that farmer).
- **FPO Authorisation:** An `fpo_operator` can create/manage a listing for `farmerUid` **only if** both the operator and the target farmer hold active records under `/organisationMembers/{orgId}/{uid}`, and the operator has lead/manager authority. Every FPO action writes an audit event under `/auditEvents/{yearMonth}/{eventId}`.
- **Index Consistency:** Every listing write atomically updates `/listings/{listingId}` alongside `/indexes/listingsByFarmer`, `/indexes/listingsByCrop`, `/indexes/listingsByDistrict`, and `/indexes/listingsByOrg`.
