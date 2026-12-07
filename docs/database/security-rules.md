# Firebase RTDB Security Rules (`security-rules.md`)

## 1. Security Model Overview (Zero-Trust Client + Trusted Django Layer)

In our Modular Monolith architecture:
1. **Default Deny Everything:** At the root of the RTDB rules, `.read` and `.write` are `false`. Any path not explicitly opened is inaccessible to client SDKs.
2. **All Privileged Writes Go Through Django:** The **Firebase Admin SDK** running on the Django backend authenticates using a Google Service Account, which bypasses client RTDB security rules. By setting `".write": false` on all business-critical nodes (`users`, `listings`, `offers`, `orders`, `transportJobs`, `paymentRecords`, `marketPrices`, `auditEvents`, `verificationRecords`, `indexes`, `idempotencyKeys`), we guarantee that **no user can forge prices, bypass offer acceptance transactions, fake payment statuses, or modify another user's records** from a browser or mobile client.
3. **Scoped Client Reads (Real-Time UI Support):** Authenticated users can only read public catalogues (`/crops`, `/mandis`, `/marketPrices`, `/publicProfiles`) or records they directly own/participate in (for example, their own `/users/{uid}`, `/notifications/{uid}`, `/offers/{offerId}` where they are buyer or farmer, or `/transportJobs/{jobId}` where they are the assigned transporter).
4. **Role-Based Custom Claims:** When Django mints Firebase custom tokens or sets user claims via `auth.set_custom_user_claims(uid, {"role": ..., "orgId": ...})`, RTDB rules can inspect `auth.token.role` directly.

---

## 2. Role Access Matrix

| RTDB Path | Farmer | Buyer | FPO Lead | Transporter | Admin (Client) | Django (Admin SDK) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `/users/{uid}` | Read own only | Read own only | Read own only | Read own only | Read any | Full Read/Write |
| `/publicProfiles/{uid}` | Read any | Read any | Read any | Read any | Read any | Full Read/Write |
| `/farmerProfiles/{uid}` | Read own only | **Denied** | Read own only | **Denied** | Read any | Full Read/Write |
| `/buyerProfiles/{uid}` | **Denied** | Read own only | **Denied** | **Denied** | Read any | Full Read/Write |
| `/farms/{farmId}` | Read own only | **Denied** | Read org farms (via Django) | **Denied** | Read any | Full Read/Write |
| `/organisations/{orgId}` | Read (auth) | Read (auth) | Read (auth) | Read (auth) | Read any | Full Read/Write |
| `/organisationMembers/{orgId}/{uid}` | Read own membership | **Denied** | Read org members | **Denied** | Read any | Full Read/Write |
| `/crops`, `/cropVarieties`, `/units`, `/qualityGrades`, `/mandis`, `/priceSources` | Read (auth) | Read (auth) | Read (auth) | Read (auth) | Read any | Full Read/Write |
| `/marketPrices/{stateCode}/{yearMonth}/{priceId}` | Read (auth) | Read (auth) | Read (auth) | Read (auth) | Read any | Full Read/Write |
| `/listings/{listingId}` | Read active / own | Read active | Read active / org | **Denied** | Read any | Full Read/Write |
| `/offers/{offerId}` & `/offerVersions/{offerId}` | Read if `farmerUid == auth.uid` | Read if `buyerUid == auth.uid` | Via Django | **Denied** | Read any | Full Read/Write |
| `/orders/{orderId}` & `/orderEvents/{orderId}` | Read if `farmerUid == auth.uid` | Read if `buyerUid == auth.uid` | Via Django | **Denied** | Read any | Full Read/Write |
| `/transportJobs/{jobId}` | Read if `farmerUid == auth.uid` | Read if `buyerUid == auth.uid` | Via Django | Read **assigned only** (`transporterUid == auth.uid`) | Read any | Full Read/Write |
| `/paymentRecords/{paymentId}` | Read if `payeeUid == auth.uid` | Read if `payerUid == auth.uid` | **Denied** | **Denied** | Read any | Full Read/Write |
| `/notifications/{uid}` | Read own only | Read own only | Read own only | Read own only | Read own only | Full Read/Write |
| `/verificationRecords/{id}` | Read own (`ownerUid`) | Read own (`ownerUid`) | Read own (`ownerUid`) | Read own (`ownerUid`) | Read any | Full Read/Write |
| `/auditEvents` & `/idempotencyKeys` | **Denied** | **Denied** | **Denied** | **Denied** | **Denied** (via Django API only) | Full Read/Write |

