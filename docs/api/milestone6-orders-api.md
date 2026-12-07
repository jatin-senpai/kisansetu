# Milestone 6 API Reference: Offer Acceptance, Orders & Payments (`milestone6-orders-api.md`)

## 1. Endpoints

| Method & Path | Permission | Purpose |
| :--- | :--- | :--- |
| `POST /api/offers/<offer_id>/accept/` | Seller Farmer, Authorised FPO, or Admin | Idempotent atomic acceptance: claims `/idempotencyKeys/offer_accept`, locks offer, reserves listing `availableQuantity` via RTDB `transaction()` (preventing overselling), and creates `/orders/{orderId}` with immutable `acceptedOfferSnapshot`. |
| `GET /api/orders/` | Farmer, Buyer, FPO Operator, or Admin | Lists orders scoped via `ordersByFarmer`, `ordersByBuyer`, or FPO `orgId`. |
| `GET /api/orders/<order_id>/` | Order Farmer, Order Buyer, Authorised FPO, or Admin | Returns order, immutable snapshot, append-only `orderEvents`, and `paymentRecords`. |
| `POST /api/orders/<order_id>/cancel/` | Order Parties / Authorised FPO / Admin | Cancels a pre-dispatch (`confirmed` / `transport_assigned`) order and atomically restores `quantity` back to the listing. |
| `POST /api/orders/<order_id>/complete/` | Seller Farmer, Authorised FPO, or Admin | Marks an order `completed` and appends an `orderEvent`. |
| `POST /api/orders/<order_id>/payments/` | Order Buyer only | Declares an off-platform payment (`upi`, `neft`, `rtgs`, `imps`, `mandi_settlement`, `cash_verified`) with `idempotencyKey` (no gateway/escrow). |
| `POST /api/orders/<order_id>/payments/<payment_id>/settle/` | Seller Farmer, Authorised FPO, or Admin | Confirms payment settlement (`settled`) and recalculates `orders.paymentStatus` (`partially_paid` or `paid`). |
