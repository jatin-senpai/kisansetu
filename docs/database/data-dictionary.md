# Data Dictionary (`data-dictionary.md`)

This document defines every field across all **24 application entities** (plus `/idempotencyKeys`) in Firebase Realtime Database.

## Global Field Conventions

| Convention | Rule | Example |
| :--- | :--- | :--- |
| **Schema Version** | Every record includes `schemaVersion` (`integer`, required, currently `1`). | `1` |
| **Money** | Stored strictly as **64-bit integer paise** (`1 INR = 100 paise`). Never use floats. | `245000` (₹2,450.00) |
| **Currency** | 3-letter ISO-4217 code (`"INR"`). | `"INR"` |
| **Quantity** | Non-negative integer paired with explicit `unitId` and `unitCode`. | `50` + `"QTL"` |
| **Timestamps** | ISO-8601 UTC string (`YYYY-MM-DDTHH:MM:SSZ`). | `"2026-12-03T05:10:00Z"` |
| **Dates** | ISO-8601 calendar date (`YYYY-MM-DD`). | `"2026-12-02"` |
| **Geography Scope** | Restricted to Punjab (`"PB"`) and Haryana (`"HR"`). | `"PB"` / `"Punjab"` |

---

## 1. Users (`/users/{uid}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `uid` | String | Required | Stable Firebase Auth UID. | `"uid_farmer_001"` | Non-empty, matches parent key `{uid}`. |
| `username` | String | Required | Unique platform handle. | `"gurpreet_singh_ldh"` | `^[a-z0-9_]{4,32}$`. |
| `fullName` | String | Required | Legal/full name of user or representative. | `"Gurpreet Singh Gill"` | 2–100 characters. |
| `role` | String (Enum) | Required | Primary user role. | `"farmer"` | One of: `farmer`, `buyer`, `fpo_operator`, `transporter`, `admin`. |
| `accountStatus` | String (Enum) | Required | Current account state. | `"active"` | One of: `pending_activation`, `active`, `suspended`, `deactivated`. |
| `phoneNumber` | String | Required | Private contact phone in E.164 format. | `"+919876500001"` | Matches `^\+91[6-9]\d{9}$`. |
| `email` | String \| Null | Optional | Private contact email address. | `"gurpreet.gill@example.in"` | Valid RFC-5322 email or `null`. |
| `preferredLanguage` | String (Enum) | Required | Preferred UI language code. | `"pa"` | One of: `en`, `hi`, `pa`. |
| `stateCode` | String (Enum) | Required | Primary state code. | `"PB"` | One of: `PB`, `HR`. |
| `districtName` | String | Required | Primary district name. | `"Ludhiana"` | Valid district in Punjab or Haryana. |
| `orgId` | String \| Null | Optional | Linked FPO ID if affiliated. | `"org_fpo_001"` | Existing `organisations` key or `null`. |
| `verificationStatus` | String (Enum) | Required | Account KYC verification state. | `"verified"` | One of: `unverified`, `pending`, `verified`, `rejected`. |
| `lastLoginAt` | String (UTC) \| Null | Optional | Timestamp of last verified login. | `"2026-12-03T05:10:00Z"` | Valid ISO-8601 UTC string or `null`. |
| `createdAt` | String (UTC) | Required | Account creation timestamp. | `"2026-10-01T08:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last profile/account update timestamp. | `"2026-12-03T05:10:00Z"` | Valid ISO-8601 UTC string, `>= createdAt`. |

---

## 2. Public Profiles (`/publicProfiles/{uid}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `uid` | String | Required | Firebase Auth UID matching `/users/{uid}`. | `"uid_farmer_001"` | Non-empty, matches parent key `{uid}`. |
| `displayName` | String | Required | Privacy-safe display name shown to counterparties. | `"Gurpreet Singh G."` | 2–80 characters; no phone/email allowed. |
| `role` | String (Enum) | Required | Public role label. | `"farmer"` | One of: `farmer`, `buyer`, `fpo_operator`, `transporter`, `admin`. |
| `stateCode` | String (Enum) | Required | State code. | `"PB"` | One of: `PB`, `HR`. |
| `stateName` | String (Enum) | Required | Full state name. | `"Punjab"` | One of: `Punjab`, `Haryana`. |
| `districtName` | String | Required | District name. | `"Ludhiana"` | Non-empty valid district. |
| `orgId` | String \| Null | Optional | Affiliated FPO ID. | `"org_fpo_001"` | Valid `orgId` or `null`. |
| `orgName` | String \| Null | Optional | Denormalised FPO name. | `"Satluj Kisan Producer Organisation"` | Max 120 chars or `null`. |
| `verificationBadge` | String (Enum) | Required | Public trust badge status. | `"verified"` | One of: `unverified`, `pending`, `verified`. |
| `avatarUrl` | String \| Null | Optional | Public profile image URL. | `"https://cdn.example.in/avatars/default-farmer.png"` | Valid HTTPS URL or `null`. |
| `completedOrdersCount` | Integer | Required | Count of completed orders. | `14` | Integer `>= 0`. |
| `updatedAt` | String (UTC) | Required | Last sync timestamp. | `"2026-12-03T05:10:00Z"` | Valid ISO-8601 UTC string. |

---

