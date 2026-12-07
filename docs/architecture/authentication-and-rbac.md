# Authentication, Session Cookies & RBAC Architecture (`authentication-and-rbac.md`)

## 1. Zero-SQL Firebase Authentication Design

KisanSetu uses **Firebase Authentication** + **Firebase Realtime Database (RTDB)** with zero Django ORM user or session tables (`DATABASES = {}`).

### Why Custom Tokens Are NOT ID Tokens
- A **Firebase Custom Token** (`auth.create_custom_token(uid)`) is a short-lived signed assertion minted by our backend. It **cannot** be passed to `auth.verify_id_token()`.
- During registration, Django mints a custom token, exchanges it with Firebase Identity Toolkit (`accounts:signInWithCustomToken`) for a genuine **Firebase ID Token**, verifies that ID token, and then converts it into an **HTTP-only Firebase Session Cookie** (`auth.create_session_cookie`).
- During email/password login, Django calls Firebase Identity Toolkit (`accounts:signInWithPassword` using `FIREBASE_WEB_API_KEY`). **Plaintext passwords are never stored in RTDB, cookies, or logs.**

---

## 2. Session Cookie & CSRF Strategy

| Setting | Value / Behavior | Security Purpose |
| :--- | :--- | :--- |
| **Cookie Name** | `ks_session` | Stores Firebase Session Cookie (`create_session_cookie`). |
| **Expiration** | `24 hours` (`86,400` seconds) | Limits session window; expires automatically. |
| **Cookie Flags** | `HttpOnly=True`, `SameSite="Lax"`, `Secure=not DEBUG` | Prevents JavaScript XSS theft and cross-site cookie leakage. |
| **Verification** | `verify_session_cookie(cookie, check_revoked=True)` | Rejects expired, tampered, or revoked sessions on every request. |
| **Logout Revocation** | `auth.revoke_refresh_tokens(uid)` + `delete_cookie` | Invalidates all active sessions server-side immediately on logout (`POST /auth/logout/`). |
| **CSRF Protection** | Django stateless `CsrfViewMiddleware` (`csrftoken` cookie) | Enforced on all HTML form POSTs and cookie-authenticated DRF mutations. Bearer ID-token API calls (`Authorization: Bearer <idToken>`) remain stateless. |

---

## 3. Roles & Server-Side Access Control

All five roles defined in `apps/accounts/constants.py` and `docs/database/data-dictionary.md`:

| Role Key | Display Label | Self-Registration Allowed? | Workspace & Ownership Rules |
| :--- | :--- | :--- | :--- |
| `farmer` | Farmer | Yes | Reads/writes own `/farmerProfiles/{uid}`, `/users/{uid}`, `/publicProfiles/{uid}`. |
| `buyer` | Buyer / Miller | Yes | Reads/writes own `/buyerProfiles/{uid}`, `/users/{uid}`, `/publicProfiles/{uid}`. |
| `fpo_operator` | FPO Operator | Yes | Creates/edits own FPO in `/organisations/{orgId}` (`leadAdminUid == uid`) & `/organisationMembers/{orgId}/{uid}`. |
| `transporter` | Transporter | Yes | Updates `/users/{uid}`, `/publicProfiles/{uid}`, and `driving_license_rc` in `/verificationRecords`. |
| `admin` | Administrator | **No (Blocked)** | Admin privileges are provisioned manually via Firebase custom claims + `/users/{uid}` and enforced server-side. |

### Cross-User Access Prevention
- Template views use `@role_required(...)` (`apps/accounts/permissions.py`).
- DRF endpoints use `IsOwnerOrAdmin` and `ensure_owner_or_admin(request.user, uid)`, returning `401 Unauthorized` when unauthenticated and `403 Forbidden` if a user attempts to inspect or modify another user's private profile via URL manipulation.
