# Milestone 6 Test Report (`milestone6-test-report.md`)

## 1. Automated Tests (`tests/test_milestone6_orders_and_payments.py`)

Uses `InMemoryRTDB` + `unittest.mock.patch` (simulating RTDB `run_transaction()`) to verify offline:
- Atomic offer acceptance reserving `availableQuantity`, updating `listingStatus` (`partially_sold` / `sold`), writing immutable `acceptedOfferSnapshot`, creating `orderEvents`, updating all listing/offer/order indexes, and notifying the buyer.
- Idempotent replay (`200`, `idempotentReplay: true`) preventing duplicate orders and double reservations.
- Concurrent competing offers exceeding remaining quantity rejected with `409 Conflict`, cleanly reverting offer lock without overselling.
- Cross-user and role guards (`403` when buyer attempts to accept own offer, `403` when unrelated farmer inspects order, `403` when buyer attempts to self-settle payment).
- Pre-dispatch order cancellation restoring `availableQuantity` and `listingStatus` back to `active`.
- Off-platform payment declaration, settlement confirmation, order completion, and web order detail rendering.
