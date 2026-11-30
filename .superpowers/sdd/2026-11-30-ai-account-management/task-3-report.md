# Task 3 report: Core schema, migrations, persistent sessions, and account relationships

## Status

Implemented and committed as `feat: add persistent account management schema`.

## Implementation

- Added the shared SQLAlchemy declarative base, Asia/Shanghai timestamp helpers, database engine, session factory, and `get_db()` dependency.
- Added ORM models for tools, users, accounts, subscriptions, devices, account assignments, device assignments, lifecycle tasks, account requests, renewals, notifications, audit logs, and persistent sessions.
- Registered every model in `apps/api/app/models/__init__.py` so application metadata and Alembic see the complete schema.
- Added active assignment queries and account visibility helpers. Ended assignments are excluded by status and end date.
- Added status enums, indexes, foreign keys, unique identifiers, archived fields, deactivation fields, and historical renewal amount and date fields.
- Replaced in-memory authentication users and sessions with database-backed records. Session cookies remain opaque random tokens, while the database stores only their SHA-256 hashes.
- Preserved the existing login, current-user, admin-check, response, and cookie contracts. Runtime bootstrap users are loaded from `AI_MANAGER_BOOTSTRAP_USERS` or `BOOTSTRAP_USERS` and are hashed before storage.
- Added Alembic configuration, environment loading, and the initial schema revision.
- Isolated pytest SQLite databases under pytest temporary directories through `apps/api/tests/conftest.py`.

## TDD evidence

The required focused command was first run before the database package existed.

```text
python -m pytest apps/api/tests/models/test_relationships.py apps/api/tests/auth/test_persistent_sessions.py -v
2 collection errors: ModuleNotFoundError: No module named 'app.db'
```

After the initial database implementation, the tests reached the database and failed with five SQLite `OperationalError: unable to open database file` errors because the default parent directory did not exist. The pytest temporary-directory setup fixed that failure. A later run exposed two SQLite timezone comparison failures. Datetime normalization fixed those failures.

The final focused run used the bundled runtime.

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/models/test_relationships.py apps/api/tests/auth/test_persistent_sessions.py -v
5 passed in 6.64s
```

## Verification

The complete API test suite was run with the bundled runtime.

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests -v
12 passed, 1 warning in 10.32s
```

The warning is the existing Starlette deprecation warning for the installed `httpx` compatibility path.

Alembic was installed into the bundled runtime because it was absent. `alembic upgrade head` was run against a temporary SQLite database. The migration created these tables.

```text
account_assignments, account_requests, accounts, alembic_version, audit_logs,
device_assignments, devices, lifecycle_tasks, notifications, renewals, sessions,
subscriptions, tools, users
```

`git diff --check` completed without whitespace errors.

## Changed files

- `apps/api/alembic.ini`
- `apps/api/alembic/env.py`
- `apps/api/alembic/versions/001_initial_schema.py`
- `apps/api/app/db/base.py`
- `apps/api/app/db/session.py`
- `apps/api/app/models/__init__.py`
- `apps/api/app/models/user.py`
- `apps/api/app/models/tool.py`
- `apps/api/app/models/account.py`
- `apps/api/app/models/subscription.py`
- `apps/api/app/models/device.py`
- `apps/api/app/models/assignment.py`
- `apps/api/app/models/lifecycle_task.py`
- `apps/api/app/models/request.py`
- `apps/api/app/models/renewal.py`
- `apps/api/app/models/notification.py`
- `apps/api/app/models/audit.py`
- `apps/api/app/models/session.py`
- `apps/api/app/auth/service.py`
- `apps/api/app/pyproject.toml`
- `apps/api/tests/conftest.py`
- `apps/api/tests/models/test_relationships.py`
- `apps/api/tests/auth/test_persistent_sessions.py`

## Self-review

- Authentication no longer depends on process memory for users or sessions.
- Inactive users and revoked, expired, or missing sessions are rejected.
- No AI account passwords, verification codes, API keys, or payment data are modeled.
- Employee account visibility is based on active assignments, including end-date filtering.
- Model imports are centralized and the migration uses the same metadata as runtime code.
- The existing authentication endpoint response shapes and cookie name remain unchanged.

## Concerns

- Docker and PostgreSQL integration were not run per instruction. Migration and relationship verification used isolated SQLite databases. PostgreSQL-specific startup and live database behavior remain to be checked in an environment with the database service available.
- The complete suite retains one pre-existing Starlette/httpx deprecation warning.

## Fix round 1

### Status

Implemented review fixes and committed as `fix: harden task 3 schema and relationships`.

### Fixes

