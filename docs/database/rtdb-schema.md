# Complete Firebase RTDB Schema (`rtdb-schema.md`)

This document defines the complete JSON tree for the **Farmer-to-Market Digital Platform** in Firebase Realtime Database (RTDB).

## Design Principles Applied

1. **Shallow Tree (Max 2–3 Levels):** All major entities live under top-level root nodes so reading one entity never downloads unrelated child lists.
2. **Partitioned High-Volume Nodes:** Time-series or user-scoped logs (`marketPrices`, `auditEvents`, `notifications`, `offerVersions`, `orderEvents`) are partitioned by `{stateCode}/{yearMonth}`, `{recipientUid}`, `{offerId}`, or `{orderId}` so no single parent node grows unbounded.
3. **Private vs. Public Separation:** Sensitive account and KYC fields sit in private nodes (`/users`, `/farmerProfiles`, `/buyerProfiles`, `/verificationRecords`, `/paymentRecords`), separate from `/publicProfiles`.
4. **Exact Money & Explicit Units:** All monetary values end in `Paise` and are stored as **64-bit integers** (`1 INR = 100 paise`). Quantities are stored with explicit `unitId` and `unitCode`.
5. **UTC Timestamps:** All timestamps use ISO-8601 UTC format (`YYYY-MM-DDTHH:MM:SSZ`), and market observation dates use `YYYY-MM-DD`.
6. **Schema Versioning:** Every entity record includes `"schemaVersion": 1` to support safe future schema evolution.

---

## Top-Level Root Node Map

| # | Root Path | Entity / Purpose | Access Tier |
| :--- | :--- | :--- | :--- |
| 1 | `/users/{uid}` | Core user account & auth role metadata | Private (Owner read / Django write) |
| 2 | `/publicProfiles/{uid}` | Discoverable public profile summary | Authenticated read / Django write |
| 3 | `/farmerProfiles/{uid}` | Farmer-specific private & operational profile | Private (Owner & Admin / Django) |
| 4 | `/buyerProfiles/{uid}` | Buyer-specific business & license profile | Private (Owner & Admin / Django) |
| 5 | `/organisations/{orgId}` | FPO (Farmer Producer Organisation) master record | Authenticated read / Django write |
| 6 | `/organisationMembers/{orgId}/{uid}` | FPO membership & role mapping | Org members & Admin / Django write |
| 7 | `/farms/{farmId}` | Farm land records owned by farmers | Private (Owner, FPO, Admin / Django) |
| 8 | `/crops/{cropId}` | Master crop catalogue | Public/Authenticated read / Admin write |
| 9 | `/cropVarieties/{varietyId}` | Crop variety catalogue | Public/Authenticated read / Admin write |
| 10 | `/units/{unitId}` | Measurement units catalogue | Public/Authenticated read / Admin write |
| 11 | `/qualityGrades/{gradeId}` | Produce quality grades catalogue | Public/Authenticated read / Admin write |
| 12 | `/listings/{listingId}` | Produce listings created by farmers/FPOs | Authenticated read / Django write |
| 13 | `/mandis/{mandiId}` | Regulated agricultural markets (Punjab & Haryana) | Public/Authenticated read / Admin write |
| 14 | `/marketPrices/{stateCode}/{yearMonth}/{priceId}` | Observed mandi prices (AGMARKNET / Admin fallback) | Public/Authenticated read / Admin write |
| 15 | `/priceSources/{sourceId}` | Price feed source registry | Authenticated read / Admin write |
| 16 | `/offers/{offerId}` | Buyer offers on produce listings | Restricted (Buyer, Farmer, Admin / Django) |
| 17 | `/offerVersions/{offerId}/{versionKey}` | Immutable offer & counter-offer revision history | Restricted (Buyer, Farmer, Admin / Django) |
| 18 | `/orders/{orderId}` | Confirmed orders with immutable offer snapshot | Restricted (Buyer, Farmer, Admin / Django) |
| 19 | `/orderEvents/{orderId}/{eventId}` | Append-only order status & timeline log | Restricted (Order parties / Django) |
| 20 | `/transportJobs/{jobId}` | Pickup & delivery logistics assigned to transporters | Restricted (Transporter, Order parties / Django) |
| 21 | `/paymentRecords/{paymentId}` | Payment & settlement ledger for orders | Private (Payer, Payee, Admin / Django) |
| 22 | `/notifications/{recipientUid}/{notificationId}` | Per-user real-time notifications | Private (Recipient read / Django write) |
| 23 | `/auditEvents/{yearMonth}/{eventId}` | System-wide immutable security & business audit log | Admin / Django service only |
| 24 | `/verificationRecords/{verificationId}` | KYC, FPO, Farm, and Transporter verification checks | Private (Owner & Admin / Django) |
| — | `/indexes/...` | Shallow fan-out query indexes | Role-scoped / Django managed |
| — | `/idempotencyKeys/{scope}/{idempotencyKey}` | Duplicate-request prevention keys | Django service only |

