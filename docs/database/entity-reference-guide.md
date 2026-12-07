# Entity Reference Guide (`entity-reference-guide.md`)

Because Firebase Realtime Database (RTDB) has no SQL `FOREIGN KEY` constraints or `JOIN` queries, relationships are represented using **explicit string ID references** (such as `farmerUid`, `cropId`, `listingId`, `buyerUid`, `offerId`, `orderId`) backed by **denormalised display fields** and **secondary indexes**.

This guide explains how all 24 entities connect together across the platform.

---

## 1. Visual Relationship Map

```mermaid
flowchart LR
    U["users / publicProfiles (uid)"] --> FP["farmerProfiles (uid)"]
    U --> BP["buyerProfiles (uid)"]
    U --> ORG["organisations (orgId)"]
    ORG --> OM["organisationMembers (orgId -> uid)"]
    FP --> FRM["farms (farmId, farmerUid)"]

    CRP["crops (cropId)"] --> VAR["cropVarieties (varietyId, cropId)"]
    MND["mandis (mandiId)"] --> PRC["marketPrices (priceId, mandiId, cropId)"]
    SRC["priceSources (priceSourceId)"] --> PRC
    UNT["units (unitId)"] --> LST["listings (listingId)"]
    GRD["qualityGrades (gradeId)"] --> LST

    FP --> LST["listings (farmerUid, farmId, cropId, varietyId)"]
    LST --> OFF["offers (offerId, listingId, buyerUid, farmerUid)"]
    BP --> OFF
    OFF --> OVR["offerVersions (offerId -> v1, v2...)"]

    OFF --> ORD["orders (orderId, offerId, listingId)"]
    ORD --> OEV["orderEvents (orderId -> eventId)"]
    ORD --> TRN["transportJobs (jobId, orderId, transporterUid)"]
    ORD --> PAY["paymentRecords (paymentId, orderId)"]

    U --> NTF["notifications (recipientUid -> notificationId)"]
    U --> VER["verificationRecords (verificationId, ownerUid)"]
    U --> AUD["auditEvents (yearMonth -> eventId)"]
```

---

## 2. Core Workflow Reference Chain (Step-by-Step)

Let us trace how IDs connect during a real trade from farm to buyer:

1. **Farmer & Farm Ownership (`uid` → `orgId` → `farmId`)**
   - A farmer signs in with Firebase Auth and receives a stable UID (e.g., `uid_farmer_001`).
   - `/users/uid_farmer_001`, `/publicProfiles/uid_farmer_001`, and `/farmerProfiles/uid_farmer_001` all share the **exact same key** `uid_farmer_001`.
   - If the farmer belongs to an FPO, `orgId: "org_fpo_001"` points to `/organisations/org_fpo_001`, and their membership role sits at `/organisationMembers/org_fpo_001/uid_farmer_001`.
   - Their land plot at `/farms/frm_001` stores `"farmerUid": "uid_farmer_001"`.

2. **Farmer Creates a Produce Listing (`farmerUid`, `farmId`, `cropId`, `varietyId`, `gradeId`, `unitId`)**
   - `/listings/lst_001` connects to:
     - **Owner:** `"farmerUid": "uid_farmer_001"` (and optional `"orgId": "org_fpo_001"`).
     - **Origin Farm:** `"farmId": "frm_001"` → `/farms/frm_001`.
     - **Crop Catalogue:** `"cropId": "crop_wheat"` → `/crops/crop_wheat`.
     - **Crop Variety:** `"varietyId": "var_wheat_hd3086"` → `/cropVarieties/var_wheat_hd3086`.
     - **Quality Grade:** `"gradeId": "grd_faq"` → `/qualityGrades/grd_faq`.
     - **Unit:** `"unitId": "unit_qtl"` → `/units/unit_qtl`.
     - **Nearest Mandi:** `"nearestMandiId": "mnd_pb_khanna"` → `/mandis/mnd_pb_khanna`.

3. **Buyer Discovers Market Prices & Listing (`cropId`, `mandiId`, `priceSourceId`)**
   - To compare the farmer's asking price (`245000` paise / QTL) against official mandi prices, the app checks `/marketPrices/PB/2026-12/prc_001` (found via `/indexes/marketPricesByCropMarketDate/crop_wheat/mnd_pb_khanna/2026-12-02`).
   - That price record references `"cropId": "crop_wheat"`, `"varietyId": "var_wheat_hd3086"`, `"mandiId": "mnd_pb_khanna"`, `"unitId": "unit_qtl"`, and `"priceSourceId": "src_agmarknet"`.

