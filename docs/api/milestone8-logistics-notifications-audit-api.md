# Milestone 8 API Reference: Logistics, Notifications & Audit Logs

All endpoints below require Firebase authentication (`Bearer <idToken>` header or valid `ks_session` cookie). Privileged state updates and cross-node index writes happen server-side via Firebase Admin SDK `update_paths(...)`.

---

## 1. Transport Jobs & Logistics (`/api/logistics/`)

### `GET /api/logistics/transporters/`
- **Allowed roles:** `farmer`, `buyer`, `fpo_operator`, `admin`
- **Response (`200 OK`):** Active transporter summaries (`uid`, `fullName`, `districtName`, `stateCode`) for order assignment dropdowns.

### `POST /api/logistics/orders/<order_id>/assign/`
- **Allowed roles:** Order owner (`farmerUid`), order buyer (`buyerUid`), authorised `fpo_operator` for the order's `orgId`, or `admin`.
- **Order precondition:** `orderStatus` must be `confirmed` or `transport_assigned`.
- **Body:**
  ```json
  {
    "transporterUid": "uid_transporter_1",
    "vehicleNumber": "PB-10-GH-4421",
    "vehicleType": "truck_16t",
    "scheduledPickupAt": "2026-12-07T09:00:00Z",
    "freightFeePaise": 250000
  }
  ```
- **Atomic Side Effects:**
  - Creates `/transportJobs/{jobId}` (`transportStatus: "assigned"`)
  - Updates `/indexes/transportJobsByTransporter/{transporterUid}/{jobId}` and `/indexes/transportJobsByOrder/{orderId}/{jobId}`
  - Moves `/orders/{orderId}` (and farmer/buyer order indexes) to `transport_assigned`
  - Appends `/orderEvents/{orderId}/{eventId}`
  - Writes notification under `/notifications/{transporterUid}/{notificationId}`
  - Appends `/auditEvents/{YYYY-MM}/{eventId}` (`transport.assigned`)
- **Response (`201 Created`):** `{"job": { ... }}`

### `GET /api/logistics/jobs/`
- **Allowed roles:** `transporter` (reads strictly `/indexes/transportJobsByTransporter/{uid}`), `admin` (all jobs). Non-transporter roles receive `403`.
- **Response (`200 OK`):** `{"results": [...], "count": N}`

### `GET /api/logistics/jobs/<job_id>/`
- **Allowed roles:** Assigned `transporterUid`, order `farmerUid`, order `buyerUid`, authorised `fpo_operator`, or `admin`. Cross-transporter reads return `403`.
- **Response (`200 OK`):** `{"job": ..., "order": ..., "farmerPublicProfile": ..., "buyerPublicProfile": ...}`

### `POST /api/logistics/jobs/<job_id>/status/`
- **Allowed roles:** Only the assigned `transporterUid` or `admin` (`403` for other transporters or trade parties).
- **Body:**
  ```json
  {
    "targetStatus": "delivered",
    "proofOfDeliveryRef": "POD-KNL-8891",
    "notes": "Delivered and weighed at Karnal mandi."
  }
  ```
- **State Machine:**
  - `assigned` → `en_route_pickup` | `picked_up` | `cancelled`
  - `en_route_pickup` → `picked_up` | `cancelled`
  - `picked_up` → `in_transit` | `delivered`
  - `in_transit` → `delivered`
  - `delivered` requires non-empty `proofOfDeliveryRef`.
- **Synchronization:** Updates `orderStatus` (`in_transit` on `picked_up`/`in_transit`, `delivered` on `delivered`), appends `orderEvents`, sends `delivery_completed` notifications to farmer & buyer on delivery, and writes `auditEvents`.

---

## 2. In-App Notifications (`/api/notifications/`)

### `GET /api/notifications/`
- **Allowed roles:** Any authenticated user; strictly scoped to `/notifications/{request.user.uid}`.
- **Query Params:** `?unread=1` (optional)
- **Response (`200 OK`):** `{"results": [...], "unreadCount": N, "totalCount": M}`

### `POST /api/notifications/<notification_id>/read/`
- **Allowed roles:** Owner (`request.user.uid`) only (`404` if `notification_id` is absent under `/notifications/{request.user.uid}`).
- **Response (`200 OK`):** `{"notification": { ..., "isRead": true, "readAt": "..." }}`

### `POST /api/notifications/read-all/`
- **Allowed roles:** Authenticated user (marks all unread items under `/notifications/{request.user.uid}` atomically).
- **Response (`200 OK`):** `{"markedCount": N}`

---

## 3. Admin-Only Audit Logs (`/api/audit/`)

### `GET /api/audit/events/`
- **Allowed roles:** `admin` only (`IsFirebaseAuthenticated` + `IsPlatformAdmin`; `403` for all non-admins).
- **Query Params:** `yearMonth` (`YYYY-MM`, defaults to latest partition), `actorRole`, `outcome` (`success` | `denied` | `error`), `action` (substring filter), `q` (full-text match across target/summary/actorUid).
- **Response (`200 OK`):**
  ```json
  {
    "results": [...],
    "selectedMonth": "2026-12",
    "availableMonths": ["2026-12"],
    "totalInMonth": 12,
    "count": 4
  }
  ```
