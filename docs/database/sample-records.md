# Sample Firebase RTDB Records (`sample-records.md`)

> **Disclaimer:** All people, businesses, phone numbers, vehicle registrations, bank/UPI references, and mandi price figures below are **100% fictional illustrative examples** created solely for database documentation and schema validation. Real mandi prices must always be imported from an authorised government source (e.g., AGMARKNET API) or entered by a verified administrator with source attribution—never fabricated.

---

## 1. Farmer (User + Public Profile + Farmer Profile + Farm)

### `/users/uid_farmer_001`
```json
{
  "schemaVersion": 1,
  "uid": "uid_farmer_001",
  "username": "gurpreet_singh_ldh",
  "fullName": "Gurpreet Singh Gill",
  "role": "farmer",
  "accountStatus": "active",
  "phoneNumber": "+919876500001",
  "email": "gurpreet.gill@example.in",
  "preferredLanguage": "pa",
  "stateCode": "PB",
  "districtName": "Ludhiana",
  "orgId": "org_fpo_001",
  "verificationStatus": "verified",
  "lastLoginAt": "2026-12-03T05:10:00Z",
  "createdAt": "2026-10-01T08:00:00Z",
  "updatedAt": "2026-12-03T05:10:00Z"
}
```

### `/publicProfiles/uid_farmer_001`
```json
{
  "schemaVersion": 1,
  "uid": "uid_farmer_001",
  "displayName": "Gurpreet Singh G.",
  "role": "farmer",
  "stateCode": "PB",
  "stateName": "Punjab",
  "districtName": "Ludhiana",
  "orgId": "org_fpo_001",
  "orgName": "Satluj Kisan Producer Organisation",
  "verificationBadge": "verified",
  "avatarUrl": "https://cdn.example.in/avatars/default-farmer.png",
  "completedOrdersCount": 14,
  "updatedAt": "2026-12-03T05:10:00Z"
}
```

### `/farmerProfiles/uid_farmer_001`
```json
{
  "schemaVersion": 1,
  "uid": "uid_farmer_001",
  "orgId": "org_fpo_001",
  "primaryCropIds": {
    "crop_wheat": true,
    "crop_paddy": true
  },
  "preferredMandiIds": {
    "mnd_pb_khanna": true,
    "mnd_pb_ludhiana": true
  },
  "totalFarmsCount": 2,
  "totalCultivatedAcres": 14,
  "payoutMethodStatus": "verified",
  "payoutAccountMasked": "UPI: gurpreet****@oksbi",
  "kycVerificationId": "ver_001",
  "verificationStatus": "verified",
  "createdAt": "2026-10-01T08:05:00Z",
  "updatedAt": "2026-11-15T10:20:00Z"
}
```

---

## 2. Buyer (User + Public Profile + Buyer Profile)

### `/users/uid_buyer_001`
```json
{
  "schemaVersion": 1,
  "uid": "uid_buyer_001",
  "username": "haryana_agro_mills",
  "fullName": "Rajeshwar Aggarwal",
  "role": "buyer",
  "accountStatus": "active",
  "phoneNumber": "+919812000044",
  "email": "procurement@haryanaagromills.example.in",
  "preferredLanguage": "hi",
  "stateCode": "HR",
  "districtName": "Karnal",
  "orgId": null,
  "verificationStatus": "verified",
  "lastLoginAt": "2026-12-03T04:55:00Z",
  "createdAt": "2026-10-05T09:00:00Z",
  "updatedAt": "2026-12-03T04:55:00Z"
}
```