## 3. Farmer Profiles (`/farmerProfiles/{uid}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `uid` | String | Required | Farmer's Firebase UID. | `"uid_farmer_001"` | Must reference a `users` record with `role == "farmer"`. |
| `orgId` | String \| Null | Optional | Affiliated FPO ID. | `"org_fpo_001"` | Existing `organisations` ID or `null`. |
| `primaryCropIds` | Object (Map) | Optional | Map of `{cropId: true}` grown by farmer. | `{"crop_wheat": true}` | Keys must exist in `/crops`; values `true`. |
| `preferredMandiIds` | Object (Map) | Optional | Map of `{mandiId: true}` watched by farmer. | `{"mnd_pb_khanna": true}` | Keys must exist in `/mandis`; values `true`. |
| `totalFarmsCount` | Integer | Required | Number of registered farms. | `2` | Integer `>= 0`. |
| `totalCultivatedAcres` | Integer | Required | Total cultivated area in acres (rounded integer). | `14` | Integer `>= 0`. |
| `payoutMethodStatus` | String (Enum) | Required | Payout account readiness. | `"verified"` | One of: `not_configured`, `pending`, `verified`, `rejected`. |
| `payoutAccountMasked` | String \| Null | Optional | Masked UPI/bank reference for display only. | `"UPI: gurpreet****@oksbi"` | Must be masked; never store raw bank/PIN data. |
| `kycVerificationId` | String \| Null | Optional | Reference to latest KYC verification record. | `"ver_001"` | Existing `verificationRecords` key or `null`. |
| `verificationStatus` | String (Enum) | Required | Farmer verification state. | `"verified"` | One of: `unverified`, `pending`, `verified`, `rejected`. |
| `createdAt` | String (UTC) | Required | Profile creation time. | `"2026-10-01T08:05:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update time. | `"2026-11-15T10:20:00Z"` | Valid ISO-8601 UTC string. |

---

## 4. Buyer Profiles (`/buyerProfiles/{uid}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `uid` | String | Required | Buyer's Firebase UID. | `"uid_buyer_001"` | Must reference a `users` record with `role == "buyer"`. |
| `businessName` | String | Required | Registered trading/milling company name. | `"Haryana Agro Grain Mills Pvt Ltd"` | 2–150 characters. |
| `buyerType` | String (Enum) | Required | Category of agricultural buyer. | `"miller"` | One of: `wholesaler`, `miller`, `retailer`, `exporter`, `processor`, `fpo_buyer`. |
| `gstinMasked` | String \| Null | Optional | Masked GST identification number. | `"06AABCH****1Z5"` | Masked format or `null`. |
| `mandiLicenseNumber` | String \| Null | Optional | APMC/State mandi trading license number. | `"HR-KNL-2024-8841"` | 4–40 alphanumeric/hyphen chars or `null`. |
| `registeredStateCode` | String (Enum) | Required | Business registration state. | `"HR"` | One of: `PB`, `HR`, or valid Indian state code. |
| `registeredDistrictName` | String | Required | Business registration district. | `"Karnal"` | 2–60 characters. |
| `operatingStates` | Object (Map) | Required | States where buyer procures produce. | `{"PB": true, "HR": true}` | Keys subset of `PB`, `HR`; values `true`. |
| `preferredCropIds` | Object (Map) | Optional | Map of `{cropId: true}` bought regularly. | `{"crop_wheat": true}` | Keys must exist in `/crops`; values `true`. |
| `kycVerificationId` | String \| Null | Optional | Reference to latest business verification record. | `"ver_002"` | Existing `verificationRecords` key or `null`. |
| `verificationStatus` | String (Enum) | Required | Buyer verification state. | `"verified"` | One of: `unverified`, `pending`, `verified`, `rejected`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-10-05T09:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-11-20T12:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 5. Organisations / FPOs (`/organisations/{orgId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `orgId` | String | Required | Unique FPO identifier. | `"org_fpo_001"` | Non-empty, matches parent key `{orgId}`. |
| `orgName` | String | Required | Registered FPO name. | `"Satluj Kisan Producer Organisation"` | 3–150 characters. |
| `orgType` | String (Enum) | Required | Organisation classification. | `"fpo"` | One of: `fpo`, `cooperative`, `mandi_committee`. |
| `registrationNumber` | String | Required | Official FPO / Society registration ID. | `"FPO-PB-LDH-2022-0194"` | 5–60 characters. |
| `stateCode` | String (Enum) | Required | State code. | `"PB"` | One of: `PB`, `HR`. |
| `stateName` | String (Enum) | Required | State name. | `"Punjab"` | One of: `Punjab`, `Haryana`. |
| `districtName` | String | Required | District name. | `"Ludhiana"` | Valid district in Punjab or Haryana. |
| `blockName` | String | Optional | Tehsil or development block. | `"Jagraon"` | 2–60 characters. |
| `leadAdminUid` | String | Required | UID of primary FPO manager/president. | `"uid_fpo_001"` | Existing `users` UID with `role == "fpo_operator"`. |
| `contactPhoneMasked` | String | Required | Masked office contact phone. | `"+9198140****2"` | Masked E.164 pattern. |
| `memberCount` | Integer | Required | Count of active farmer members. | `128` | Integer `>= 0`. |
| `verificationId` | String \| Null | Optional | Link to FPO verification record. | `"ver_003"` | Existing `verificationRecords` key or `null`. |
| `verificationStatus` | String (Enum) | Required | FPO verification state. | `"verified"` | One of: `unverified`, `pending`, `verified`, `rejected`. |
| `accountStatus` | String (Enum) | Required | Operational status. | `"active"` | One of: `active`, `suspended`, `deactivated`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-09-15T06:30:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-12-01T09:15:00Z"` | Valid ISO-8601 UTC string. |

---

## 6. Organisation Members (`/organisationMembers/{orgId}/{uid}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `orgId` | String | Required | Parent FPO ID. | `"org_fpo_001"` | Must match parent key `{orgId}`. |
| `uid` | String | Required | Member's Firebase UID. | `"uid_farmer_001"` | Must match key `{uid}` and exist in `/users`. |
| `memberRole` | String (Enum) | Required | Role within the FPO. | `"member"` | One of: `president`, `secretary`, `aggregator`, `member`. |
| `membershipStatus` | String (Enum) | Required | Current membership status. | `"active"` | One of: `pending`, `active`, `suspended`, `removed`. |
| `joinedAt` | String (UTC) | Required | Date/time member joined. | `"2026-10-01T08:15:00Z"` | Valid ISO-8601 UTC string. |
| `approvedByUid` | String \| Null | Optional | UID of FPO admin who approved membership. | `"uid_fpo_001"` | Valid `users` UID or `null`. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-10-01T08:15:00Z"` | Valid ISO-8601 UTC string. |

---

## 7. Farms (`/farms/{farmId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `farmId` | String | Required | Unique farm identifier. | `"frm_001"` | Non-empty, matches parent key `{farmId}`. |
| `farmerUid` | String | Required | Owner farmer's UID. | `"uid_farmer_001"` | Existing `users` UID (`role == "farmer"`). |
| `orgId` | String \| Null | Optional | Associated FPO ID if aggregated. | `"org_fpo_001"` | Existing `organisations` key or `null`. |
| `farmName` | String | Required | Farmer's label for this land parcel. | `"Gill Chak North Plot"` | 2–100 characters. |
| `stateCode` | String (Enum) | Required | State code. | `"PB"` | One of: `PB`, `HR`. |
| `stateName` | String (Enum) | Required | State name. | `"Punjab"` | One of: `Punjab`, `Haryana`. |
| `districtName` | String | Required | District name. | `"Ludhiana"` | Valid district in Punjab or Haryana. |
| `tehsilOrBlock` | String | Required | Tehsil or block name. | `"Jagraon"` | 2–60 characters. |
| `villageName` | String | Required | Village name. | `"Sidhwan Bet"` | 2–80 characters. |
| `areaInAcres` | Integer | Required | Farm size in acres (integer). | `8` | Integer `>= 1`. |
| `irrigationType` | String (Enum) | Optional | Primary water source. | `"canal_and_tubewell"` | One of: `canal`, `tubewell`, `canal_and_tubewell`, `rainfed`, `drip`. |
| `soilType` | String (Enum) | Optional | Predominant soil category. | `"alluvial"` | One of: `alluvial`, `loamy`, `sandy_loam`, `clay_loam`, `other`. |
| `approxLatitude` | Number \| Null | Optional | Coarse village/block centroid latitude (not exact gate). | `30.9461` | Between `27.5` and `32.6` (Punjab/Haryana bounds) or `null`. |
| `approxLongitude` | Number \| Null | Optional | Coarse village/block centroid longitude. | `75.4758` | Between `73.8` and `77.7` (Punjab/Haryana bounds) or `null`. |
| `verificationId` | String \| Null | Optional | Land record verification ID. | `"ver_004"` | Existing `verificationRecords` key or `null`. |
| `verificationStatus` | String (Enum) | Required | Farm verification status. | `"verified"` | One of: `unverified`, `pending`, `verified`, `rejected`. |
| `isActive` | Boolean | Required | Whether farm is active for listings. | `true` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-10-01T08:30:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-10-12T11:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 8. Crops (`/crops/{cropId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `cropId` | String | Required | Unique crop catalogue ID. | `"crop_wheat"` | Non-empty, matches parent key `{cropId}`. |
| `cropCode` | String | Required | Short uppercase code. | `"WHEAT"` | `^[A-Z0-9_]{2,20}$`. |
| `cropName` | String | Required | Standard English crop name. | `"Wheat"` | 2–80 characters. |
| `localNameHi` | String | Optional | Hindi crop name. | `"गेहूँ (Gehun)"` | Max 80 characters. |
| `localNamePa` | String | Optional | Punjabi crop name. | `"ਕਣਕ (Kanak)"` | Max 80 characters. |
| `category` | String (Enum) | Required | Commodity group. | `"grain"` | One of: `grain`, `pulse`, `oilseed`, `vegetable`, `fruit`, `cash_crop`, `fodder`. |
| `defaultUnitId` | String | Required | Default trading unit ID. | `"unit_qtl"` | Must exist in `/units`. |
| `defaultUnitCode` | String | Required | Denormalised default unit code. | `"QTL"` | Must match `/units/{defaultUnitId}/unitCode`. |
| `agmarknetCommodityName` | String \| Null | Optional | Exact commodity label used by AGMARKNET. | `"Wheat"` | Max 80 chars or `null`. |
| `isActive` | Boolean | Required | Whether selectable for new listings. | `true` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 9. Crop Varieties (`/cropVarieties/{varietyId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `varietyId` | String | Required | Unique variety ID. | `"var_wheat_hd3086"` | Non-empty, matches parent key `{varietyId}`. |
| `cropId` | String | Required | Parent crop ID. | `"crop_wheat"` | Must exist in `/crops`. |
| `varietyCode` | String | Required | Short variety code. | `"HD-3086"` | 2–30 alphanumeric/hyphen chars. |
| `varietyName` | String | Required | Full variety name. | `"HD-3086 (Pusa Gautami)"` | 2–100 characters. |
| `typicalSeason` | String (Enum) | Required | Primary cropping season. | `"rabi"` | One of: `rabi`, `kharif`, `zaid`, `perennial`. |
| `agmarknetVarietyName` | String \| Null | Optional | Matching variety label in AGMARKNET. | `"Other"` | Max 80 chars or `null`. |
| `isActive` | Boolean | Required | Active status. | `true` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 10. Units (`/units/{unitId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `unitId` | String | Required | Unique unit ID. | `"unit_qtl"` | Non-empty, matches parent key `{unitId}`. |
| `unitCode` | String (Enum) | Required | Standard short code. | `"QTL"` | One of: `KG`, `QTL`, `MT`, `BAG_50KG`. |
| `unitName` | String | Required | Human-readable unit name. | `"Quintal"` | 2–40 characters. |
| `baseUnitCode` | String (Enum) | Required | Base weight unit for normalization. | `"KG"` | Must be `"KG"`. |
| `conversionToKg` | Integer | Required | Multiplier to convert 1 unit to KG. | `100` | Integer `> 0` (`1` for KG, `100` for QTL, `1000` for MT). |
| `isActive` | Boolean | Required | Active status. | `true` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 11. Quality Grades (`/qualityGrades/{gradeId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `gradeId` | String | Required | Unique grade ID. | `"grd_faq"` | Non-empty, matches parent key `{gradeId}`. |
| `gradeCode` | String (Enum) | Required | Standard grade code. | `"FAQ"` | One of: `FAQ`, `GRADE_A`, `GRADE_B`, `ORGANIC`, `PROCESSING`. |
| `gradeName` | String | Required | Display name of grade. | `"Fair Average Quality"` | 2–60 characters. |
| `description` | String | Required | Quality criteria explanation. | `"Standard mandi-ready produce meeting APMC Fair Average Quality norms."` | 5–300 characters. |
| `maxMoisturePercent` | Integer \| Null | Optional | Maximum allowed moisture percentage. | `12` | Integer `0–100` or `null`. |
| `maxForeignMatterPercent` | Integer \| Null | Optional | Maximum allowed foreign matter percentage. | `1` | Integer `0–100` or `null`. |
| `isActive` | Boolean | Required | Active status. | `true` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 12. Produce Listings (`/listings/{listingId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `listingId` | String | Required | Unique listing ID. | `"lst_001"` | Non-empty, matches parent key `{listingId}`. |
| `farmerUid` | String | Required | Owner farmer UID. | `"uid_farmer_001"` | Existing `users` UID. |
| `orgId` | String \| Null | Optional | FPO ID if listed via FPO. | `"org_fpo_001"` | Existing `organisations` key or `null`. |
| `farmId` | String \| Null | Optional | Source farm ID if linked. | `"frm_001"` | Existing `farms` ID owned by `farmerUid`, or `null`. |
| `cropId` | String | Required | Crop catalogue ID. | `"crop_wheat"` | Existing active `/crops` ID. |
| `cropName` | String | Required | Denormalised crop name. | `"Wheat"` | Matches `/crops/{cropId}/cropName`. |
| `varietyId` | String | Required | Variety catalogue ID. | `"var_wheat_hd3086"` | Existing `/cropVarieties` ID belonging to `cropId`. |
| `varietyName` | String | Required | Denormalised variety name. | `"HD-3086 (Pusa Gautami)"` | Matches `/cropVarieties/{varietyId}/varietyName`. |
| `gradeId` | String | Required | Quality grade ID. | `"grd_faq"` | Existing `/qualityGrades` ID. |
| `gradeCode` | String | Required | Denormalised grade code. | `"FAQ"` | Matches `/qualityGrades/{gradeId}/gradeCode`. |
| `title` | String | Required | Listing headline. | `"Fresh HD-3086 Wheat - Fair Average Quality (Ludhiana)"` | 5–140 characters. |
| `description` | String | Optional | Farmer's produce notes. | `"Cleaned and machine-harvested wheat stored in dry godown."` | Max 1000 characters. |
| `totalQuantity` | Integer | Required | Initial listed quantity. | `50` | Integer `> 0`. |
| `availableQuantity` | Integer | Required | Remaining unreserved quantity. | `50` | Integer `>= 0` and `<= totalQuantity`. |
| `reservedQuantity` | Integer | Required | Quantity locked by confirmed orders. | `0` | `totalQuantity - availableQuantity` (plus cancelled/released checks). |
| `unitId` | String | Required | Explicit unit reference. | `"unit_qtl"` | Existing `/units` ID. |
| `unitCode` | String | Required | Denormalised unit code. | `"QTL"` | Matches `/units/{unitId}/unitCode`. |
| `askingPricePerUnitPaise` | Integer | Required | Farmer's asking price per unit in paise. | `245000` | Integer `> 0`. |
| `minAcceptablePricePerUnitPaise` | Integer \| Null | Optional | Private floor price hint (not shown to buyers). | `235000` | Integer `> 0` and `<= askingPricePerUnitPaise`, or `null`. |
| `currency` | String (Enum) | Required | Currency code. | `"INR"` | Must be `"INR"`. |
| `stateCode` | String (Enum) | Required | Produce location state. | `"PB"` | One of: `PB`, `HR`. |
| `stateName` | String (Enum) | Required | Produce location state name. | `"Punjab"` | One of: `Punjab`, `Haryana`. |
| `districtName` | String | Required | Produce location district. | `"Ludhiana"` | Valid district in `stateCode`. |
| `districtSlug` | String | Required | Lowercase URL-safe district slug. | `"ludhiana"` | `^[a-z0-9_]+$`. |
| `pickupLocationSummary` | String | Required | Coarse pickup area (never exact home address). | `"Jagraon Block, Ludhiana District, Punjab"` | 5–150 characters. |
| `nearestMandiId` | String \| Null | Optional | Nearest reference mandi for price comparison. | `"mnd_pb_khanna"` | Existing `/mandis` ID or `null`. |
| `harvestDate` | String (Date) | Required | Harvest date (`YYYY-MM-DD`). | `"2026-11-25"` | Valid ISO date `<= today`. |
| `listingStatus` | String (Enum) | Required | Lifecycle status. | `"active"` | One of: `draft`, `pending_review`, `active`, `paused`, `reserved`, `partially_sold`, `sold`, `closed`, `expired`, `rejected`. |
| `cropStatusKey` | String | Required | Composite index key for RTDB queries. | `"crop_wheat#active"` | `{cropId}#{listingStatus}`. |
| `districtStatusKey` | String | Required | Composite index key for district queries. | `"PB_ludhiana#active"` | `{stateCode}_{districtSlug}#{listingStatus}`. |
| `activeOfferCount` | Integer | Required | Count of open (`pending`/`countered`) offers. | `1` | Integer `>= 0`. |
| `expiresAt` | String (UTC) | Required | Listing expiry timestamp. | `"2026-12-20T18:29:59Z"` | Valid ISO-8601 UTC string `> createdAt`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-12-01T06:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-12-02T09:15:00Z"` | Valid ISO-8601 UTC string. |

---

## 13. Markets / Mandis (`/mandis/{mandiId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `mandiId` | String | Required | Unique mandi identifier. | `"mnd_pb_khanna"` | Non-empty, matches parent key `{mandiId}`. |
| `marketName` | String | Required | Official mandi name. | `"Khanna Grain Market"` | 3–120 characters. |
| `agmarknetMarketCode` | String \| Null | Optional | AGMARKNET / APMC reference code. | `"PB_KHANNA"` | Uppercase alphanumeric/underscore or `null`. |
| `stateCode` | String (Enum) | Required | State code. | `"PB"` | One of: `PB`, `HR`. |
| `stateName` | String (Enum) | Required | State name. | `"Punjab"` | One of: `Punjab`, `Haryana`. |
| `districtName` | String | Required | District name. | `"Ludhiana"` | Valid district in `stateCode`. |
| `districtSlug` | String | Required | Lowercase slug. | `"ludhiana"` | `^[a-z0-9_]+$`. |
| `isActive` | Boolean | Required | Active status. | `true` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 14. Market Prices (`/marketPrices/{stateCode}/{yearMonth}/{priceId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `priceId` | String | Required | Unique price record ID. | `"prc_001"` | Non-empty, matches key `{priceId}`. |
| `stateCode` | String (Enum) | Required | State code (`PB` or `HR`). | `"PB"` | Matches partition key `{stateCode}`. |
| `stateName` | String (Enum) | Required | Full state name. | `"Punjab"` | `Punjab` if `PB`, `Haryana` if `HR`. |
| `districtName` | String | Required | District name of mandi. | `"Ludhiana"` | Matches `/mandis/{mandiId}/districtName`. |
| `mandiId` | String | Required | Mandi reference ID. | `"mnd_pb_khanna"` | Existing `/mandis` key. |
| `marketName` | String | Required | Denormalised market name. | `"Khanna Grain Market"` | Matches `/mandis/{mandiId}/marketName`. |
| `cropId` | String | Required | Commodity crop ID. | `"crop_wheat"` | Existing `/crops` key. |
| `cropName` | String | Required | Commodity name. | `"Wheat"` | Matches `/crops/{cropId}/cropName`. |
| `varietyId` | String \| Null | Optional | Crop variety ID if specified. | `"var_wheat_hd3086"` | Existing `/cropVarieties` key or `null`. |
| `varietyName` | String | Required | Variety label (`"Other"` / `"FAQ"` if unspecified). | `"HD-3086 (Pusa Gautami)"` | 2–100 characters. |
| `minPricePaise` | Integer | Required | Minimum observed price in paise. | `238000` | Integer `> 0`. |
| `maxPricePaise` | Integer | Required | Maximum observed price in paise. | `248000` | Integer `>= minPricePaise`. |
| `modalPricePaise` | Integer | Required | Modal (most frequent) price in paise. | `243500` | Integer `>= minPricePaise` and `<= maxPricePaise`. |
| `unitId` | String | Required | Price unit ID. | `"unit_qtl"` | Existing `/units` key. |
| `unitCode` | String | Required | Denormalised unit code. | `"QTL"` | Matches `/units/{unitId}/unitCode`. |
| `currency` | String (Enum) | Required | Currency code. | `"INR"` | Must be `"INR"`. |
| `observedDate` | String (Date) | Required | Date when mandi price was observed. | `"2026-12-02"` | `YYYY-MM-DD`; `YYYY-MM` must match `{yearMonth}` partition. |
| `priceSourceId` | String | Required | Reference to `/priceSources`. | `"src_agmarknet"` | Existing `/priceSources` key. |
| `sourceCode` | String (Enum) | Required | Source short code. | `"AGMARKNET_API"` | One of: `AGMARKNET_API`, `ADMIN_MANUAL`, `STATE_MANDI_BOARD`. |
| `sourceName` | String | Required | Human-readable source attribution. | `"AGMARKNET Portal (Govt. of India)"` | Matches `/priceSources/{priceSourceId}/sourceName`. |
| `importedAt` | String (UTC) | Required | Timestamp when ingested into RTDB. | `"2026-12-02T14:00:00Z"` | Valid ISO-8601 UTC string. |
| `importedByUid` | String | Required | Admin UID or `"system_scheduler"`. | `"system_scheduler"` | Valid admin UID or `"system_scheduler"`. |
| `verificationStatus` | String (Enum) | Required | Price record verification state. | `"verified"` | One of: `verified`, `pending_review`, `rejected`. |
| `notes` | String \| Null | Optional | Bulletin or manual fallback notes. | `"Daily mandi closing arrival bulletin."` | Max 300 chars or `null`. |

---

## 15. Price Sources (`/priceSources/{sourceId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `priceSourceId` | String | Required | Unique source ID. | `"src_agmarknet"` | Non-empty, matches parent key `{sourceId}`. |
| `sourceCode` | String (Enum) | Required | Source identifier code. | `"AGMARKNET_API"` | One of: `AGMARKNET_API`, `ADMIN_MANUAL`, `STATE_MANDI_BOARD`. |
| `sourceName` | String | Required | Display name of source. | `"AGMARKNET Portal (Govt. of India)"` | 3–120 characters. |
| `sourceType` | String (Enum) | Required | Ingestion mechanism. | `"automated_api"` | One of: `automated_api`, `manual_fallback`. |
| `authorityName` | String | Required | Publishing government/institutional body. | `"Directorate of Marketing & Inspection (DMI), MoA&FW"` | 3–150 characters. |
| `reliabilityTier` | String (Enum) | Required | Trust classification. | `"primary_official"` | One of: `primary_official`, `secondary_official`, `admin_verified`. |
| `isActive` | Boolean | Required | Whether active for ingestion. | `true` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-09-01T00:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 16. Offers (`/offers/{offerId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `offerId` | String | Required | Unique offer ID. | `"off_001"` | Non-empty, matches parent key `{offerId}`. |
| `listingId` | String | Required | Target produce listing ID. | `"lst_001"` | Existing `/listings` ID. |
| `farmerUid` | String | Required | Owner farmer UID (copied from listing). | `"uid_farmer_001"` | Matches `/listings/{listingId}/farmerUid`. |
| `buyerUid` | String | Required | Submitting buyer UID. | `"uid_buyer_001"` | Existing `users` UID (`role == "buyer"`), `!= farmerUid`. |
| `cropId` | String | Required | Denormalised crop ID. | `"crop_wheat"` | Matches `/listings/{listingId}/cropId`. |
| `cropName` | String | Required | Denormalised crop name. | `"Wheat"` | Matches `/listings/{listingId}/cropName`. |
| `listingTitle` | String | Required | Denormalised listing headline. | `"Fresh HD-3086 Wheat..."` | Matches `/listings/{listingId}/title`. |
| `currentVersion` | Integer | Required | Latest version counter in `/offerVersions`. | `1` | Integer `>= 1`. |
| `offeredQuantity` | Integer | Required | Quantity requested by buyer. | `30` | Integer `> 0` and `<= listing.availableQuantity`. |
| `unitId` | String | Required | Unit ID (matches listing). | `"unit_qtl"` | Matches `/listings/{listingId}/unitId`. |
| `unitCode` | String | Required | Unit code. | `"QTL"` | Matches `/listings/{listingId}/unitCode`. |
| `offeredPricePerUnitPaise` | Integer | Required | Bid price per unit in paise. | `242000` | Integer `> 0`. |
| `totalOfferAmountPaise` | Integer | Required | Server-computed total (`qty * price`). | `7260000` | Must equal `offeredQuantity * offeredPricePerUnitPaise`. |
| `currency` | String (Enum) | Required | Currency code. | `"INR"` | Must be `"INR"`. |
| `deliveryPreference` | String (Enum) | Required | Proposed logistics arrangement. | `"farm_pickup"` | One of: `farm_pickup`, `mandi_dropoff`, `buyer_transport`. |
| `proposedPickupDate` | String (Date) | Required | Proposed pickup/delivery date. | `"2026-12-05"` | Valid `YYYY-MM-DD`, `>= today`. |
| `buyerNotes` | String \| Null | Optional | Buyer terms/notes. | `"Will send 10-ton truck..."` | Max 500 chars or `null`. |
| `offerStatus` | String (Enum) | Required | Current offer state. | `"pending"` | One of: `pending`, `countered`, `accepted`, `rejected`, `withdrawn`, `expired`. |
| `acceptedOrderId` | String \| Null | Optional | Created order ID when accepted. | `"ord_001"` | Required when `offerStatus == "accepted"`, else `null`/omitted. |
| `acceptedAt` | String (UTC) \| Null | Optional | Acceptance timestamp. | `"2026-12-02T11:30:00Z"` | Required when `offerStatus == "accepted"`. |
| `idempotencyKey` | String | Required | Client deduplication key for creation. | `"idem_off_buyer001_lst001_v1"` | 8–128 alphanumeric/hyphen/underscore chars. |
| `expiresAt` | String (UTC) | Required | Offer expiration timestamp. | `"2026-12-04T18:29:59Z"` | Valid ISO-8601 UTC string `> createdAt`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-12-02T09:15:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-12-02T09:15:00Z"` | Valid ISO-8601 UTC string. |

---

## 17. Offer Versions (`/offerVersions/{offerId}/{versionKey}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `offerId` | String | Required | Parent offer ID. | `"off_001"` | Matches parent key `{offerId}`. |
| `versionNumber` | Integer | Required | Sequential version integer (`v1` → `1`). | `1` | Integer `>= 1`; key formatted `v{versionNumber}`. |
| `actorUid` | String | Required | UID of buyer or farmer performing action. | `"uid_buyer_001"` | Must be `offer.buyerUid` or `offer.farmerUid`. |
| `actorRole` | String (Enum) | Required | Role of actor. | `"buyer"` | One of: `buyer`, `farmer`, `fpo_operator`. |
| `action` | String (Enum) | Required | Negotiation action taken. | `"created"` | One of: `created`, `countered`, `accepted`, `rejected`, `withdrawn`. |
| `offeredQuantity` | Integer | Required | Quantity in this version. | `30` | Integer `> 0`. |
| `unitId` | String | Required | Unit ID. | `"unit_qtl"` | Matches parent offer `unitId`. |
| `unitCode` | String | Required | Unit code. | `"QTL"` | Matches parent offer `unitCode`. |
| `offeredPricePerUnitPaise` | Integer | Required | Price per unit in paise in this version. | `242000` | Integer `> 0`. |
| `totalOfferAmountPaise` | Integer | Required | Server-computed total in paise. | `7260000` | `offeredQuantity * offeredPricePerUnitPaise`. |
| `currency` | String (Enum) | Required | Currency code. | `"INR"` | Must be `"INR"`. |
| `notes` | String \| Null | Optional | Reason or counter-offer message. | `"Initial offer at ₹2,420/QTL..."` | Max 500 chars or `null`. |
| `createdAt` | String (UTC) | Required | Immutable revision timestamp. | `"2026-12-02T09:15:00Z"` | Valid ISO-8601 UTC string. |

---

## 18. Orders (`/orders/{orderId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `orderId` | String | Required | Unique order ID. | `"ord_001"` | Non-empty, matches parent key `{orderId}`. |
| `listingId` | String | Required | Source listing ID. | `"lst_001"` | Existing `/listings` key. |
| `offerId` | String | Required | Accepted offer ID. | `"off_001"` | Existing `/offers` key (`offerStatus == "accepted"`). |
| `farmerUid` | String | Required | Seller farmer UID. | `"uid_farmer_001"` | Matches listing/offer `farmerUid`. |
| `buyerUid` | String | Required | Buyer UID. | `"uid_buyer_001"` | Matches offer `buyerUid`. |
| `orgId` | String \| Null | Optional | FPO ID if order belongs to an FPO listing. | `"org_fpo_001"` | Existing `organisations` key or `null`. |
| `quantity` | Integer | Required | Confirmed order quantity. | `30` | Integer `> 0`. |
| `unitId` | String | Required | Unit ID. | `"unit_qtl"` | Matches `acceptedOfferSnapshot.unitId`. |
| `unitCode` | String | Required | Unit code. | `"QTL"` | Matches `acceptedOfferSnapshot.unitCode`. |
| `agreedPricePerUnitPaise` | Integer | Required | Final price per unit in paise. | `242000` | Integer `> 0`. |
| `totalOrderAmountPaise` | Integer | Required | Total contract value in paise. | `7260000` | Must equal `quantity * agreedPricePerUnitPaise`. |
| `currency` | String (Enum) | Required | Currency code. | `"INR"` | Must be `"INR"`. |
| `orderStatus` | String (Enum) | Required | Fulfillment lifecycle state. | `"confirmed"` | One of: `confirmed`, `transport_assigned`, `in_transit`, `delivered`, `completed`, `cancelled`, `disputed`. |
| `paymentStatus` | String (Enum) | Required | Aggregate payment state. | `"pending"` | One of: `unpaid`, `pending`, `partially_paid`, `paid`, `failed`, `refunded`. |
| `deliveryPreference` | String (Enum) | Required | Agreed logistics mode. | `"farm_pickup"` | One of: `farm_pickup`, `mandi_dropoff`, `buyer_transport`. |
| `pickupLocationSummary` | String | Required | Pickup area description. | `"Jagraon Block, Ludhiana District, Punjab"` | 5–180 characters. |
| `deliveryDestinationSummary` | String | Required | Buyer destination description. | `"Karnal Grain Processing Unit, Karnal, Haryana"` | 5–180 characters. |
| `acceptedOfferSnapshot` | Object | Required | **Immutable** frozen snapshot of accepted terms (`offerId`, `acceptedVersion`, `cropId`, `cropName`, `varietyId`, `varietyName`, `gradeId`, `gradeCode`, `quantity`, `unitId`, `unitCode`, `agreedPricePerUnitPaise`, `totalOrderAmountPaise`, `currency`, `proposedPickupDate`, `acceptedAt`). | `{ ... }` | Written once at order creation; never updated afterward. |
| `idempotencyKey` | String | Required | Client deduplication key from acceptance call. | `"idem_accept_off001_v1"` | 8–128 chars; unique within `offer_accept`. |
| `createdAt` | String (UTC) | Required | Order creation timestamp. | `"2026-12-02T11:30:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last status update timestamp. | `"2026-12-02T11:30:00Z"` | Valid ISO-8601 UTC string. |

---

## 19. Order Events (`/orderEvents/{orderId}/{eventId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `eventId` | String | Required | Unique event ID within order. | `"oev_001"` | Non-empty, matches key `{eventId}`. |
| `orderId` | String | Required | Parent order ID. | `"ord_001"` | Matches parent key `{orderId}`. |
| `eventType` | String (Enum) | Required | Milestone category. | `"order_created"` | One of: `order_created`, `transport_assigned`, `dispatched`, `delivered`, `payment_updated`, `completed`, `cancelled`, `disputed`. |
| `previousStatus` | String \| Null | Optional | Prior `orderStatus` (or `null` at creation). | `null` | Valid `orderStatus` or `null`. |
| `newStatus` | String | Required | Resulting `orderStatus`. | `"confirmed"` | Valid `orderStatus`. |
| `actorUid` | String | Required | UID of user/system triggering event. | `"uid_farmer_001"` | Existing `users` UID or `"system"`. |
| `actorRole` | String (Enum) | Required | Actor's role. | `"farmer"` | One of: `farmer`, `buyer`, `fpo_operator`, `transporter`, `admin`, `system`. |
| `summary` | String | Required | Human-readable timeline message. | `"Farmer accepted offer off_001..."` | 5–300 characters. |
| `createdAt` | String (UTC) | Required | Event timestamp (append-only). | `"2026-12-02T11:30:00Z"` | Valid ISO-8601 UTC string. |

---

## 20. Transport Jobs (`/transportJobs/{jobId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `jobId` | String | Required | Unique transport job ID. | `"trn_001"` | Non-empty, matches parent key `{jobId}`. |
| `orderId` | String | Required | Linked order ID. | `"ord_001"` | Existing `/orders` key. |
| `listingId` | String | Required | Denormalised listing ID. | `"lst_001"` | Matches `/orders/{orderId}/listingId`. |
| `farmerUid` | String | Required | Seller farmer UID. | `"uid_farmer_001"` | Matches `/orders/{orderId}/farmerUid`. |
| `buyerUid` | String | Required | Buyer UID. | `"uid_buyer_001"` | Matches `/orders/{orderId}/buyerUid`. |
| `transporterUid` | String \| Null | Optional | Assigned transporter UID. | `"uid_transporter_001"` | Existing `users` UID (`role == "transporter"`) or `null` if unassigned. |
| `vehicleNumber` | String \| Null | Optional | Indian vehicle registration plate. | `"PB-10-GH-4421"` | Valid registration format or `null`. |
| `vehicleType` | String (Enum) | Required | Vehicle size category. | `"mini_truck_10t"` | One of: `tractor_trolley`, `pickup_3t`, `mini_truck_10t`, `truck_16t`, `container_25t`. |
| `pickupStateCode` | String (Enum) | Required | Origin state code. | `"PB"` | One of: `PB`, `HR`. |
| `pickupDistrict` | String | Required | Origin district. | `"Ludhiana"` | Valid district in `pickupStateCode`. |
| `dropStateCode` | String (Enum) | Required | Destination state code. | `"HR"` | One of: `PB`, `HR` (or valid Indian state code). |
| `dropDistrict` | String | Required | Destination district. | `"Karnal"` | 2–60 characters. |
| `scheduledPickupAt` | String (UTC) | Required | Scheduled pickup timestamp. | `"2026-12-05T04:30:00Z"` | Valid ISO-8601 UTC string. |
| `actualPickupAt` | String (UTC) \| Null | Optional | Recorded pickup timestamp. | `"2026-12-05T05:05:00Z"` | Valid ISO-8601 UTC string or `null`. |
| `actualDeliveryAt` | String (UTC) \| Null | Optional | Recorded delivery timestamp. | `"2026-12-05T11:40:00Z"` | Valid ISO-8601 UTC string `>= actualPickupAt`, or `null`. |
| `freightFeePaise` | Integer | Required | Agreed transport charge in paise. | `450000` | Integer `>= 0`. |
| `currency` | String (Enum) | Required | Currency code. | `"INR"` | Must be `"INR"`. |
| `transportStatus` | String (Enum) | Required | Current logistics state. | `"assigned"` | One of: `unassigned`, `assigned`, `en_route_pickup`, `picked_up`, `in_transit`, `delivered`, `cancelled`. |
| `proofOfDeliveryRef` | String \| Null | Optional | Storage path to weighbridge/delivery slip. | `"pod/ord_001/weighbridge_slip_001.jpg"` | Relative storage path or `null`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-12-02T12:15:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-12-05T11:40:00Z"` | Valid ISO-8601 UTC string. |

---

## 21. Payment Records (`/paymentRecords/{paymentId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `paymentId` | String | Required | Unique payment record ID. | `"pay_001"` | Non-empty, matches parent key `{paymentId}`. |
| `orderId` | String | Required | Linked order ID. | `"ord_001"` | Existing `/orders` key. |
| `payerUid` | String | Required | Payer UID (typically buyer). | `"uid_buyer_001"` | Matches `/orders/{orderId}/buyerUid` (or farmer for refund). |
| `payeeUid` | String | Required | Payee UID (typically farmer/FPO). | `"uid_farmer_001"` | Matches `/orders/{orderId}/farmerUid`. |
| `paymentMethod` | String (Enum) | Required | Payment rail used. | `"neft"` | One of: `upi`, `neft`, `rtgs`, `imps`, `mandi_settlement`, `cash_verified`. |
| `paymentDirection` | String (Enum) | Required | Fund flow direction. | `"buyer_to_farmer"` | One of: `buyer_to_escrow`, `buyer_to_farmer`, `platform_to_farmer`, `refund`. |
| `amountPaise` | Integer | Required | Payment amount in paise. | `7260000` | Integer `> 0`. |
| `currency` | String (Enum) | Required | Currency code. | `"INR"` | Must be `"INR"`. |
| `transactionReference` | String | Required | Bank UTR / UPI reference / receipt ID. | `"NEFT261205998811"` | 6–80 alphanumeric/hyphen chars. |
| `paymentStatus` | String (Enum) | Required | Verification/settlement state. | `"settled"` | One of: `initiated`, `pending_verification`, `settled`, `failed`, `refunded`. |
| `paidAt` | String (UTC) | Required | Timestamp buyer initiated/paid. | `"2026-12-05T13:15:00Z"` | Valid ISO-8601 UTC string. |
| `verifiedByUid` | String \| Null | Optional | Admin/FPO UID confirming settlement. | `"uid_admin_001"` | Existing `users` UID or `null`. |
| `verifiedAt` | String (UTC) \| Null | Optional | Verification timestamp. | `"2026-12-05T14:00:00Z"` | Valid ISO-8601 UTC string or `null`. |
| `idempotencyKey` | String | Required | Client deduplication key. | `"idem_pay_ord001_01"` | 8–128 chars. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-12-05T13:15:00Z"` | Valid ISO-8601 UTC string. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-12-05T14:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 22. Notifications (`/notifications/{recipientUid}/{notificationId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `notificationId` | String | Required | Unique notification ID. | `"ntf_001"` | Non-empty, matches key `{notificationId}`. |
| `recipientUid` | String | Required | Target user UID. | `"uid_buyer_001"` | Matches partition key `{recipientUid}`. |
| `notificationType` | String (Enum) | Required | Event category. | `"offer_accepted"` | One of: `offer_received`, `offer_countered`, `offer_accepted`, `offer_rejected`, `order_created`, `transport_assigned`, `delivery_completed`, `payment_settled`, `verification_updated`. |
| `title` | String | Required | Short alert title. | `"Your offer on Wheat was accepted"` | 3–120 characters. |
| `body` | String | Required | Notification body text. | `"Gurpreet Singh G. accepted your offer..."` | 5–400 characters. |
| `entityType` | String (Enum) | Required | Target entity for deep linking. | `"order"` | One of: `listing`, `offer`, `order`, `transport_job`, `payment`, `verification`. |
| `entityId` | String | Required | ID of target entity. | `"ord_001"` | Non-empty valid entity ID. |
| `isRead` | Boolean | Required | Read status flag. | `false` | Boolean `true` or `false`. |
| `createdAt` | String (UTC) | Required | Creation timestamp. | `"2026-12-02T11:30:01Z"` | Valid ISO-8601 UTC string. |
| `readAt` | String (UTC) \| Null | Optional | Timestamp when user read notification. | `null` | Valid ISO-8601 UTC string or `null`. |

---

## 23. Audit Events (`/auditEvents/{yearMonth}/{eventId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `eventId` | String | Required | Unique audit event ID. | `"aud_001"` | Non-empty, matches key `{eventId}`. |
| `actorUid` | String | Required | UID of user or `"system"`. | `"uid_farmer_001"` | Valid `users` UID or `"system"`. |
| `actorRole` | String (Enum) | Required | Role at time of action. | `"farmer"` | One of: `farmer`, `buyer`, `fpo_operator`, `transporter`, `admin`, `system`. |
| `action` | String | Required | Namespaced action verb. | `"offer.accepted"` | `^[a-z_]+\.[a-z_]+$`. |
| `targetEntity` | String | Required | Affected entity type. | `"order"` | Valid entity name. |
| `targetId` | String | Required | Affected record ID. | `"ord_001"` | Non-empty record ID. |
| `outcome` | String (Enum) | Required | Execution result. | `"success"` | One of: `success`, `denied`, `failure`. |
| `requestId` | String | Required | HTTP request correlation ID. | `"req_9a8b7c6d"` | Non-empty correlation ID. |
| `summary` | String | Required | Concise description of change. | `"Accepted offer off_001 and created order ord_001."` | 5–400 characters. |
| `createdAt` | String (UTC) | Required | Immutable UTC timestamp (`YYYY-MM` matches `{yearMonth}`). | `"2026-12-02T11:30:00Z"` | Valid ISO-8601 UTC string. |

---

## 24. Verification Records (`/verificationRecords/{verificationId}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schemaVersion` | Integer | Required | Schema version number. | `1` | Must equal `1`. |
| `verificationId` | String | Required | Unique verification record ID. | `"ver_001"` | Non-empty, matches parent key `{verificationId}`. |
| `subjectType` | String (Enum) | Required | Entity being verified. | `"farmer"` | One of: `farmer`, `buyer`, `fpo`, `transporter`, `farm`. |
| `subjectId` | String | Required | ID of subject (`uid`, `orgId`, or `farmId`). | `"uid_farmer_001"` | Existing key in target entity. |
| `ownerUid` | String | Required | Owning user UID (for access scoping). | `"uid_farmer_001"` | Existing `/users` UID. |
| `documentType` | String (Enum) | Required | Type of verification document. | `"aadhaar_masked"` | One of: `aadhaar_masked`, `pan`, `gstin`, `mandi_license`, `fpo_registration`, `land_record_jamabandi`, `driving_license_rc`. |
| `documentRefMasked` | String | Required | Masked document number (never store full Aadhaar). | `"XXXX-XXXX-4821"` | Must mask sensitive prefixes. |
| `verificationStatus` | String (Enum) | Required | Review decision state. | `"approved"` | One of: `pending`, `under_review`, `approved`, `rejected`. |
| `submittedAt` | String (UTC) | Required | Submission timestamp. | `"2026-10-01T08:10:00Z"` | Valid ISO-8601 UTC string. |
| `reviewedByUid` | String \| Null | Optional | Admin reviewer UID. | `"uid_admin_001"` | Existing admin UID or `null`. |
| `reviewedAt` | String (UTC) \| Null | Optional | Review completion timestamp. | `"2026-10-01T14:00:00Z"` | Valid ISO-8601 UTC string or `null`. |
| `rejectionReason` | String \| Null | Optional | Reason if rejected. | `null` | Required if `verificationStatus == "rejected"`, else `null`. |
| `updatedAt` | String (UTC) | Required | Last update timestamp. | `"2026-10-01T14:00:00Z"` | Valid ISO-8601 UTC string. |

---

## 25. Idempotency Keys (`/idempotencyKeys/{scope}/{idempotencyKey}`)

| Field Name | Data Type | Required | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `status` | String (Enum) | Required | Lock state of request. | `"completed"` | One of: `in_progress`, `completed`, `failed`. |
| `resourceType` | String \| Null | Optional | Entity created by request. | `"order"` | One of: `offer`, `order`, `payment`, or `null`. |
| `resourceId` | String \| Null | Optional | ID of created entity. | `"ord_001"` | Non-empty ID when `status == "completed"`, else `null`. |
| `actorUid` | String | Required | Requesting user UID. | `"uid_farmer_001"` | Existing `/users` UID. |
| `createdAt` | String (UTC) | Required | First-seen timestamp. | `"2026-12-02T11:30:00Z"` | Valid ISO-8601 UTC string. |
| `expiresAt` | String (UTC) | Required | TTL cleanup timestamp (e.g., +7 days). | `"2026-12-09T11:30:00Z"` | Valid ISO-8601 UTC string `> createdAt`. |