4. **Buyer Submits an Offer (`listingId`, `buyerUid`, `farmerUid`)**
   - `/offers/off_001` connects:
     - **Target Listing:** `"listingId": "lst_001"` → `/listings/lst_001`.
     - **Submitting Buyer:** `"buyerUid": "uid_buyer_001"` → `/publicProfiles/uid_buyer_001` and `/buyerProfiles/uid_buyer_001`.
     - **Listing Owner (Denormalised):** `"farmerUid": "uid_farmer_001"` so the farmer can view incoming offers directly via `/indexes/offersByFarmer/uid_farmer_001` without first scanning all listings.
   - Each negotiation step (initial offer, counter-offer, acceptance) is appended to `/offerVersions/off_001/v1`, `/offerVersions/off_001/v2`, etc.

5. **Farmer Accepts Offer → Order Created (`offerId`, `listingId`, `acceptedOfferSnapshot`)**
   - When `uid_farmer_001` accepts `off_001`, Django creates `/orders/ord_001` containing:
     - `"offerId": "off_001"` → links to the accepted offer.
     - `"listingId": "lst_001"` → links to the source listing (whose `availableQuantity` decreases from `50` to `20` and `reservedQuantity` becomes `30`).
     - `"farmerUid": "uid_farmer_001"` and `"buyerUid": "uid_buyer_001"`.
     - `"acceptedOfferSnapshot": { ... }` → **immutable copy** of crop, variety, grade, quantity, price per unit, and total amount at the moment of acceptance. Even if the farmer later edits the listing or the crop catalogue changes, the order contract remains unchanged.
   - An initial timeline record is added at `/orderEvents/ord_001/oev_001`.

6. **Transport & Delivery (`orderId`, `transporterUid`)**
   - `/transportJobs/trn_001` connects:
     - `"orderId": "ord_001"` → `/orders/ord_001`.
     - `"transporterUid": "uid_transporter_001"` → `/users/uid_transporter_001`.
     - `"farmerUid"` & `"buyerUid"` → copied onto the job so Django and RTDB rules can grant read access to both trade parties without extra joins.

7. **Payment Recording (`orderId`, `payerUid`, `payeeUid`)**
   - `/paymentRecords/pay_001` connects:
     - `"orderId": "ord_001"` → `/orders/ord_001`.
     - `"payerUid": "uid_buyer_001"` and `"payeeUid": "uid_farmer_001"`.
   - When verified/settled, Django updates both `/paymentRecords/pay_001/paymentStatus` and `/orders/ord_001/paymentStatus`, and appends an `orderEvent` (`payment_updated`).

8. **Notifications, Verifications & Audit (`recipientUid`, `ownerUid`, `targetId`)**
   - Every milestone writes a notification under `/notifications/{recipientUid}/{notificationId}` pointing to `entityType` (`"order"`) and `entityId` (`"ord_001"`).
   - KYC and FPO/Farm approvals live in `/verificationRecords/{verificationId}` with `ownerUid` and `subjectType`/`subjectId`.
   - Every sensitive mutation writes an append-only entry in `/auditEvents/{yearMonth}/{eventId}`.

---

## 3. Complete Reference Table Across All 24 Entities