### `/buyerProfiles/uid_buyer_001`
```json
{
  "schemaVersion": 1,
  "uid": "uid_buyer_001",
  "businessName": "Haryana Agro Grain Mills Pvt Ltd",
  "buyerType": "miller",
  "gstinMasked": "06AABCH****1Z5",
  "mandiLicenseNumber": "HR-KNL-2024-8841",
  "registeredStateCode": "HR",
  "registeredDistrictName": "Karnal",
  "operatingStates": {
    "PB": true,
    "HR": true
  },
  "preferredCropIds": {
    "crop_wheat": true,
    "crop_basmati": true
  },
  "kycVerificationId": "ver_002",
  "verificationStatus": "verified",
  "createdAt": "2026-10-05T09:00:00Z",
  "updatedAt": "2026-11-20T12:00:00Z"
}
```

---

## 3. FPO (Organisation + Lead User + Membership)

### `/organisations/org_fpo_001`
```json
{
  "schemaVersion": 1,
  "orgId": "org_fpo_001",
  "orgName": "Satluj Kisan Producer Organisation",
  "orgType": "fpo",
  "registrationNumber": "FPO-PB-LDH-2022-0194",
  "stateCode": "PB",
  "stateName": "Punjab",
  "districtName": "Ludhiana",
  "blockName": "Jagraon",
  "leadAdminUid": "uid_fpo_001",
  "contactPhoneMasked": "+9198140****2",
  "memberCount": 128,
  "verificationId": "ver_003",
  "verificationStatus": "verified",
  "accountStatus": "active",
  "createdAt": "2026-09-15T06:30:00Z",
  "updatedAt": "2026-12-01T09:15:00Z"
}
```

### `/organisationMembers/org_fpo_001/uid_farmer_001`
```json
{
  "schemaVersion": 1,
  "orgId": "org_fpo_001",
  "uid": "uid_farmer_001",
  "memberRole": "member",
  "membershipStatus": "active",
  "joinedAt": "2026-10-01T08:15:00Z",
  "approvedByUid": "uid_fpo_001",
  "updatedAt": "2026-10-01T08:15:00Z"
}
```

---

## 4. Transporter (User + Public Profile)

### `/users/uid_transporter_001`
```json
{
  "schemaVersion": 1,
  "uid": "uid_transporter_001",
  "username": "doaba_freight_pb",
  "fullName": "Harjinder Singh Sandhu",
  "role": "transporter",
  "accountStatus": "active",
  "phoneNumber": "+919855000099",
  "email": "dispatch@doabafreight.example.in",
  "preferredLanguage": "pa",
  "stateCode": "PB",
  "districtName": "Jalandhar",
  "orgId": null,
  "verificationStatus": "verified",
  "lastLoginAt": "2026-12-03T04:20:00Z",
  "createdAt": "2026-10-10T07:00:00Z",
  "updatedAt": "2026-12-03T04:20:00Z"
}
```

### `/publicProfiles/uid_transporter_001`
```json
{
  "schemaVersion": 1,
  "uid": "uid_transporter_001",
  "displayName": "Doaba Agri Freight (Harjinder S.)",
  "role": "transporter",
  "stateCode": "PB",
  "stateName": "Punjab",
  "districtName": "Jalandhar",
  "orgId": null,
  "orgName": null,
  "verificationBadge": "verified",
  "avatarUrl": "https://cdn.example.in/avatars/default-transporter.png",
  "completedOrdersCount": 31,
  "updatedAt": "2026-12-03T04:20:00Z"
}
```

---

## 5. Crop & Variety Catalogue

### `/crops/crop_wheat`
```json
{
  "schemaVersion": 1,
  "cropId": "crop_wheat",
  "cropCode": "WHEAT",
  "cropName": "Wheat",
  "localNameHi": "गेहूँ (Gehun)",
  "localNamePa": "ਕਣਕ (Kanak)",
  "category": "grain",
  "defaultUnitId": "unit_qtl",
  "defaultUnitCode": "QTL",
  "agmarknetCommodityName": "Wheat",
  "isActive": true,
  "createdAt": "2026-09-01T00:00:00Z",
  "updatedAt": "2026-09-01T00:00:00Z"
}
```

