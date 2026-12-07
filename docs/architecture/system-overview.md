# System Architecture Overview (`system-overview.md`)

## 1. Modular Monolith Design

KisanSetu uses a **Django + Django REST Framework Modular Monolith** paired exclusively with **Firebase Realtime Database (RTDB)** and **Firebase Authentication**:

- **Presentation Layer (`templates/`, `static/`):** Responsive Bootstrap 5 + custom CSS UI rendered by Django views (with minimal progressive JavaScript).
- **Application Layer (`apps/*`):** Role-specific views, DRF serializers (input validation, integer `paise` conversions, enum enforcement), and business logic services.
- **Infrastructure Layer (`services/firebase/`, `services/market_data/`):** Encapsulates all `firebase_admin.db` reads, atomic multi-path updates, RTDB optimistic transactions, and market data adapters.

## 2. Zero-SQL Configuration

Because application records live in Firebase RTDB:
- `settings.DATABASES` is `{}`.
- ORM-dependent apps (`django.contrib.admin`, `django.contrib.auth`, `django.contrib.sessions`, `django.contrib.contenttypes`) are omitted from `INSTALLED_APPS`.
- Messages (`CookieStorage`) and CSRF protection use stateless signed cookies.
- Web authentication (Milestone 2) uses Firebase Authentication (ID Tokens / Custom Tokens) verified server-side via `firebase_admin.auth` and stored in HTTP-only signed session cookies.

## 3. Alignment with Database Documentation

All code adheres strictly to the 24-entity schema, 14 fan-out `/indexes`, `idempotencyKeys`, integer `paise` currency, explicit `unitId`/`unitCode` quantities, and UTC timestamps defined under `docs/database/`.