- Made `TimestampMixin.created_at` and `updated_at` explicit `DateTime(timezone=True)` columns with Asia/Shanghai-aware defaults.
- Added Asia/Shanghai current-date semantics to account and device assignment visibility, including future start dates and end dates.
- Replaced migration metadata `create_all` and `drop_all` calls with explicit stable table and index operations.
- Removed runtime schema creation from authentication service paths. Test schema creation is centralized in the pytest fixture.
- Changed compatibility cleanup and user deletion to deactivate users. Removed destructive delete-orphan cascades from account, device, subscription, renewal, assignment, and session relationships.
- Added partial unique indexes for active account-user and account-device assignments so ended historical rows remain available for later assignments.
- Added regression coverage for one employee assigned to multiple accounts, future assignments, device assignment dates, timestamps, duplicate active assignments, and historical transitions.
- Updated the changed-files coverage through the appended report and included all fix-round files below.

### Exact verification commands and output

The initial regression run after adding the fix tests was run with:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/models/test_relationships.py apps/api/tests/auth/test_persistent_sessions.py -v
11 collected, future assignment and device date tests failed as expected before the implementation fixes.
```

The focused fix run was:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/models/test_relationships.py apps/api/tests/auth/test_persistent_sessions.py -q
11 passed in 16.39s
```

Migration verification was run against SQLite with:

```text
$env:DATABASE_URL = 'sqlite:///C:/Users/Administrator/.codex/worktrees/ai-account-manager-implementation/AI账号管理软件/apps/api/migration.sqlite3'
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m alembic upgrade head
INFO ... Running upgrade  -> 001_initial_schema
```

The resulting table inspection printed all 14 expected tables, including `alembic_version`. The downgrade command then completed with:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m alembic downgrade base
INFO ... Running downgrade 001_initial_schema ->
```

`git diff --check` completed with only Git's LF-to-CRLF normalization warnings and no whitespace errors.

### Changed files

- `apps/api/alembic/versions/001_initial_schema.py`
- `apps/api/app/auth/service.py`
- `apps/api/app/db/base.py`
- `apps/api/app/models/account.py`
- `apps/api/app/models/assignment.py`
- `apps/api/app/models/device.py`
- `apps/api/app/models/subscription.py`
- `apps/api/app/models/user.py`
- `apps/api/tests/auth/test_login.py`
- `apps/api/tests/auth/test_permissions.py`
- `apps/api/tests/auth/test_persistent_sessions.py`
- `apps/api/tests/conftest.py`
- `apps/api/tests/models/test_relationships.py`
- `.superpowers/sdd/2026-11-30-ai-account-management/task-3-report.md`

### Remaining concerns

- The requested full API suite was not run after the fix because the user requested stopping after the current edit/test command. The focused fix suite and SQLite migration upgrade/downgrade passed.
- Docker and PostgreSQL integration were not run. PostgreSQL-specific index DDL and live database behavior remain unverified.
- The SQLite migration verification file remains in the worktree because the cleanup command was rejected by the execution environment. It is ignored by Git and is not included in the commit.

## Fix round 2

### Status

Changed the session foreign key to `RESTRICT` in the ORM model and explicit initial migration. Committed as `fix: preserve session history on user deletion`.

### Test-first evidence

Added `test_session_user_relationship_is_non_destructive` before the production change. The focused red run was:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/auth/test_persistent_sessions.py::test_session_user_relationship_is_non_destructive -v
FAILED: AssertionError: assert 'CASCADE' == 'RESTRICT'
```

After changing both definitions to `RESTRICT`, the focused green run was:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/auth/test_persistent_sessions.py::test_session_user_relationship_is_non_destructive apps/api/tests/auth/test_persistent_sessions.py::test_inactive_database_user_is_rejected_for_existing_session -v
2 passed in 2.43s
```

### Migration verification

The SQLite migration command ran with the bundled runtime:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m alembic upgrade head
INFO ... Running upgrade  -> 001_initial_schema
```

SQLite foreign-key inspection printed:

```text
sessions_fk_ondelete= RESTRICT
```

The downgrade command completed successfully:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m alembic downgrade base
INFO ... Running downgrade 001_initial_schema ->
```

### Full API verification

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests -v
19 passed, 1 warning in 26.92s
```

The warning remains the installed Starlette deprecation warning for the `httpx` compatibility path.

### Changed files

- `apps/api/app/models/session.py`
- `apps/api/alembic/versions/001_initial_schema.py`
- `apps/api/tests/auth/test_persistent_sessions.py`
- `.superpowers/sdd/2026-11-30-ai-account-management/task-3-report.md`

### Concerns

- Docker and PostgreSQL integration were not run, as requested. The migration constraint was verified on SQLite.
- The ignored SQLite migration verification file remains in the worktree and is not included in the commit.