### `/cropVarieties/var_wheat_hd3086`
```json
{
  "schemaVersion": 1,
  "varietyId": "var_wheat_hd3086",
  "cropId": "crop_wheat",
  "varietyCode": "HD-3086",
  "varietyName": "HD-3086 (Pusa Gautami)",
  "typicalSeason": "rabi",
  "agmarknetVarietyName": "Other",
  "isActive": true,
  "createdAt": "2026-09-01T00:00:00Z",
  "updatedAt": "2026-09-01T00:00:00Z"
}
```

---

## 6. Produce Listing

### `/listings/lst_001`
```json
{
  "schemaVersion": 1,
  "listingId": "lst_001",
  "farmerUid": "uid_farmer_001",
  "orgId": "org_fpo_001",
  "farmId": "frm_001",
  "cropId": "crop_wheat",
  "cropName": "Wheat",
  "varietyId": "var_wheat_hd3086",
  "varietyName": "HD-3086 (Pusa Gautami)",
  "gradeId": "grd_faq",
  "gradeCode": "FAQ",
  "title": "Fresh HD-3086 Wheat - Fair Average Quality (Ludhiana)",
  "description": "Cleaned and machine-harvested wheat stored in dry godown. Moisture below 11.5%.",
  "totalQuantity": 50,
  "availableQuantity": 50,
  "reservedQuantity": 0,
  "unitId": "unit_qtl",
  "unitCode": "QTL",
  "askingPricePerUnitPaise": 245000,
  "minAcceptablePricePerUnitPaise": 235000,
  "currency": "INR",
  "stateCode": "PB",
  "stateName": "Punjab",
  "districtName": "Ludhiana",
  "districtSlug": "ludhiana",
  "pickupLocationSummary": "Jagraon Block, Ludhiana District, Punjab",
  "nearestMandiId": "mnd_pb_khanna",
  "harvestDate": "2026-11-25",
  "listingStatus": "active",
  "cropStatusKey": "crop_wheat#active",
  "districtStatusKey": "PB_ludhiana#active",
  "activeOfferCount": 1,
  "expiresAt": "2026-12-20T18:29:59Z",
  "createdAt": "2026-12-01T06:00:00Z",
  "updatedAt": "2026-12-02T09:15:00Z"
}
```

---

## 7. Mandi Price (Illustrative Fictional Sample)

### `/marketPrices/PB/2026-12/prc_001`
*(Illustrative fictional figures; in production populated via authorised AGMARKNET API or manual admin fallback.)*
```json
{
  "schemaVersion": 1,
  "priceId": "prc_001",
  "stateCode": "PB",
  "stateName": "Punjab",
  "districtName": "Ludhiana",
  "mandiId": "mnd_pb_khanna",
  "marketName": "Khanna Grain Market",
  "cropId": "crop_wheat",
  "cropName": "Wheat",
  "varietyId": "var_wheat_hd3086",
  "varietyName": "HD-3086 (Pusa Gautami)",
  "minPricePaise": 238000,
  "maxPricePaise": 248000,
  "modalPricePaise": 243500,
  "unitId": "unit_qtl",
  "unitCode": "QTL",
  "currency": "INR",
  "observedDate": "2026-12-02",
  "priceSourceId": "src_agmarknet",
  "sourceCode": "AGMARKNET_API",
  "sourceName": "AGMARKNET Portal (Govt. of India)",
  "importedAt": "2026-12-02T14:00:00Z",
  "importedByUid": "system_scheduler",
  "verificationStatus": "verified",
  "notes": "Sample illustrative mandi bulletin entry (₹2,380 - ₹2,480 / QTL)."
}
```