| Entity | Primary Key | Outbound References (Points To) | Inbound References (Referenced By) |
| :--- | :--- | :--- | :--- |
| **Users** | `uid` | `orgId` → `organisations` | `publicProfiles`, `farmerProfiles`, `buyerProfiles`, `listings`, `offers`, `orders`, `notifications` |
| **Public Profiles** | `uid` | `orgId` → `organisations` | Read by buyers/farmers alongside listings, offers, orders |
| **Farmer Profiles** | `uid` | `uid` → `users`, `orgId` → `organisations`, `kycVerificationId` → `verificationRecords` | Accessed by Django during farmer onboarding & payouts |
| **Buyer Profiles** | `uid` | `uid` → `users`, `kycVerificationId` → `verificationRecords` | Accessed by Django during buyer verification & offer checks |
| **Organisations (FPO)** | `orgId` | `leadAdminUid` → `users`, `verificationId` → `verificationRecords` | `users`, `farmerProfiles`, `organisationMembers`, `farms`, `listings`, `orders` |
| **Organisation Members** | `{orgId}/{uid}` | `orgId` → `organisations`, `uid` → `users`, `approvedByUid` → `users` | FPO authorization checks |
| **Farms** | `farmId` | `farmerUid` → `users`, `orgId` → `organisations`, `verificationId` → `verificationRecords` | `listings` (`farmId`) |
| **Crops** | `cropId` | `defaultUnitId` → `units` | `cropVarieties`, `listings`, `marketPrices`, `offers` |
| **Crop Varieties** | `varietyId` | `cropId` → `crops` | `listings`, `marketPrices` |
| **Units** | `unitId` | — | `crops`, `listings`, `marketPrices`, `offers`, `offerVersions`, `orders` |
| **Quality Grades** | `gradeId` | — | `listings`, `orders.acceptedOfferSnapshot` |
| **Produce Listings** | `listingId` | `farmerUid`, `orgId`, `farmId`, `cropId`, `varietyId`, `gradeId`, `unitId`, `nearestMandiId` | `offers`, `orders`, `transportJobs` |
| **Mandis** | `mandiId` | — | `listings` (`nearestMandiId`), `marketPrices` (`mandiId`) |
| **Market Prices** | `{stateCode}/{yearMonth}/{priceId}` | `mandiId`, `cropId`, `varietyId`, `unitId`, `priceSourceId`, `importedByUid` | Referenced in price discovery UI & listing price comparison |
| **Price Sources** | `priceSourceId` | — | `marketPrices` (`priceSourceId`) |
| **Offers** | `offerId` | `listingId`, `farmerUid`, `buyerUid`, `cropId`, `unitId` | `offerVersions`, `orders` (`offerId`) |
| **Offer Versions** | `{offerId}/{versionKey}` | `offerId` → `offers`, `actorUid` → `users`, `unitId` → `units` | Negotiation audit trail for `offers` |
| **Orders** | `orderId` | `listingId`, `offerId`, `farmerUid`, `buyerUid`, `orgId`, `unitId` | `orderEvents`, `transportJobs`, `paymentRecords` |
| **Order Events** | `{orderId}/{eventId}` | `orderId` → `orders`, `actorUid` → `users` | Order timeline UI |
| **Transport Jobs** | `jobId` | `orderId`, `listingId`, `farmerUid`, `buyerUid`, `transporterUid` | `indexes/transportJobsByTransporter`, `indexes/transportJobsByOrder` |
| **Payment Records** | `paymentId` | `orderId`, `payerUid`, `payeeUid`, `verifiedByUid` | `indexes/paymentsByOrder` |
| **Notifications** | `{recipientUid}/{notificationId}` | `recipientUid` → `users`, `entityId` → (`orderId` / `offerId` / `verificationId`) | User notification inbox |
| **Audit Events** | `{yearMonth}/{eventId}` | `actorUid` → `users`, `targetId` → any entity | Admin compliance & debugging |
| **Verification Records** | `verificationId` | `ownerUid` → `users`, `reviewedByUid` → `users`, `subjectId` → entity | `farmerProfiles`, `buyerProfiles`, `organisations`, `farms` |

---

## 4. Why We Denormalise Certain Fields (And What Stays Source-of-Truth)

In RTDB, storing `"cropName": "Wheat"` inside `/listings/lst_001` alongside `"cropId": "crop_wheat"` is called **controlled denormalisation**:
- **Why:** When a buyer loads 20 listings, Django does not have to make 20 extra lookups to `/crops` just to display `"Wheat"` and `"QTL"`.
- **Rule for Safe Denormalisation:**
  - **Display labels** (`cropName`, `unitCode`, `gradeCode`, `orgName`, `marketName`) may be copied into child documents and indexes because they rarely change.
  - **Mutable authoritative state** (like `accountStatus`, `verificationStatus`, `availableQuantity`, `paymentStatus`) has **one source of truth** (the primary entity) and is updated atomically via Django multi-path updates whenever it changes.
  - **Historical contract terms** (`acceptedOfferSnapshot` inside `/orders/{orderId}`) are intentionally frozen at order creation and must **never** be mutated when the original listing or crop price changes.
