# Milestone 5 Test Report (`milestone5-test-report.md`)

## 1. Automated Tests (`tests/test_milestone5_offers_and_negotiations.py`)

Uses `InMemoryRTDB` + `unittest.mock.patch` to verify offline:
- Offer creation, server-computed `totalOfferAmountPaise`, `v1` version history, atomic updates to `offersByListing` / `offersByBuyer` / `offersByFarmer`, notification creation, and `activeOfferCount` increment.
- Idempotency replay (`200`, `idempotentReplay: true`) preventing duplicate offers on identical `idempotencyKey`.
- Validation rejections (`offeredQuantity > availableQuantity`, non-buyer `403`, paused listing `400`).
- Counteroffers appending `v2` without overwriting `v1`.
- Side-by-side comparison (`GET /api/offers/compare/<listing_id>/`) highlighting highest open bid and blocking non-owners (`403`).
- Cross-user isolation, FPO authorised rejection, buyer withdrawal, and blocking counteroffers after rejection.
- Web rendering of Farmer comparison and offer history pages.