### `/marketPrices/HR/2026-12/prc_002` (Manual Admin Fallback Example)
```json
{
  "schemaVersion": 1,
  "priceId": "prc_002",
  "stateCode": "HR",
  "stateName": "Haryana",
  "districtName": "Karnal",
  "mandiId": "mnd_hr_karnal",
  "marketName": "Karnal New Grain Market",
  "cropId": "crop_basmati",
  "cropName": "Basmati Paddy",
  "varietyId": "var_basmati_1121",
  "varietyName": "Pusa Basmati 1121",
  "minPricePaise": 385000,
  "maxPricePaise": 412000,
  "modalPricePaise": 398000,
  "unitId": "unit_qtl",
  "unitCode": "QTL",
  "currency": "INR",
  "observedDate": "2026-12-02",
  "priceSourceId": "src_admin_manual",
  "sourceCode": "ADMIN_MANUAL",
  "sourceName": "Admin Verified Mandi Entry",
  "importedAt": "2026-12-02T16:10:00Z",
  "importedByUid": "uid_admin_001",
  "verificationStatus": "verified",
  "notes": "Entered by platform admin from Haryana State Agricultural Marketing Board daily bulletin due to API timeout."
}
```

---

## 8. Buyer Offer (Pending State)

### `/offers/off_001`
```json
{
  "schemaVersion": 1,
  "offerId": "off_001",
  "listingId": "lst_001",
  "farmerUid": "uid_farmer_001",
  "buyerUid": "uid_buyer_001",
  "cropId": "crop_wheat",
  "cropName": "Wheat",
  "listingTitle": "Fresh HD-3086 Wheat - Fair Average Quality (Ludhiana)",
  "currentVersion": 1,
  "offeredQuantity": 30,
  "unitId": "unit_qtl",
  "unitCode": "QTL",
  "offeredPricePerUnitPaise": 242000,
  "totalOfferAmountPaise": 7260000,
  "currency": "INR",
  "deliveryPreference": "farm_pickup",
  "proposedPickupDate": "2026-12-05",
  "buyerNotes": "Will send 10-ton truck with electronic weighbridge slip.",
  "offerStatus": "pending",
  "idempotencyKey": "idem_off_buyer001_lst001_v1",
  "expiresAt": "2026-12-04T18:29:59Z",
  "createdAt": "2026-12-02T09:15:00Z",
  "updatedAt": "2026-12-02T09:15:00Z"
}
```

---

## 9. Accepted Offer (After Farmer Acceptance)

### `/offers/off_001` (Updated State)
```json
{
  "schemaVersion": 1,
  "offerId": "off_001",
  "listingId": "lst_001",
  "farmerUid": "uid_farmer_001",
  "buyerUid": "uid_buyer_001",
  "cropId": "crop_wheat",
  "cropName": "Wheat",
  "listingTitle": "Fresh HD-3086 Wheat - Fair Average Quality (Ludhiana)",
  "currentVersion": 2,
  "offeredQuantity": 30,
  "unitId": "unit_qtl",
  "unitCode": "QTL",
  "offeredPricePerUnitPaise": 242000,
  "totalOfferAmountPaise": 7260000,
  "currency": "INR",
  "deliveryPreference": "farm_pickup",
  "proposedPickupDate": "2026-12-05",
  "buyerNotes": "Will send 10-ton truck with electronic weighbridge slip.",
  "offerStatus": "accepted",
  "acceptedOrderId": "ord_001",
  "acceptedAt": "2026-12-02T11:30:00Z",
  "idempotencyKey": "idem_off_buyer001_lst001_v1",
  "expiresAt": "2026-12-04T18:29:59Z",
  "createdAt": "2026-12-02T09:15:00Z",
  "updatedAt": "2026-12-02T11:30:00Z"
}
```

### `/offerVersions/off_001/v2`
```json
{
  "schemaVersion": 1,
  "offerId": "off_001",
  "versionNumber": 2,
  "actorUid": "uid_farmer_001",
  "actorRole": "farmer",
  "action": "accepted",
  "offeredQuantity": 30,
  "unitId": "unit_qtl",
  "unitCode": "QTL",
  "offeredPricePerUnitPaise": 242000,
  "totalOfferAmountPaise": 7260000,
  "currency": "INR",
  "notes": "Offer accepted by farmer; 30 QTL reserved and order ord_001 created.",
  "createdAt": "2026-12-02T11:30:00Z"
}
```

