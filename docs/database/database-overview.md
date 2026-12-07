# Database Overview: Farmer-to-Market Digital Platform

> **Architecture Decision:** Firebase Realtime Database (RTDB) is the **sole application database** for this project. Django and Django REST Framework (DRF) act as the trusted API, validation, authentication, and business-logic layer using the **Firebase Admin SDK**. **Zero Django ORM models are created for application data**, and no SQL database (SQLite, PostgreSQL, MySQL) or Cloud Firestore is used.

---

## 1. Why Firebase Realtime Database (RTDB) Is Used

Our platform connects farmers, FPOs (Farmer Producer Organisations), buyers, transporters, and administrators across **Punjab** and **Haryana**, alongside live/imported mandi (agricultural market) price discovery.

Firebase Realtime Database fits this capstone project for five practical reasons:

1. **Real-Time State Updates Without Extra Infrastructure:**
   When a buyer submits an offer, a farmer accepts it, or a transporter updates delivery status, Firebase RTDB supports real-time listeners on authorized paths without setting up WebSockets, Redis Pub/Sub, or Celery notification brokers separately.
2. **Flexible JSON Document Tree for Evolving Capstone Requirements:**
   Agricultural workflows involve varied attributes (crop varieties, quality grade parameters, mandi price metadata, immutable order snapshots). JSON nodes let us evolve fields cleanly using a `schemaVersion` field without running SQL `ALTER TABLE` migrations.
3. **Single Unified Platform with Firebase Authentication:**
   Users sign in via Firebase Authentication (including **custom tokens** minted by Django when needed). Every user has a stable Firebase **UID**, which directly anchors ownership and security rules inside RTDB.
4. **Atomic Multi-Path Updates & Optimistic Transactions:**
   RTDB provides `update()` for atomic multi-path writes (updating a primary record and its secondary indexes in one operation) and `transaction()` for race-condition-safe quantity reservation when two buyers bid on the same listing simultaneously.
5. **Zero-Cost / Low-Ops Cloud Hosting for a Student Capstone:**
   Managed scaling, built-in TLS, automatic JSON export/backups, and visual inspection in the Firebase Console make development and viva demonstration straightforward.

---

## 2. Difference Between SQL Tables and Firebase RTDB JSON Paths

If you have previously worked with MySQL or PostgreSQL, think of Firebase RTDB as **one giant, shallow JSON tree** rather than rows and columns connected by `JOIN`s.

| Concept | Relational SQL Database (MySQL / PostgreSQL) | Firebase Realtime Database (RTDB) |
| :--- | :--- | :--- |
| **Data Structure** | Tables with fixed columns and rows | Hierarchical JSON tree of key-value objects |
| **Primary Key** | Auto-increment `id` or `UUID` column | JSON object key (e.g., `uid_farmer_001`, `lst_001`) |
| **Relationships** | Foreign keys + `JOIN` queries at read time | String ID references (`farmerUid`, `cropId`) + **denormalised summaries** |
| **Many-to-Many / Filtering** | `WHERE col1 = x AND col2 = y` | Shallow index nodes (e.g., `/indexes/listingsByCrop/...`) or composite index keys (`cropId#status`) |
| **Schema Enforcement** | Enforced by database table DDL (`NOT NULL`, `VARCHAR`) | Enforced by **Django DRF Serializers** + **RTDB Security Rules** |
| **Transactions** | `BEGIN ... COMMIT` row locks | Optimistic Compare-And-Swap (`ref.transaction()`) + atomic multi-path `ref.update()` |
| **Money & Precision** | `DECIMAL(12, 2)` | Integer **paise** (minor units, e.g. `245000` for ₹2,450.00) because JSON has no `DECIMAL` type |

### Why We Keep the JSON Tree Shallow

In Firebase RTDB, reading a parent node downloads **all of its children**.
- **Bad (Deep Nesting):** Putting `listings` inside `users/{uid}/listings` and `offers` inside `listings/{id}/offers` means fetching a user downloads all their listings and every offer ever placed on them.
- **Good (Shallow Flat Nodes):** We place `/users/{uid}`, `/listings/{listingId}`, `/offers/{offerId}`, and `/orders/{orderId}` as separate top-level nodes (maximum 2–3 levels deep), linked by IDs.

---

## 3. How Django Interacts with Firebase (Modular Monolith Pattern)

In a standard Django project, views talk to `models.py` (Django ORM), which runs SQL queries. **We do NOT use that pattern.**

Instead, our Modular Monolith uses a **Service + Repository Layer** backed by the **Firebase Admin SDK**:

