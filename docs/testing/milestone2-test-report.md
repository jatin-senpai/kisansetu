# Milestone 2 Test Report (`milestone2-test-report.md`)

## 1. Mocked Automated Tests vs. Live Firebase Verification

| Test Category | Execution Mode | Purpose |
| :--- | :--- | :--- |
| `tests/test_milestone1_pages.py` | Offline (Zero-SQL `SimpleTestCase`) | Verifies all Milestone 1 public pages, zero-SQL `dummy` DB backend, and navigation links. |
| `tests/test_milestone2_auth_rbac_profiles.py` | **Mocked Firebase** (`unittest.mock` + `InMemoryRTDB`) | Verifies Firebase credential validation, serializer validation, token exchange, HTTP-only session cookies, CSRF enforcement, logout revocation, RBAC, cross-user `403` blocks, and all 4 role profiles without hitting live Google servers. |
| Live Firebase Project Verification | **Manual / `.env`-backed** | Requires a real Firebase project with `FIREBASE_DATABASE_URL`, service-account JSON (`FIREBASE_CREDENTIALS_PATH` or `FIREBASE_CREDENTIALS_JSON`), and `FIREBASE_WEB_API_KEY`. |

## 2. How to Run the Automated Test Suite

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test tests -v 2
```

## 3. How to Verify Against a Live Firebase Project

1. Create a Firebase project and enable **Authentication (Email/Password)** and **Realtime Database**.
2. Download a Service Account JSON key into `./secrets/firebase-adminsdk.json` (gitignored).
3. Copy `.env.example` to `.env` and set `FIREBASE_DATABASE_URL`, `FIREBASE_CREDENTIALS_PATH`, and `FIREBASE_WEB_API_KEY`.
4. Deploy `docs/database/security-rules.md` (`database.rules.json`) to Firebase RTDB.
5. Start Django (`.\.venv\Scripts\python.exe manage.py runserver`) and test `/auth/register/`, `/auth/login/`, profile editing, and `/auth/logout/` while inspecting `/users`, `/publicProfiles`, and `/auditEvents` in the Firebase Console.
