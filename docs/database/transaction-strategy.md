# Transaction & Concurrency Strategy (`transaction-strategy.md`)

In a multi-user marketplace, two requests can arrive at the exact same millisecond—for example, a farmer tapping "Accept" twice due to slow mobile internet, or two offers trying to claim the last 30 quintals of a 50-quintal wheat listing.

Because Firebase RTDB has no SQL row locks (`SELECT ... FOR UPDATE`), we prevent race conditions and duplicate orders using **three core mechanisms**:

1. **Idempotency Keys (`/idempotencyKeys`)** — prevents duplicate offers, duplicate orders, and double payments from network retries.
2. **RTDB Optimistic Transactions (`ref.transaction()`)** — safely reserves listing quantity and transitions single-node states without overselling.
3. **Atomic Multi-Path Updates (`db.reference("/").update()`)** — updates primary records, secondary indexes, events, and notifications together as one indivisible batch.

---

## 1. Scenario A: Preventing Duplicate Orders (Idempotency Keys)

### The Problem
Suppose a farmer clicks **"Accept Offer"** on a poor rural 4G connection. The client sends `POST /api/offers/off_001/accept/` with header `Idempotency-Key: idem_accept_off001_v1`, but times out before receiving the HTTP 200 response. The app retries the exact same request. Without idempotency, Django might try to create **two orders** for one offer.

### The Solution
Every state-changing endpoint (`offer_create`, `offer_accept`, `payment_create`) requires a client-generated `idempotencyKey`.

Before running business logic, Django executes an **RTDB transaction** on `/idempotencyKeys/{scope}/{idempotencyKey}`:

```python
def claim_idempotency_key(scope: str, key: str, actor_uid: str, now_iso: str, expires_iso: str):
    ref = db.reference(f"/idempotencyKeys/{scope}/{key}")

    def _claim(current):
        if current is not None:
            # Key already exists: abort transaction so we do not overwrite it
            return current
        return {
            "status": "in_progress",
            "actorUid": actor_uid,
            "resourceType": None,
            "resourceId": None,
            "createdAt": now_iso,
            "expiresAt": expires_iso,
        }

    result = ref.transaction(_claim)
    # If result already had status == "completed", return the existing resourceId immediately!
    # If result had status == "in_progress" from another concurrent thread, return HTTP 409 Conflict.
```

- **First request:** Atomically claims `status: "in_progress"`.
- **Retry while running:** Sees `status: "in_progress"` → returns `409 Conflict (Request in progress)`.
- **Retry after completion:** Sees `status: "completed"` and `"resourceId": "ord_001"` → returns the **already-created order `ord_001`** safely without creating a duplicate!

---

## 2. Scenario B: Two Buyers Claiming Remaining Quantity Simultaneously

### The Problem
Listing `lst_001` has `availableQuantity = 40` quintals.
- Buyer A submitted Offer 1 for `30` quintals.
- Buyer B submitted Offer 2 for `25` quintals.
If the farmer (or two FPO managers managing the same FPO listing) clicks Accept on both offers at the exact same moment:
- Naive code reads `40 >= 30` and `40 >= 25`, and writes `availableQuantity = 10` and `15`—**overselling 55 quintals from a 40-quintal lot!**

### The Solution: RTDB `transaction()` on `/listings/{listingId}`

RTDB `transaction()` works via **Compare-And-Swap (optimistic locking)**:
1. Firebase reads the current listing value.
2. Your Python callback computes the new state (`availableQuantity - requestedQty`).
3. Firebase sends the new value along with a hash of the old value.
4. If another request modified `/listings/lst_001` in the meantime, Firebase **automatically rejects and re-runs** the callback with the fresh `availableQuantity`!

```python
def reserve_listing_quantity(listing_id: str, qty_to_reserve: int, now_iso: str):
    listing_ref = db.reference(f"/listings/{listing_id}")

    def _reserve(current):
        if current is None:
            raise ValueError("Listing not found")

        if current.get("listingStatus") not in ("active", "partially_sold"):
            raise ValueError("Listing is no longer open for orders")

        available = current.get("availableQuantity", 0)
        if available < qty_to_reserve:
            # Insufficient stock: abort cleanly without modifying database
            raise ValueError(f"Insufficient quantity: {available} available, {qty_to_reserve} requested")

        new_available = available - qty_to_reserve
        new_reserved = current.get("reservedQuantity", 0) + qty_to_reserve
        new_status = "sold" if new_available == 0 else "partially_sold"

        current["availableQuantity"] = new_available
        current["reservedQuantity"] = new_reserved
        current["listingStatus"] = new_status
        current["cropStatusKey"] = f"{current['cropId']}#{new_status}"
        current["districtStatusKey"] = f"{current['stateCode']}_{current['districtSlug']}#{new_status}"
        current["updatedAt"] = now_iso
        return current

    return listing_ref.transaction(_reserve)
```