> **Why Buyers Cannot Read `/farmerProfiles`, `/users/{farmerUid}`, or `/farms`:** This prevents buyers from harvesting farmers' private phone numbers, bank/UPI payout accounts, Aadhaar references, or exact farm coordinates before an order is confirmed. Buyers only see `/publicProfiles/{farmerUid}` and coarse `pickupLocationSummary` on `/listings`.

---

## 3. Complete `database.rules.json`

```json
{
  "rules": {
    ".read": false,
    ".write": false,

    "users": {
      "$uid": {
        ".read": "auth != null && (auth.uid === $uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "publicProfiles": {
      "$uid": {
        ".read": "auth != null",
        ".write": false
      }
    },

    "farmerProfiles": {
      "$uid": {
        ".read": "auth != null && (auth.uid === $uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "buyerProfiles": {
      "$uid": {
        ".read": "auth != null && (auth.uid === $uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "organisations": {
      "$orgId": {
        ".read": "auth != null",
        ".write": false
      }
    },

    "organisationMembers": {
      "$orgId": {
        ".read": "auth != null && (auth.token.role === 'admin' || root.child('organisations').child($orgId).child('leadAdminUid').val() === auth.uid)",
        "$uid": {
          ".read": "auth != null && (auth.uid === $uid || auth.token.role === 'admin' || root.child('organisations').child($orgId).child('leadAdminUid').val() === auth.uid)",
          ".write": false
        }
      }
    },

    "farms": {
      "$farmId": {
        ".read": "auth != null && (data.child('farmerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "crops": {
      ".read": "auth != null",
      ".write": false
    },

    "cropVarieties": {
      ".read": "auth != null",
      ".write": false
    },

    "units": {
      ".read": "auth != null",
      ".write": false
    },

    "qualityGrades": {
      ".read": "auth != null",
      ".write": false
    },

    "mandis": {
      ".read": "auth != null",
      ".write": false
    },

    "priceSources": {
      ".read": "auth != null",
      ".write": false
    },

    "marketPrices": {
      "$stateCode": {
        "$yearMonth": {
          ".read": "auth != null",
          ".write": false,
          ".indexOn": ["cropId", "mandiId", "observedDate", "verificationStatus"]
        }
      }
    },

    "listings": {
      ".indexOn": ["farmerUid", "cropId", "cropStatusKey", "districtStatusKey", "listingStatus", "createdAt"],
      "$listingId": {
        ".read": "auth != null && (data.child('listingStatus').val() === 'active' || data.child('listingStatus').val() === 'partially_sold' || data.child('farmerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "offers": {
      ".indexOn": ["listingId", "buyerUid", "farmerUid", "offerStatus", "createdAt"],
      "$offerId": {
        ".read": "auth != null && (data.child('buyerUid').val() === auth.uid || data.child('farmerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "offerVersions": {
      "$offerId": {
        ".read": "auth != null && (root.child('offers').child($offerId).child('buyerUid').val() === auth.uid || root.child('offers').child($offerId).child('farmerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "orders": {
      ".indexOn": ["farmerUid", "buyerUid", "orderStatus", "paymentStatus", "createdAt"],
      "$orderId": {
        ".read": "auth != null && (data.child('farmerUid').val() === auth.uid || data.child('buyerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "orderEvents": {
      "$orderId": {
        ".read": "auth != null && (root.child('orders').child($orderId).child('farmerUid').val() === auth.uid || root.child('orders').child($orderId).child('buyerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "transportJobs": {
      ".indexOn": ["orderId", "transporterUid", "transportStatus", "scheduledPickupAt"],
      "$jobId": {
        ".read": "auth != null && (data.child('transporterUid').val() === auth.uid || data.child('farmerUid').val() === auth.uid || data.child('buyerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "paymentRecords": {
      ".indexOn": ["orderId", "payerUid", "payeeUid", "paymentStatus"],
      "$paymentId": {
        ".read": "auth != null && (data.child('payerUid').val() === auth.uid || data.child('payeeUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "notifications": {
      "$recipientUid": {
        ".read": "auth != null && auth.uid === $recipientUid",
        ".write": false
      }
    },

    "verificationRecords": {
      "$verificationId": {
        ".read": "auth != null && (data.child('ownerUid').val() === auth.uid || auth.token.role === 'admin')",
        ".write": false
      }
    },

    "auditEvents": {
      ".read": false,
      ".write": false
    },

    "idempotencyKeys": {
      ".read": false,
      ".write": false
    },

    "indexes": {
      "listingsByFarmer": {
        "$farmerUid": {
          ".read": "auth != null && (auth.uid === $farmerUid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "listingsByOrg": {
        "$orgId": {
          ".read": "auth != null && (auth.token.role === 'admin' || root.child('organisations').child($orgId).child('leadAdminUid').val() === auth.uid)",
          ".write": false
        }
      },
      "listingsByCrop": {
        "$cropId": {
          ".read": "auth != null",
          ".write": false,
          ".indexOn": ["listingStatus", "createdAt", "askingPricePerUnitPaise"]
        }
      },
      "listingsByDistrict": {
        "$districtKey": {
          ".read": "auth != null",
          ".write": false,
          ".indexOn": ["listingStatus", "createdAt"]
        }
      },
      "offersByListing": {
        "$listingId": {
          ".read": "auth != null && (root.child('listings').child($listingId).child('farmerUid').val() === auth.uid || auth.token.role === 'admin')",
          ".write": false,
          ".indexOn": ["offerStatus", "offeredPricePerUnitPaise", "updatedAt"]
        }
      },
      "offersByBuyer": {
        "$buyerUid": {
          ".read": "auth != null && (auth.uid === $buyerUid || auth.token.role === 'admin')",
          ".write": false,
          ".indexOn": ["offerStatus", "updatedAt"]
        }
      },
      "offersByFarmer": {
        "$farmerUid": {
          ".read": "auth != null && (auth.uid === $farmerUid || auth.token.role === 'admin')",
          ".write": false,
          ".indexOn": ["offerStatus", "updatedAt"]
        }
      },
      "ordersByFarmer": {
        "$farmerUid": {
          ".read": "auth != null && (auth.uid === $farmerUid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "ordersByBuyer": {
        "$buyerUid": {
          ".read": "auth != null && (auth.uid === $buyerUid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "transportJobsByTransporter": {
        "$transporterUid": {
          ".read": "auth != null && (auth.uid === $transporterUid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "transportJobsByOrder": {
        "$orderId": {
          ".read": "auth != null && (root.child('orders').child($orderId).child('farmerUid').val() === auth.uid || root.child('orders').child($orderId).child('buyerUid').val() === auth.uid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "paymentsByOrder": {
        "$orderId": {
          ".read": "auth != null && (root.child('orders').child($orderId).child('farmerUid').val() === auth.uid || root.child('orders').child($orderId).child('buyerUid').val() === auth.uid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "farmsByFarmer": {
        "$farmerUid": {
          ".read": "auth != null && (auth.uid === $farmerUid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "verificationsByOwner": {
        "$ownerUid": {
          ".read": "auth != null && (auth.uid === $ownerUid || auth.token.role === 'admin')",
          ".write": false
        }
      },
      "marketPricesByCropMarketDate": {
        "$cropId": {
          "$mandiId": {
            ".read": "auth != null",
            ".write": false
          }
        }
      }
    }
  }
}
```

---

## 4. Key Rules Explained for Viva Defense

1. **Why is `".write": false` set everywhere?**
   Because our Django REST API validates business rules (e.g., checking that a buyer cannot submit an offer for more than `availableQuantity`, or that a farmer cannot accept an already-rejected offer) before writing via the Firebase Admin SDK.
2. **Why can't a transporter read all transport jobs?**
   `/transportJobs/$jobId` checks `data.child('transporterUid').val() === auth.uid`. A transporter can neither browse other transporters' jobs nor read `/orders` directly.
3. **Why are `/auditEvents` and `/idempotencyKeys` `".read": false`?**
   They contain internal system traces, IP hashes, and request deduplication tokens. Only Django (via Admin SDK) reads/writes them, and admins inspect audit logs through a protected Django admin API endpoint.
