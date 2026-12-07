# Indexing & Query Strategy (`indexing-strategy.md`)

## 1. How Firebase RTDB Queries Work

Unlike SQL databases where the query planner can combine arbitrary `WHERE`, `AND`, `OR`, and `JOIN` clauses, Firebase Realtime Database (RTDB) has two strict constraints:

1. **Single-Property Sorting Only:** Each RTDB query can sort/filter by **only one** child property (`orderByChild("fieldName")`) or by key (`orderByKey()`). You cannot natively run `WHERE cropId = 'crop_wheat' AND listingStatus = 'active'` unless you combine them or use a dedicated index path.
2. **Whole-Subtree Downloads Without Indexes:** Without `.indexOn` rules or narrow index paths, RTDB either rejects the query (with `"Index not defined"`) or downloads an entire node to filter in memory—which is slow and expensive.

To make every screen fast and scalable, we combine **two complementary RTDB techniques**:

- **Technique A — `.indexOn` Rules + Composite Keys:** Used on primary nodes when a single-field or two-field equality filter (like `"crop_wheat#active"`) is enough.
- **Technique B — Shallow Fan-Out Index Nodes (`/indexes/...`):** Dedicated lookup dictionaries maintained atomically by Django during writes, storing just enough summary data to render dashboard lists in **one read**.

---

## 2. What Is Denormalisation and Why Is It Useful Here?

**Denormalisation** means intentionally storing a small copy of read-heavy fields (for example, `cropName`, `askingPricePerUnitPaise`, `listingStatus`) inside a secondary index or child node instead of looking up the master node every time.

**Why it helps in our Farmer-to-Market platform:**
- **Eliminates N+1 Reads:** If a buyer opens the Wheat listings page and sees 25 listings, fetching each listing's crop name and farmer district separately would take 50+ extra requests. With denormalised fields inside `/indexes/listingsByCrop/crop_wheat`, Django renders the entire feed from **one** RTDB read.
- **Keeps Sensitive Data Out of Feeds:** Because `/indexes/listingsByDistrict/...` only copies safe display fields (never phone numbers or bank details), buyer discovery feeds stay fast and privacy-safe.
- **Atomic Consistency via Multi-Path `update()`:** Whenever Django creates or updates a listing, offer, or order, it writes the primary record and all matching `/indexes/...` entries in **one single `db.reference("/").update(payload)` call**—so indexes never go out of sync.

---

## 3. Required Query Indexes & Paths

### A. Listings by Farmer
- **Use Case:** Farmer dashboard ("My Produce Listings", sorted or filtered by status).
- **Primary Index Path:** `/indexes/listingsByFarmer/{farmerUid}/{listingId}`
- **Stored Summary Fields:** `listingStatus`, `cropName`, `availableQuantity`, `unitCode`, `askingPricePerUnitPaise`, `updatedAt`.
- **Backup `.indexOn` on `/listings`:** `"farmerUid"`
- **How Django Queries It:**
  ```python
  ref = db.reference(f"/indexes/listingsByFarmer/{farmer_uid}")
  my_listings = ref.order_by_child("updatedAt").get()
  ```

### B. Active Listings by Crop
- **Use Case:** Buyer browses all currently available `"Wheat"` or `"Basmati Paddy"` listings across Punjab & Haryana.
- **Index Path:** `/indexes/listingsByCrop/{cropId}/{listingId}`
- **Primary Node Composite Key:** `cropStatusKey = "{cropId}#{listingStatus}"` (e.g., `"crop_wheat#active"`) indexed via `.indexOn: ["cropStatusKey"]` on `/listings`.
- **How Django Queries It:**
  - *Option 1 (Fast Feed Card Read):* Read `/indexes/listingsByCrop/{crop_id}` ordered by `listingStatus == "active"` (with `.indexOn: ["listingStatus", "createdAt"]` on `/indexes/listingsByCrop/{cropId}`).
  - *Option 2 (Full Listing Objects):*
    ```python
    active_wheat = (
        db.reference("/listings")
        .order_by_child("cropStatusKey")
        .equal_to("crop_wheat#active")
        .get()
    )
    ```
  - *Note on `partially_reserved`:* Listings with remaining stock (`availableQuantity > 0`) use `listingStatus: "active"` or `"partially_reserved"`. When querying discovery feeds on `/indexes/listingsByCrop/{cropId}`, we filter `availableQuantity > 0` or query `orderByChild("availableQuantity").start_at(1)`! Even better, storing `"isDiscoverable": true` (true whenever status is `active` or `partially_reserved` and `availableQuantity > 0`) on the index entry lets `.equal_to(True)` fetch all purchasable listings in one query! Let's support `cropStatusKey` for strict `active` and `isDiscoverable` on the index node.

