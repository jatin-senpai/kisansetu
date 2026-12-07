# Milestone 4 Test Report (`milestone4-test-report.md`)

## 1. Automated Tests (`tests/test_milestone4_buyer_discovery.py`)

Uses `InMemoryRTDB` and `unittest.mock.patch` to verify offline without live Firebase credentials:
- Unauthenticated `GET /api/marketplace/listings/` and `/api/marketplace/listings/<id>/` return `401 Unauthorized`.
- `paused` and `draft` listings are excluded from search results and return `404` on detail lookup.
- Private farmer fields (`minAcceptablePricePerUnitPaise`, `farmId`, `phoneNumber`, `email`, `payoutAccountMasked`) are never exposed in API JSON or HTML templates.
- Index-based crop and district filtering, INR/paise price range filtering, quantity bounds, sorting, and invalid price-range `400` validation.
- RBAC enforcement on `/buyer/browse/` (`403` for non-buyers, `200` for buyers).

## 2. Commands Executed

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test tests -v 2
```
