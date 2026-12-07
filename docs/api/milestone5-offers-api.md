# Milestone 5 API Reference: Offers & Negotiations (`milestone5-offers-api.md`)

## 1. Offer Endpoints

| Method & Path | Permission | Purpose |
| :--- | :--- | :--- |
| `GET /api/offers/` | Authenticated | Lists offers via `/indexes/offersByBuyer`, `/indexes/offersByFarmer`, or `/indexes/offersByListing` (for FPOs). |
| `POST /api/offers/` | `buyer` only | Submits a structured offer with `idempotencyKey`, validates stock & pickup date, computes `totalOfferAmountPaise` server-side, writes `offerVersions/v1`, indexes, notification, and audit event. |
| `GET /api/offers/<offer_id>/` | Offer Buyer, Seller Farmer, Authorised FPO, or Admin | Returns the offer alongside its complete immutable `offerVersions` revision history. |
| `POST /api/offers/<offer_id>/counter/` | Offer Buyer, Seller Farmer, or Authorised FPO | Appends a new version (`v2`, `v3`, ...) to `/offerVersions/{offerId}`, updates offer terms & status to `countered`, and notifies the counterparty. |
| `POST /api/offers/<offer_id>/reject/` | Seller Farmer, Authorised FPO, or Admin | Transitions an open offer to `rejected`, appends an immutable version, and decrements `activeOfferCount`. |
| `POST /api/offers/<offer_id>/withdraw/` | Offer Buyer only | Transitions an open offer to `withdrawn`, appends an immutable version, and decrements `activeOfferCount`. |
| `GET /api/offers/compare/<listing_id>/` | Seller Farmer, Authorised FPO, or Admin | Returns all offers on a listing sorted by price with delta vs. asking price and highest-open-bid highlight. |