### C. Active Listings by District
- **Use Case:** Buyer or FPO searches for produce near `"Ludhiana, Punjab"` or `"Karnal, Haryana"`.
- **Index Path:** `/indexes/listingsByDistrict/{stateCode}_{districtSlug}/{listingId}` (e.g., `/indexes/listingsByDistrict/PB_ludhiana`)
- **Primary Node Composite Key:** `districtStatusKey = "{stateCode}_{districtSlug}#{listingStatus}"` (e.g., `"PB_ludhiana#active"`).
- **How Django Queries It:**
  ```python
  ludhiana_listings = (
      db.reference("/indexes/listingsByDistrict/PB_ludhiana")
      .order_by_child("listingStatus")
      .equal_to("active")
      .get()
  )
  ```

### D. Offers by Listing
- **Use Case:** Farmer opens listing `lst_001` to compare all buyer offers side by side.
- **Index Path:** `/indexes/offersByListing/{listingId}/{offerId}`
- **Stored Summary Fields:** `buyerUid`, `offerStatus`, `offeredQuantity`, `offeredPricePerUnitPaise`, `updatedAt`.
- **Backup `.indexOn` on `/offers`:** `"listingId"`
- **How Django Queries It:**
  ```python
  offers_on_listing = (
      db.reference(f"/indexes/offersByListing/{listing_id}")
      .order_by_child("offeredPricePerUnitPaise")
      .get()
  )
  ```

### E. Offers by Buyer
- **Use Case:** Buyer views all offers they submitted across different farms and tracks `pending` / `countered` / `accepted` status.
- **Index Path:** `/indexes/offersByBuyer/{buyerUid}/{offerId}`
- **Stored Summary Fields:** `listingId`, `farmerUid`, `offerStatus`, `offeredPricePerUnitPaise`, `updatedAt`.
- **Backup `.indexOn` on `/offers`:** `"buyerUid"`

### F. Offers by Farmer
- **Use Case:** Farmer's "Incoming Offers Inbox" across all their active listings without loading every listing first.
- **Index Path:** `/indexes/offersByFarmer/{farmerUid}/{offerId}`
- **Stored Summary Fields:** `listingId`, `buyerUid`, `offerStatus`, `offeredPricePerUnitPaise`, `updatedAt`.
- **Backup `.indexOn` on `/offers`:** `"farmerUid"`

### G. Orders by Farmer
- **Use Case:** Farmer views confirmed, in-transit, and completed orders and their payment status.
- **Index Path:** `/indexes/ordersByFarmer/{farmerUid}/{orderId}`
- **Stored Summary Fields:** `orderStatus`, `paymentStatus`, `buyerUid`, `totalOrderAmountPaise`, `createdAt`.
- **Backup `.indexOn` on `/orders`:** `"farmerUid"`

### H. Orders by Buyer
- **Use Case:** Buyer views purchases, delivery status, and payment receipts.
- **Index Path:** `/indexes/ordersByBuyer/{buyerUid}/{orderId}`
- **Stored Summary Fields:** `orderStatus`, `paymentStatus`, `farmerUid`, `totalOrderAmountPaise`, `createdAt`.
- **Backup `.indexOn` on `/orders`:** `"buyerUid"`

