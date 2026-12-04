# NetPulse Security Assessment

## Hands-on 9 Baseline

| Area | Classification | Evidence and scope |
| --- | --- | --- |
| Authentication | Confirmed issue | Inventory and alerts were accessible without a login. |
| Authorization | Confirmed issue | Device registration and status updates had no role checks. |
| Validation | Already protected; requires review | Pydantic checks device type, status and IPv4; length and whitespace limits need review. |
| SQL queries | Already protected | SQLAlchemy expressions bind values; the existing search filters Python objects rather than constructing SQL. |
| XSS | Already protected; requires review | React escapes rendered text; keep avoiding unsafe HTML. |
| Error handling | Already protected; requires review | Unexpected errors return a generic message, while validation and domain errors should be reviewed for sensitive input. |
| Secrets | Requires review | No authentication signing secret existed; environment handling and Git exclusions are needed. |
| Logging | Already protected; requires review | Request tracing and basic sensitive-field redaction exist; never log credentials, tokens, or request bodies. |
| CORS | Requires review | No cross-origin policy was configured; the Vite proxy was same-origin. |

The probe simulates reachability and does not update devices or alerts. Initial validation: 32 tests passed with one Starlette/httpx warning; the frontend build passed. Before user schema changes the local SQLite database had 18 devices and 5 alerts. A SQLite backup was created with integrity check `ok`.

## Hands-on 9 Controls

| Area | Current status | Evidence and limitations |
| --- | --- | --- |
| Authentication | Protected for local use | Argon2 hashes and dummy verification; signed HS256 tokens require `sub`, `iat`, and `exp`, expire after 30 minutes, and resolve active users on each request. |
| Authorization | Protected | Admin and viewer can read; only admin can register or update devices. Role is read from the database, not trusted from a token. |
| Validation | Protected | Typed Pydantic models, bounded nonblank names and IDs, IPv4 and pagination validation; validation responses omit submitted input. |
| SQL queries | Protected | SQLAlchemy expressions use bound parameters; no raw SQL assembled from user input. |
| XSS | Protected in current UI | React escapes rendered text; no unsafe HTML rendering is used. |
| Error handling and logging | Protected for checked paths | Generic 401 and 500 responses; validation input and request bodies are not logged. Secret fields are redacted. |
| Secrets | Requires deployment review | `.env`, `.jwt-secret`, temporary signing files, database and backups are ignored. A local random signing key is created atomically when none is configured; incomplete keys are rejected. Production needs managed secrets. |
| CORS and headers | Protected for local origins | Only configured frontend origins and necessary methods/headers; `nosniff`, `DENY`, and `strict-origin-when-cross-origin`. |

The local database contains 18 devices, 5 alerts and two active users, with integrity check `ok`. Local seeding inserted two users and skipped both on the second run. The 41-test suite covers concurrent signing-key creation, running the seed command twice in an isolated database, invalid and expired tokens, inactive/deleted users, viewer permissions, validation and CORS. Both live logins returned 200, anonymous and invalid-token reads returned 401, and a viewer write returned 403. Browser checks used the local accounts to verify role controls, logout, refresh and mobile width; the screenshots use disposable data.

Local HTTP is not suitable for production. MFA, refresh tokens, token revocation, password reset, and production rate limiting are not implemented. HTTPS, secure deployment configuration, secret rotation, and a production security review remain necessary.