```text
+------------------------------------------------------------------+
|                  Client (Web / Mobile App)                       |
|   - Authenticates with Firebase Auth (Custom Token / ID Token)   |
|   - Can listen to authorized public/user paths if needed         |
+-------------------------------+----------------------------------+
                                | HTTPS + Bearer <Firebase ID Token>
                                v
+------------------------------------------------------------------+
|               Django + Django REST Framework (DRF)               |
|                                                                  |
|  1. Authentication Middleware / DRF Auth Class                   |
|     - Calls firebase_admin.auth.verify_id_token(token)           |
|     - Mints custom tokens via auth.create_custom_token(uid)      |
|                                                                  |
|  2. DRF Serializers & Domain Validators                          |
|     - Validate types, paise integers, enums, state rules         |
|                                                                  |
|  3. Modular Monolith Services (listings, offers, orders, mandi)  |
|     - Enforce role permissions & workflow state machines         |
|     - Run RTDB transactions & multi-path atomic updates          |
|                                                                  |
|  4. RTDB Repository Layer (firebase_admin.db)                    |
|     - Reads/writes JSON paths via db.reference("/...")           |
+-------------------------------+----------------------------------+
                                | Admin SDK (Service Account, TLS)
                                v
+------------------------------------------------------------------+
|                 Firebase Realtime Database (RTDB)                |
|   - Stores all 24 entities + shallow /indexes + /idempotencyKeys |
|   - Security Rules block direct unauthorized client writes       |
+------------------------------------------------------------------+
```

### What About Django's Built-In Apps?

- **No application `models.py`:** Modules (`accounts`, `catalogue`, `listings`, `offers`, `orders`, `transport`, `payments`, `mandi`, `notifications`, `audit`) do **not** define `class Listing(models.Model)`.
- **Stateless DRF Authentication:** Because authentication uses Firebase ID Tokens and Custom Tokens verified per-request via `firebase_admin.auth`, we do not rely on Django session tables or Django's `auth_user` table.
- **Why Django + DRF is still valuable:** Django gives us clean modular app boundaries, DRF serializers for strict schema validation, custom DRF permission classes (`IsFarmer`, `IsBuyer`, `IsFPOAdmin`, `IsTransporter`, `IsPlatformAdmin`), throttling, OpenAPI documentation, and centralized business rules that client apps cannot bypass.

---

## 4. How the Application Stores and Retrieves Records

### Writing Records (Trusted Server-Side Pattern)

All business-critical writes (creating listings, submitting offers, accepting offers, creating orders, updating payments, recording audit logs) go through Django:

1. **Validate Input:** A DRF serializer validates every required field, converts currency to integer `paise`, verifies UTC timestamps, and checks explicit status enums.
2. **Generate IDs & Metadata:** Django generates a unique ID (e.g., prefixed ULID/UUID such as `lst_01J...` or Firebase push key), sets `schemaVersion: 1`, and records UTC `createdAt` / `updatedAt`.
3. **Atomic Multi-Path Update:** Django builds a dictionary of all paths that must change together—the primary record **plus** its secondary index entries and audit event—and commits them in a single `db.reference("/").update(updates)` call.
4. **Concurrency-Safe Mutations:** When accepting an offer or reserving listing quantity, Django runs `db.reference(f"/listings/{listingId}").transaction(...)` first (see [transaction-strategy.md](file:///C:/Users/yjati/.gemini/antigravity/scratch/farmer-to-market-platform/docs/database/transaction-strategy.md)).

### Reading Records (Two-Step Index Lookup Pattern)

Because RTDB does not have SQL `JOIN`s:

1. **Step 1 — Query the Index or Filtered Node:**
   For example, to list active Wheat listings in Punjab, Django reads `/indexes/listingsByCrop/crop_wheat` (or queries `/listings` with `orderByChild("cropStatusKey").equalTo("crop_wheat#active")`).
2. **Step 2 — Hydrate or Return Denormalised Card Data:**
   For list views (discovery feeds), the index entry itself stores lightweight display fields (`title`, `askingPricePerUnitPaise`, `unitCode`, `districtName`, `availableQuantity`) so the feed loads in **one** read. When the user opens the detail page, Django fetches `/listings/{listingId}`, `/publicProfiles/{farmerUid}`, and `/crops/{cropId}` in parallel.

### Privacy Separation

- **Public/Discoverable paths** (like `/publicProfiles/{uid}`, `/crops`, `/mandis`, `/marketPrices`) never contain phone numbers, bank details, Aadhaar/PAN references, or private farm addresses.
- **Private paths** (like `/users/{uid}`, `/farmerProfiles/{uid}`, `/buyerProfiles/{uid}`, `/paymentRecords/{paymentId}`, `/verificationRecords/{verificationId}`) are locked down in Firebase Security Rules and accessed only through authorized Django API endpoints (or strictly scoped self-reads where permitted).
