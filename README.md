# KisanSetu — Farmer-to-Market Digital Platform

**Tagline:** *Connecting Farmers to Better Markets.*

KisanSetu is a college capstone MVP built with **Python, Django, Django REST Framework, and Firebase Realtime Database (RTDB)** to improve agricultural market linkages and mandi price discovery across **Punjab and Haryana, India**.

---

## Core Architecture Rules

- **Database:** Firebase Realtime Database (RTDB) is the **sole application database**.
- **No Relational DB / No ORM Models:** `DATABASES = {}` in Django (`django.db.backends.dummy`); zero SQLite, PostgreSQL, MySQL, MongoDB, or Cloud Firestore.
- **Authentication:** Firebase Authentication + Identity Toolkit token exchange + 24-hour HTTP-only Firebase Session Cookies (`ks_session`) + DRF `Authorization: Bearer <ID Token>`.
- **Modular Monolith:** Clean separation across `apps/` (views, serializers, permissions, services) and `services/firebase/` (Admin SDK repository access).
- **Schema Reference:** See [docs/database/rtdb-schema.md](docs/database/rtdb-schema.md) and [docs/database/data-dictionary.md](docs/database/data-dictionary.md).

---

## Local Setup & Run Instructions

### 1. Create and Activate Virtual Environment
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Firebase & Django Environment Variables
Copy `.env.example` to `.env` and fill in your Firebase project values (never commit `.env` or Firebase Admin JSON keys):
```powershell
Copy-Item .env.example .env
```
Required variables for live Firebase Authentication & RTDB:
- `FIREBASE_DATABASE_URL`: Your RTDB URL (e.g., `https://<project-id>-default-rtdb.asia-southeast1.firebasedatabase.app`)
- `FIREBASE_CREDENTIALS_PATH` (path to downloaded service-account JSON) or `FIREBASE_CREDENTIALS_JSON`
- `FIREBASE_WEB_API_KEY`: Firebase Project Web API Key (used server-side for Identity Toolkit password sign-in & custom-token-to-ID-token exchange)

> Without `.env` Firebase credentials, public Milestone 1 pages still load normally, while login/registration/profile routes display a clear configuration notice instead of faking a Firebase connection.

### 3. Run Django Checks & Automated Tests
```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test tests -v 2
```

### 4. Seed Starter Demo Crop Catalogue (Optional, Live Firebase Only)
```powershell
.\.venv\Scripts\python.exe manage.py seed_demo_catalogue
```

### 5. Start the Local Development Server
```powershell
.\.venv\Scripts\python.exe manage.py runserver
```
Open `http://127.0.0.1:8000/` in your browser.

---

## Project Documentation

- [Development Progress](docs/development-progress.md)
- [System Architecture Overview](docs/architecture/system-overview.md)
- [Authentication & RBAC Architecture](docs/architecture/authentication-and-rbac.md)
- [Milestone 3 Crop & Listing API](docs/api/milestone3-crops-and-listings-api.md)
- [Milestone 4 Buyer Discovery API](docs/api/milestone4-buyer-discovery-api.md)
- [Milestone 5 Offers & Negotiations API](docs/api/milestone5-offers-api.md)
- [Milestone 6 Orders & Settlements API](docs/api/milestone6-orders-api.md)
- [Milestone 7 Mandi Prices & Admin API](docs/api/milestone7-mandi-and-admin-api.md)
- [Milestone 8 Logistics, Notifications & Audit API](docs/api/milestone8-logistics-notifications-audit-api.md)
- [Milestone 9 Security & Architecture Review](docs/security/milestone9-security-and-architecture-review.md)
- [Milestone 2 Test Report](docs/testing/milestone2-test-report.md)
- [Milestone 3 Test Report](docs/testing/milestone3-test-report.md)
- [Milestone 4 Test Report](docs/testing/milestone4-test-report.md)
- [Milestone 5 Test Report](docs/testing/milestone5-test-report.md)
- [Milestone 6 Test Report](docs/testing/milestone6-test-report.md)
- [Milestone 7 Test Report](docs/testing/milestone7-test-report.md)
- [Milestone 8 Test Report](docs/testing/milestone8-test-report.md)
- [Milestone 9 Final Test Report](docs/testing/milestone9-final-test-report.md)
- [Database Overview](docs/database/database-overview.md)
- [RTDB Schema](docs/database/rtdb-schema.md)
- [Security Rules](docs/database/security-rules.md)
- [Transaction Strategy](docs/database/transaction-strategy.md)