---

## 10. Order (With Immutable Accepted Offer Snapshot)

### `/orders/ord_001`
```json
{
  "schemaVersion": 1,
  "orderId": "ord_001",
  "listingId": "lst_001",
  "offerId": "off_001",
  "farmerUid": "uid_farmer_001",
  "buyerUid": "uid_buyer_001",
  "orgId": "org_fpo_001",
  "quantity": 30,
  "unitId": "unit_qtl",
  "unitCode": "QTL",
  "agreedPricePerUnitPaise": 242000,
  "totalOrderAmountPaise": 7260000,
  "currency": "INR",
  "orderStatus": "confirmed",
  "paymentStatus": "pending",
  "deliveryPreference": "farm_pickup",
  "pickupLocationSummary": "Jagraon Block, Ludhiana District, Punjab",
  "deliveryDestinationSummary": "Karnal Grain Processing Unit, Karnal, Haryana",
  "acceptedOfferSnapshot": {
    "offerId": "off_001",
    "acceptedVersion": 2,
    "cropId": "crop_wheat",
    "cropName": "Wheat",
    "varietyId": "var_wheat_hd3086",
    "varietyName": "HD-3086 (Pusa Gautami)",
    "gradeId": "grd_faq",
    "gradeCode": "FAQ",
    "quantity": 30,
    "unitId": "unit_qtl",
    "unitCode": "QTL",
    "agreedPricePerUnitPaise": 242000,
    "totalOrderAmountPaise": 7260000,
    "currency": "INR",
    "proposedPickupDate": "2026-12-05",
    "acceptedAt": "2026-12-02T11:30:00Z"
  },
  "idempotencyKey": "idem_accept_off001_v1",
  "createdAt": "2026-12-02T11:30:00Z",
  "updatedAt": "2026-12-02T11:30:00Z"
}
```

---

## 11. Transport Job

### `/transportJobs/trn_001`
```json
{
  "schemaVersion": 1,
  "jobId": "trn_001",
  "orderId": "ord_001",
  "listingId": "lst_001",
  "farmerUid": "uid_farmer_001",
  "buyerUid": "uid_buyer_001",
  "transporterUid": "uid_transporter_001",
  "vehicleNumber": "PB-10-GH-4421",
  "vehicleType": "mini_truck_10t",
  "pickupStateCode": "PB",
  "pickupDistrict": "Ludhiana",
  "dropStateCode": "HR",
  "dropDistrict": "Karnal",
  "scheduledPickupAt": "2026-12-05T04:30:00Z",
  "actualPickupAt": "2026-12-05T05:05:00Z",
  "actualDeliveryAt": "2026-12-05T11:40:00Z",
  "freightFeePaise": 450000,
  "currency": "INR",
  "transportStatus": "delivered",
  "proofOfDeliveryRef": "pod/ord_001/weighbridge_slip_001.jpg",
  "createdAt": "2026-12-02T12:15:00Z",
  "updatedAt": "2026-12-05T11:40:00Z"
}
```

---

## 12. Payment Record

### `/paymentRecords/pay_001`
```json
{
  "schemaVersion": 1,
  "paymentId": "pay_001",
  "orderId": "ord_001",
  "payerUid": "uid_buyer_001",
  "payeeUid": "uid_farmer_001",
  "paymentMethod": "neft",
  "paymentDirection": "buyer_to_farmer",
  "amountPaise": 7260000,
  "currency": "INR",
  "transactionReference": "NEFT261205998811",
  "paymentStatus": "settled",
  "paidAt": "2026-12-05T13:15:00Z",
  "verifiedByUid": "uid_admin_001",
  "verifiedAt": "2026-12-05T14:00:00Z",
  "idempotencyKey": "idem_pay_ord001_01",
  "createdAt": "2026-12-05T13:15:00Z",
  "updatedAt": "2026-12-05T14:00:00Z"
}
```