---

## Complete Firebase RTDB JSON Tree

> The JSON below shows the exact structural blueprint with field placeholders and representative types for every node. See [sample-records.md](file:///C:/Users/yjati/.gemini/antigravity/scratch/farmer-to-market-platform/docs/database/sample-records.md) for realistic Punjab & Haryana records, and [data-dictionary.md](file:///C:/Users/yjati/.gemini/antigravity/scratch/farmer-to-market-platform/docs/database/data-dictionary.md) for field-level rules.

```json
{
  "users": {
    "uid_farmer_001": {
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
  },

  "publicProfiles": {
    "uid_farmer_001": {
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
  },

  "farmerProfiles": {
    "uid_farmer_001": {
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
  },

  "buyerProfiles": {
    "uid_buyer_001": {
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
  },

  "organisations": {
    "org_fpo_001": {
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
  },

  "organisationMembers": {
    "org_fpo_001": {
      "uid_farmer_001": {
        "schemaVersion": 1,
        "orgId": "org_fpo_001",
        "uid": "uid_farmer_001",
        "memberRole": "member",
        "membershipStatus": "active",
        "joinedAt": "2026-10-01T08:15:00Z",
        "approvedByUid": "uid_fpo_001",
        "updatedAt": "2026-10-01T08:15:00Z"
      }
    }
  },

  "farms": {
    "frm_001": {
      "schemaVersion": 1,
      "farmId": "frm_001",
      "farmerUid": "uid_farmer_001",
      "orgId": "org_fpo_001",
      "farmName": "Gill Chak North Plot",
      "stateCode": "PB",
      "stateName": "Punjab",
      "districtName": "Ludhiana",
      "tehsilOrBlock": "Jagraon",
      "villageName": "Sidhwan Bet",
      "areaInAcres": 8,
      "irrigationType": "canal_and_tubewell",
      "soilType": "alluvial",
      "approxLatitude": 30.9461,
      "approxLongitude": 75.4758,
      "verificationId": "ver_004",
      "verificationStatus": "verified",
      "isActive": true,
      "createdAt": "2026-10-01T08:30:00Z",
      "updatedAt": "2026-10-12T11:00:00Z"
    }
  },

  "crops": {
    "crop_wheat": {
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
  },

  "cropVarieties": {
    "var_wheat_hd3086": {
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
  },

  "units": {
    "unit_qtl": {
      "schemaVersion": 1,
      "unitId": "unit_qtl",
      "unitCode": "QTL",
      "unitName": "Quintal",
      "baseUnitCode": "KG",
      "conversionToKg": 100,
      "isActive": true,
      "createdAt": "2026-09-01T00:00:00Z",
      "updatedAt": "2026-09-01T00:00:00Z"
    }
  },

  "qualityGrades": {
    "grd_faq": {
      "schemaVersion": 1,
      "gradeId": "grd_faq",
      "gradeCode": "FAQ",
      "gradeName": "Fair Average Quality",
      "description": "Standard mandi-ready produce meeting APMC Fair Average Quality norms.",
      "maxMoisturePercent": 12,
      "maxForeignMatterPercent": 1,
      "isActive": true,
      "createdAt": "2026-09-01T00:00:00Z",
      "updatedAt": "2026-09-01T00:00:00Z"
    }
  },

  "listings": {
    "lst_001": {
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
      "description": "Cleaned and machine-harvested wheat stored in dry godown.",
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
  },

  "mandis": {
    "mnd_pb_khanna": {
      "schemaVersion": 1,
      "mandiId": "mnd_pb_khanna",
      "marketName": "Khanna Grain Market",
      "agmarknetMarketCode": "PB_KHANNA",
      "stateCode": "PB",
      "stateName": "Punjab",
      "districtName": "Ludhiana",
      "districtSlug": "ludhiana",
      "isActive": true,
      "createdAt": "2026-09-01T00:00:00Z",
      "updatedAt": "2026-09-01T00:00:00Z"
    }
  },

  "marketPrices": {
    "PB": {
      "2026-12": {
        "prc_001": {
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
          "notes": "Daily mandi closing arrival bulletin."
        }
      }
    }
  },

  "priceSources": {
    "src_agmarknet": {
      "schemaVersion": 1,
      "priceSourceId": "src_agmarknet",
      "sourceCode": "AGMARKNET_API",
      "sourceName": "AGMARKNET Portal (Govt. of India)",
      "sourceType": "automated_api",
      "authorityName": "Directorate of Marketing & Inspection (DMI), MoA&FW",
      "reliabilityTier": "primary_official",
      "isActive": true,
      "createdAt": "2026-09-01T00:00:00Z",
      "updatedAt": "2026-09-01T00:00:00Z"
    }
  },

  "offers": {
    "off_001": {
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
  },

  "offerVersions": {
    "off_001": {
      "v1": {
        "schemaVersion": 1,
        "offerId": "off_001",
        "versionNumber": 1,
        "actorUid": "uid_buyer_001",
        "actorRole": "buyer",
        "action": "created",
        "offeredQuantity": 30,
        "unitId": "unit_qtl",
        "unitCode": "QTL",
        "offeredPricePerUnitPaise": 242000,
        "totalOfferAmountPaise": 7260000,
        "currency": "INR",
        "notes": "Initial offer at ₹2,420/QTL for 30 QTL.",
        "createdAt": "2026-12-02T09:15:00Z"
      }
    }
  },

  "orders": {
    "ord_001": {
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
        "acceptedVersion": 1,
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
  },

  "orderEvents": {
    "ord_001": {
      "oev_001": {
        "schemaVersion": 1,
        "eventId": "oev_001",
        "orderId": "ord_001",
        "eventType": "order_created",
        "previousStatus": null,
        "newStatus": "confirmed",
        "actorUid": "uid_farmer_001",
        "actorRole": "farmer",
        "summary": "Farmer accepted offer off_001; 30 QTL reserved from listing lst_001.",
        "createdAt": "2026-12-02T11:30:00Z"
      }
    }
  },

  "transportJobs": {
    "trn_001": {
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
      "actualPickupAt": null,
      "actualDeliveryAt": null,
      "freightFeePaise": 450000,
      "currency": "INR",
      "transportStatus": "assigned",
      "proofOfDeliveryRef": null,
      "createdAt": "2026-12-02T12:15:00Z",
      "updatedAt": "2026-12-02T12:15:00Z"
    }
  },

  "paymentRecords": {
    "pay_001": {
      "schemaVersion": 1,
      "paymentId": "pay_001",
      "orderId": "ord_001",
      "payerUid": "uid_buyer_001",
      "payeeUid": "uid_farmer_001",
      "paymentMethod": "neft",
      "paymentDirection": "buyer_to_farmer",
      "amountPaise": 7260000,
      "currency": "INR",
      "transactionReference": "NEFT261202998811",
      "paymentStatus": "pending_verification",
      "paidAt": "2026-12-02T15:00:00Z",
      "verifiedByUid": null,
      "verifiedAt": null,
      "idempotencyKey": "idem_pay_ord001_01",
      "createdAt": "2026-12-02T15:00:00Z",
      "updatedAt": "2026-12-02T15:00:00Z"
    }
  },

  "notifications": {
    "uid_buyer_001": {
      "ntf_001": {
        "schemaVersion": 1,
        "notificationId": "ntf_001",
        "recipientUid": "uid_buyer_001",
        "notificationType": "offer_accepted",
        "title": "Your offer on Wheat was accepted",
        "body": "Gurpreet Singh G. accepted your offer of ₹2,420/QTL for 30 QTL. Order ord_001 created.",
        "entityType": "order",
        "entityId": "ord_001",
        "isRead": false,
        "createdAt": "2026-12-02T11:30:01Z",
        "readAt": null
      }
    }
  },

  "auditEvents": {
    "2026-12": {
      "aud_001": {
        "schemaVersion": 1,
        "eventId": "aud_001",
        "actorUid": "uid_farmer_001",
        "actorRole": "farmer",
        "action": "offer.accepted",
        "targetEntity": "order",
        "targetId": "ord_001",
        "outcome": "success",
        "requestId": "req_9a8b7c6d",
        "summary": "Accepted offer off_001 and created order ord_001 for 30 QTL.",
        "createdAt": "2026-12-02T11:30:00Z"
      }
    }
  },

  "verificationRecords": {
    "ver_001": {
      "schemaVersion": 1,
      "verificationId": "ver_001",
      "subjectType": "farmer",
      "subjectId": "uid_farmer_001",
      "ownerUid": "uid_farmer_001",
      "documentType": "aadhaar_masked",
      "documentRefMasked": "XXXX-XXXX-4821",
      "verificationStatus": "approved",
      "submittedAt": "2026-10-01T08:10:00Z",
      "reviewedByUid": "uid_admin_001",
      "reviewedAt": "2026-10-01T14:00:00Z",
      "rejectionReason": null,
      "updatedAt": "2026-10-01T14:00:00Z"
    }
  },

  "indexes": {
    "listingsByFarmer": {
      "uid_farmer_001": {
        "lst_001": {
          "listingStatus": "active",
          "cropName": "Wheat",
          "availableQuantity": 50,
          "unitCode": "QTL",
          "askingPricePerUnitPaise": 245000,
          "updatedAt": "2026-12-02T09:15:00Z"
        }
      }
    },
    "listingsByOrg": {
      "org_fpo_001": {
        "lst_001": {
          "farmerUid": "uid_farmer_001",
          "listingStatus": "active",
          "cropName": "Wheat",
          "availableQuantity": 50,
          "unitCode": "QTL",
          "askingPricePerUnitPaise": 245000,
          "updatedAt": "2026-12-02T09:15:00Z"
        }
      }
    },
    "listingsByCrop": {
      "crop_wheat": {
        "lst_001": {
          "listingStatus": "active",
          "stateCode": "PB",
          "districtName": "Ludhiana",
          "availableQuantity": 50,
          "unitCode": "QTL",
          "askingPricePerUnitPaise": 245000,
          "createdAt": "2026-12-01T06:00:00Z"
        }
      }
    },
    "listingsByDistrict": {
      "PB_ludhiana": {
        "lst_001": {
          "listingStatus": "active",
          "cropId": "crop_wheat",
          "cropName": "Wheat",
          "availableQuantity": 50,
          "unitCode": "QTL",
          "askingPricePerUnitPaise": 245000,
          "createdAt": "2026-12-01T06:00:00Z"
        }
      }
    },
    "offersByListing": {
      "lst_001": {
        "off_001": {
          "buyerUid": "uid_buyer_001",
          "offerStatus": "pending",
          "offeredQuantity": 30,
          "offeredPricePerUnitPaise": 242000,
          "updatedAt": "2026-12-02T09:15:00Z"
        }
      }
    },
    "offersByBuyer": {
      "uid_buyer_001": {
        "off_001": {
          "listingId": "lst_001",
          "farmerUid": "uid_farmer_001",
          "offerStatus": "pending",
          "offeredPricePerUnitPaise": 242000,
          "updatedAt": "2026-12-02T09:15:00Z"
        }
      }
    },
    "offersByFarmer": {
      "uid_farmer_001": {
        "off_001": {
          "listingId": "lst_001",
          "buyerUid": "uid_buyer_001",
          "offerStatus": "pending",
          "offeredPricePerUnitPaise": 242000,
          "updatedAt": "2026-12-02T09:15:00Z"
        }
      }
    },
    "ordersByFarmer": {
      "uid_farmer_001": {
        "ord_001": {
          "orderStatus": "confirmed",
          "paymentStatus": "pending",
          "buyerUid": "uid_buyer_001",
          "totalOrderAmountPaise": 7260000,
          "createdAt": "2026-12-02T11:30:00Z"
        }
      }
    },
    "ordersByBuyer": {
      "uid_buyer_001": {
        "ord_001": {
          "orderStatus": "confirmed",
          "paymentStatus": "pending",
          "farmerUid": "uid_farmer_001",
          "totalOrderAmountPaise": 7260000,
          "createdAt": "2026-12-02T11:30:00Z"
        }
      }
    },
    "transportJobsByTransporter": {
      "uid_transporter_001": {
        "trn_001": {
          "orderId": "ord_001",
          "transportStatus": "assigned",
          "pickupDistrict": "Ludhiana",
          "dropDistrict": "Karnal",
          "scheduledPickupAt": "2026-12-05T04:30:00Z"
        }
      }
    },
    "transportJobsByOrder": {
      "ord_001": {
        "trn_001": true
      }
    },
    "paymentsByOrder": {
      "ord_001": {
        "pay_001": {
          "paymentStatus": "pending_verification",
          "amountPaise": 7260000,
          "updatedAt": "2026-12-02T15:00:00Z"
        }
      }
    },
    "farmsByFarmer": {
      "uid_farmer_001": {
        "frm_001": true
      }
    },
    "verificationsByOwner": {
      "uid_farmer_001": {
        "ver_001": true,
        "ver_004": true
      }
    },
    "marketPricesByCropMarketDate": {
      "crop_wheat": {
        "mnd_pb_khanna": {
          "2026-12-02": {
            "prc_001": {
              "stateCode": "PB",
              "yearMonth": "2026-12",
              "minPricePaise": 238000,
              "maxPricePaise": 248000,
              "modalPricePaise": 243500,
              "unitCode": "QTL",
              "sourceCode": "AGMARKNET_API",
              "verificationStatus": "verified"
            }
          }
        }
      }
    }
  },

  "idempotencyKeys": {
    "offer_create": {
      "idem_off_buyer001_lst001_v1": {
        "status": "completed",
        "resourceType": "offer",
        "resourceId": "off_001",
        "actorUid": "uid_buyer_001",
        "createdAt": "2026-12-02T09:15:00Z",
        "expiresAt": "2026-12-09T09:15:00Z"
      }
    },
    "offer_accept": {
      "idem_accept_off001_v1": {
        "status": "completed",
        "resourceType": "order",
        "resourceId": "ord_001",
        "actorUid": "uid_farmer_001",
        "createdAt": "2026-12-02T11:30:00Z",
        "expiresAt": "2026-12-09T11:30:00Z"
      }
    }
  }
}
```