In the race above:
- Offer 1's transaction commits first: `availableQuantity` drops from `40` → `10`, `listingStatus` becomes `"partially_reserved"`.
- Offer 2's transaction retries against `availableQuantity = 10`, sees `10 < 25`, raises `ValueError("Insufficient quantity")`, and fails cleanly with HTTP `409 Conflict`!

---

## 3. Scenario C: Accepting an Offer (End-to-End Safe Sequence)

Accepting an offer touches multiple nodes (`listings`, `offers`, `offerVersions`, `orders`, `orderEvents`, `notifications`, `auditEvents`, `indexes`, `idempotencyKeys`). Here is the safe step-by-step sequence Django follows:

```text
Step 1: Claim idempotencyKey ("in_progress") via transaction()
   │
Step 2: Lock & validate Offer status ("pending" or "countered") via transaction()
   │    -> Atomically transitions offerStatus to "accepting" (or checks it's not already accepted)
   │    -> Ensures two clicks cannot accept the same offer twice
   │
Step 3: Reserve Listing quantity via transaction() on /listings/{listingId}
   │    -> If insufficient quantity, COMPENSATE Step 2 (revert offerStatus to "pending"
   │       and release idempotencyKey) and return HTTP 409!
   │
Step 4: Build immutable Order + Snapshot + Multi-Path Atomic Update
   │    -> db.reference("/").update(multi_path_updates) writes:
   │       - /offers/{offerId} -> offerStatus = "accepted", acceptedOrderId = orderId
   │       - /offerVersions/{offerId}/v{n} -> action = "accepted"
   │       - /orders/{orderId} -> full order + immutable acceptedOfferSnapshot
   │       - /orderEvents/{orderId}/{eventId} -> "order_created"
   │       - /indexes/listingsByFarmer, listingsByCrop, listingsByDistrict -> updated quantity & status
   │       - /indexes/offersByListing, offersByBuyer, offersByFarmer -> offerStatus = "accepted"
   │       - /indexes/ordersByFarmer, ordersByBuyer -> new order summary
   │       - /notifications/{buyerUid}/{ntfId} -> offer accepted alert
   │       - /auditEvents/{yearMonth}/{audId} -> audit log
   │       - /idempotencyKeys/offer_accept/{key} -> status = "completed", resourceId = orderId
```

### Why Step 2 + Step 3 Work Together
- Step 2 prevents the **same offer** from being accepted twice simultaneously.
- Step 3 prevents **different offers** on the same listing from overselling `availableQuantity`.
- Step 4 uses RTDB's **atomic multi-path `update()`** so the order, order event, index summaries, and notification either **all succeed together or all fail together**.

---

## 4. Scenario D: Updating Order, Transport & Payment Records Safely

Once an order exists, updates follow **strict finite state machines** validated in Django before writing:

### Order Status Transitions
```text
confirmed -> transport_assigned -> in_transit -> delivered -> completed
    │               │
    └───────────────┴──> cancelled (releases reservedQuantity back to listing if pre-dispatch)
```

### Safe Update Pattern (Pre-Condition Check + Multi-Path Update)
1. **Verify Current State Inside Transaction (When State Matters):**
   For example, when marking an order `"cancelled"` and returning `quantity` back to `/listings/{listingId}`:
   - Run `transaction()` on `/orders/{orderId}` to verify `orderStatus in ("confirmed", "transport_assigned")` and transition it to `"cancelled"`.
   - Only if that transaction succeeded, run `transaction()` on `/listings/{listingId}` to add `order.quantity` back to `availableQuantity` and subtract from `reservedQuantity`.
2. **Append-Only History:**
   Never overwrite old events. Every status change appends a new key to `/orderEvents/{orderId}/{eventId}` and `/auditEvents/{yearMonth}/{eventId}` in the same `update()` call.
3. **Payment Status Sync:**
   When a payment record in `/paymentRecords/{paymentId}` moves to `"settled"`, Django atomically updates:
   - `/paymentRecords/{paymentId}/paymentStatus = "settled"`
   - `/orders/{orderId}/paymentStatus = "paid"` (or `"partially_paid"` if partial)
   - `/indexes/ordersByFarmer/{farmerUid}/{orderId}/paymentStatus`
   - `/indexes/ordersByBuyer/{buyerUid}/{orderId}/paymentStatus`
   - `/indexes/paymentsByOrder/{orderId}/{paymentId}/paymentStatus`
   - `/orderEvents/{orderId}/{eventId}`
   - `/notifications/{farmerUid}/{notificationId}`

---

## 5. Rules for Writing Bug-Free RTDB Transactions

1. **Keep Transaction Callbacks Pure:** Never call external HTTP APIs or write to other paths *inside* a `transaction()` callback—Firebase may run the callback 2–3 times during contention.
2. **Always Check `current is None`:** RTDB often invokes a transaction callback with `None` first using cached/local state before re-running with the server value. Handle `None` gracefully.
3. **Never Trust Client Totals:** Django always recomputes `totalOfferAmountPaise = offeredQuantity * offeredPricePerUnitPaise` server-side using integer arithmetic.
