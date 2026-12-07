# Milestone 3 Test Report (`milestone3-test-report.md`)

## 1. Automated Mocked Tests vs. Live Firebase Verification

- `tests/test_milestone3_crops_and_listings.py` uses `InMemoryRTDB` and `unittest.mock.patch` to test:
  - Idempotent starter demo catalogue seeding (`seed_demo_catalogue`) and English/Hindi/Punjabi search.
  - Admin-only crop catalogue writes (`403` for non-admins).
  - Exact `rupees_to_paise()` conversion (zero float arithmetic) and strict validation of crop/variety mismatch, zero/negative quantity, and float/negative price.
  - Listing creation, protected-field tampering rejection on `PATCH`, and stale crop/district index cleanup on edit.
  - Validated state-machine transitions (`active` → `paused` → `active` → `closed`, and blocking reactivation of `closed` listings).
  - Cross-farmer ownership guards (`403`), unauthenticated denial (`401`), and buyer listing-creation block (`403`).
  - FPO operator authorisation checks (active FPO member allowed vs. non-member farmer blocked with `403`).
- Live Firebase RTDB persistence requires `.env` configuration against a real Firebase project and running `.\.venv\Scripts\python.exe manage.py seed_demo_catalogue`.

## 2. Commands Executed

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test tests -v 2
```