### I. Market Prices by Crop, Market, and Date
- **Use Case:** Show a 30-day mandi price trend chart for `"Wheat"` at `"Khanna Grain Market"` (`mnd_pb_khanna`) or look up today's modal price when a farmer creates a listing.
- **Primary Storage Partition:** `/marketPrices/{stateCode}/{yearMonth}/{priceId}` (prevents one giant node over multiple years).
- **Index Path:** `/indexes/marketPricesByCropMarketDate/{cropId}/{mandiId}/{observedDate}/{priceId}`
- **Stored Summary Fields:** `stateCode`, `yearMonth`, `minPricePaise`, `maxPricePaise`, `modalPricePaise`, `unitCode`, `sourceCode`, `verificationStatus`.
- **Why This Path Design Is Fast:**
  Because `{observedDate}` (`"YYYY-MM-DD"`) is the child key under `{cropId}/{mandiId}`, RTDB automatically sorts dates **lexicographically by key**! Django can fetch a 7-day or 30-day price range using `orderByKey().start_at("2026-11-01").end_at("2026-12-03")`:
  ```python
  trend = (
      db.reference(f"/indexes/marketPricesByCropMarketDate/{crop_id}/{mandi_id}")
      .order_by_key()
      .start_at("2026-11-01")
      .end_at("2026-12-03")
      .get()
  )
  ```

### J. Supporting Operational Indexes

| Index Path | Purpose |
| :--- | :--- |
| `/indexes/listingsByOrg/{orgId}/{listingId}` | Lets an authorised FPO operator view all produce listings created under their FPO. |
| `/indexes/transportJobsByTransporter/{transporterUid}/{jobId}` | Lets a transporter view only their assigned pickup/delivery jobs. |
| `/indexes/transportJobsByOrder/{orderId}/{jobId}` | Links an order directly to its transport job(s). |
| `/indexes/paymentsByOrder/{orderId}/{paymentId}` | Lists all payment attempts/settlements for an order. |
| `/indexes/farmsByFarmer/{farmerUid}/{farmId}` | Lists all farms registered by a farmer. |
| `/indexes/verificationsByOwner/{ownerUid}/{verificationId}` | Lists KYC/FPO/farm verification submissions for a user. |

---

## 4. `.indexOn` Configuration Snippet (For `database.rules.json`)

In addition to `/indexes/...` paths, we declare `.indexOn` on primary and partitioned nodes so direct queries never trigger full-node downloads:

```json
{
  "listings": {
    ".indexOn": ["farmerUid", "cropId", "cropStatusKey", "districtStatusKey", "listingStatus", "createdAt"]
  },
  "offers": {
    ".indexOn": ["listingId", "buyerUid", "farmerUid", "offerStatus", "createdAt"]
  },
  "orders": {
    ".indexOn": ["farmerUid", "buyerUid", "orderStatus", "paymentStatus", "createdAt"]
  },
  "transportJobs": {
    ".indexOn": ["orderId", "transporterUid", "transportStatus", "scheduledPickupAt"]
  },
  "paymentRecords": {
    ".indexOn": ["orderId", "payerUid", "payeeUid", "paymentStatus"]
  },
  "marketPrices": {
    "$stateCode": {
      "$yearMonth": {
        ".indexOn": ["cropId", "mandiId", "observedDate", "verificationStatus"]
      }
    }
  },
  "indexes": {
    "listingsByCrop": {
      "$cropId": { ".indexOn": ["listingStatus", "createdAt", "askingPricePerUnitPaise"] }
    },
    "listingsByDistrict": {
      "$districtKey": { ".indexOn": ["listingStatus", "createdAt"] }
    },
    "offersByListing": {
      "$listingId": { ".indexOn": ["offerStatus", "offeredPricePerUnitPaise", "updatedAt"] }
    },
    "offersByFarmer": {
      "$farmerUid": { ".indexOn": ["offerStatus", "updatedAt"] }
    },
    "offersByBuyer": {
      "$buyerUid": { ".indexOn": ["offerStatus", "updatedAt"] }
    }
  }
}
```
