# Task 2 report: Authentication and role-based authorization

## Implementation

- Added the SQLAlchemy `User` ORM model under `apps/api/app/models/user.py` with email, PBKDF2 password hash, role, and active status fields. No migration was created, per the task boundary.
- Added Pydantic login and user response schemas.
- Added PBKDF2-HMAC-SHA256 password hashing with per-password random salts and constant-time verification. Seed users contain hashes only; plaintext passwords are never stored on the user model.
- Added opaque server-side session tokens stored in memory and returned through an HttpOnly, SameSite=Lax cookie with an eight-hour lifetime.
- Added `POST /api/auth/login`, `GET /api/auth/me`, and an admin-only `/api/auth/admin-check` route used to exercise authorization.
- Added `require_user()` and `require_admin()` dependencies with 401/403 responses.
- Added the web auth API client, `AuthProvider`, login page, and protected route guard. The application shell redirects unauthenticated users to `/login`.
- Added SQLAlchemy and email-validator to the API dependencies.

## Tests and output

### TDD red evidence

Command requested by the brief:

```text
pytest apps/api/tests/auth -v
```

Result: could not start because `pytest` is not installed or available on PATH. The initial `python -m pytest apps/api/tests/auth -v` attempt also could not run because the available `python.exe` is only the Microsoft Store launcher and no usable Python interpreter was present. This is an environment limitation; no API test execution result is claimed.

The auth tests cover successful login and HttpOnly session cookie, invalid credentials, employee access to `/api/auth/me`, employee rejection from the admin-only route, and hashed password storage without plaintext.

### Green/build evidence

```text
npm --prefix apps/web run build
```

Passed: TypeScript compilation and Vite production build completed successfully.

```text
git diff --check
```

Passed with no whitespace errors.

## Changed files

- `apps/api/app/auth/__init__.py`
- `apps/api/app/auth/dependencies.py`
- `apps/api/app/auth/router.py`
- `apps/api/app/auth/schemas.py`
- `apps/api/app/auth/service.py`
- `apps/api/app/main.py`
- `apps/api/app/models/__init__.py`
- `apps/api/app/models/user.py`
- `apps/api/pyproject.toml`
- `apps/api/tests/auth/test_login.py`
- `apps/api/tests/auth/test_permissions.py`
- `apps/web/src/app/router.tsx`
- `apps/web/src/features/auth/api.ts`
- `apps/web/src/features/auth/AuthProvider.tsx`
- `apps/web/src/main.tsx`
- `apps/web/src/pages/LoginPage.tsx`

## Self-review

- API inputs use Pydantic validation.
- Authentication responses do not expose password hashes.
- Session cookies contain opaque random tokens only and are HttpOnly.
- Role checks are enforced in dependencies rather than in frontend code.
- The User model remains in `apps/api/app/models/` and is ready for the later migration task.
- No AI account passwords, verification codes, API keys, or payment information are handled.
- React code uses class names and does not use inline style objects.

## Concerns

- Python tests could not be executed in this environment because Python/pytest were unavailable. Install the API test extra and rerun `pytest apps/api/tests/auth -v` in a Python-enabled environment.
- Sessions are intentionally in-memory until the database/session persistence task is implemented; restarting the API invalidates sessions and multiple API instances will not share sessions.
- The cookie uses `secure=False` for local HTTP development. Production configuration should enable Secure cookies when served over HTTPS.
