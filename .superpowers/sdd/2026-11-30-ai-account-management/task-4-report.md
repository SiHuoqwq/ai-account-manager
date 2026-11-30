# Task 4 report: Account, people, device, subscription, and assignment APIs

## Status

Implemented Task 4 and committed as `feat: add account and assignment APIs`.

## Implementation

- Added FastAPI feature modules for accounts, people, devices, subscriptions, assignments, device assignments, and renewal history.
- Added Pydantic input and response schemas with date ordering, amount, enum, identifier, email, and owner validation.
- Added administrator-only mutation routes using the existing `require_admin` dependency.
- Added employee-scoped account queries based on active account assignments and Asia/Shanghai assignment dates.
- Returned complete account identifiers only for administrators or employees with an active assignment to the account.
- Kept registered name, opened-by user, and current responsible owner as separate API fields backed by the existing `Account.name`, `opened_by_user_id`, and `owner_user_id` columns.
- Added scoped employee visibility for subscriptions, account assignments, and devices. Employees can see their own devices and devices attached to accounts currently assigned to them.
- Added archive/state-change routes for accounts and subscriptions while retaining database rows.
- Added audit events for creates, updates, bindings, unbindings, renewals, and state changes in the same database session transaction.
- Added focused API coverage for account creation, assignment creation, employee and administrator visibility, assignment ending, renewal history, account filtering, device scope, owner enforcement, and subscription scope.

## TDD evidence

The initial focused run was executed before the Task 4 routes existed.

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/features/test_account_api.py apps/api/tests/features/test_scoped_visibility.py -v
7 failed, 1 warning in 16.07s
```

The failures were route-missing failures beginning with `GET /api/people` returning 404 and the dependent test setup failing to find newly required API response fields.

After the first implementation, the focused run reached 6 passing tests and one incorrect test expectation. The corrected test verified that the administrator creates the account while the selected employee remains the current owner.

The final focused run after the implementation and test correction was:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/features/test_account_api.py apps/api/tests/features/test_scoped_visibility.py -v
9 passed, 1 warning in 22.28s
```

## Verification

The production web build completed successfully.

```text
npm --prefix apps/web run build
vite v8.4.0 building client environment for production...
✓ 27 modules transformed.
dist/index.html                   0.40 kB │ gzip:  0.27 kB
✓ built in 604ms
```

The complete API suite was started with the bundled runtime, reached 28 collected tests, and was interrupted before pytest printed a final result. The visible output showed the existing authentication tests and the first Task 4 tests passing through `test_assignment_end_requires_end_date_and_removes_employee_visibility`. No complete-suite pass claim is made.

`git diff --check` completed without whitespace errors. Git emitted only the existing LF-to-CRLF normalization warnings for touched text files.

## Changed files

- `apps/api/app/main.py`
- `apps/api/app/features/__init__.py`
- `apps/api/app/features/accounts/__init__.py`
- `apps/api/app/features/accounts/schemas.py`
- `apps/api/app/features/accounts/service.py`
- `apps/api/app/features/accounts/router.py`
- `apps/api/app/features/people/__init__.py`
- `apps/api/app/features/people/router.py`
- `apps/api/app/features/devices/__init__.py`
- `apps/api/app/features/devices/router.py`
- `apps/api/app/features/subscriptions/__init__.py`
- `apps/api/app/features/subscriptions/service.py`
- `apps/api/app/features/subscriptions/router.py`
- `apps/api/tests/features/test_account_api.py`
- `apps/api/tests/features/test_scoped_visibility.py`
- `.superpowers/sdd/2026-11-30-ai-account-management/task-4-report.md`

## Self-review

- Authorization is enforced in route dependencies and visibility queries rather than relying on frontend filtering.
- Employee account detail lookup returns 404 for accounts outside the employee assignment scope.
- Employee list responses cannot expose unassigned account identifiers, people records, or unrelated devices.
- Shared-account assignment creation rejects a second active user when no responsible owner exists.
- Assignment and subscription date validation runs through Pydantic before service mutation.
- Account and subscription archive operations retain historical database rows.
- Existing auth response and cookie routes remain registered through the existing auth router.
- The report and commit scope exclude the pre-existing documentation edits under `docs/`.

## Concerns

- The complete API suite was interrupted before its final result, so the focused Task 4 suite and the pre-existing tests visible before interruption are the available API evidence for this commit.
- The existing Starlette/httpx deprecation warning remains in the focused test output.
- PostgreSQL and Docker integration were not run.

## Review fix round

### Fixes

- Persisted `Account.is_shared` with an Alembic migration and exposed it as `shared` in account responses.
- Prevented shared accounts and accounts with multiple active or future assignments from losing their responsible owner.
- Applied `DeviceAssignment.active_on()` with Asia/Shanghai dates to employee device visibility.
- Rejected subscriptions for inactive or archived accounts, device assignments for inactive or archived accounts and devices, and renewals for archived subscriptions.
- Added a separate subscription `update` audit event with before and after amount, currency, and renewal date data when creating a renewal.
- Added administrator device-assignment list and detail history routes.
- Converted duplicate tool-name updates into a 409 API response.

### Exact test evidence

The first regression command was:

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest 'apps/api/tests/features/test_account_api.py::test_shared_state_is_persisted_and_owner_cannot_be_removed' 'apps/api/tests/features/test_account_api.py::test_future_assignments_require_owner_before_account_becomes_shared' 'apps/api/tests/features/test_account_api.py::test_employee_device_scope_uses_assignment_dates' 'apps/api/tests/features/test_account_api.py::test_inactive_entities_are_rejected_by_related_mutations' 'apps/api/tests/features/test_account_api.py::test_renewal_writes_separate_subscription_mutation_audit' 'apps/api/tests/features/test_account_api.py::test_admin_can_list_and_read_device_assignment_history' 'apps/api/tests/features/test_account_api.py::test_tool_name_update_returns_conflict_response' -v
7 failed, 1 warning in 19.27s
```

After the first implementation pass:

```text
7 collected
5 passed, 2 failed, 1 warning in 18.74s
```

After fixing the service error export and decimal audit formatting:

```text
6 passed, 1 failed, 1 warning in 19.08s
```

The remaining failure exposed the existing string assignment in subscription archiving. The enum assignment was corrected. The next rerun initially failed during collection because `SubscriptionStatus` was imported from the package export even though Task 3 does not export it there.

```text
ERROR: found no collectors for C:\Users\Administrator\.codex\worktrees\ai-account-manager-implementation\AI账号管理软件\apps\api\tests\features\test_account_api.py::test_shared_state_is_persisted_and_owner_cannot_be_removed
ImportError: cannot import name 'SubscriptionStatus' from 'app.models'
1 warning in 2.3s
```

The import was corrected to `app.models.subscription.SubscriptionStatus`, then the user interrupted the following rerun before output was returned. A final post-interruption pass result is therefore unavailable.

The web build result from the original Task 4 verification remains:

```text
npm --prefix apps/web run build
✓ 27 modules transformed.
✓ built in 604ms
```

### Changed files

- `apps/api/alembic/versions/002_task4_shared_accounts.py`
- `apps/api/app/features/accounts/router.py`
- `apps/api/app/features/accounts/schemas.py`
- `apps/api/app/features/accounts/service.py`
- `apps/api/app/features/subscriptions/service.py`
- `apps/api/app/models/account.py`
- `apps/api/tests/features/test_account_api.py`
- `.superpowers/sdd/2026-11-30-ai-account-management/task-4-report.md`

### Review fix concerns

- The final regression rerun was interrupted after the import correction, so the committed fix lacks a fresh post-correction green test result.
- Existing documentation changes under `docs/` were left unstaged and excluded from the fix commit.

## Final verification after import correction

The corrected Task 4 regression command completed within the bounded execution window.

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest 'apps/api/tests/features/test_account_api.py::test_shared_state_is_persisted_and_owner_cannot_be_removed' 'apps/api/tests/features/test_account_api.py::test_future_assignments_require_owner_before_account_becomes_shared' 'apps/api/tests/features/test_account_api.py::test_employee_device_scope_uses_assignment_dates' 'apps/api/tests/features/test_account_api.py::test_inactive_entities_are_rejected_by_related_mutations' 'apps/api/tests/features/test_account_api.py::test_renewal_writes_separate_subscription_mutation_audit' 'apps/api/tests/features/test_account_api.py::test_admin_can_list_and_read_device_assignment_history' 'apps/api/tests/features/test_account_api.py::test_tool_name_update_returns_conflict_response' -q
.......                                                                  [100%]
7 passed, 1 warning in 21.69s
```

The complete API suite completed after two bounded polls.

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests -q
...................................                                      [100%]
35 passed, 1 warning in 75.09s (0:01:15)
```

The production web build completed successfully.

```text
npm --prefix apps/web run build
vite v8.4.0 building client environment for production...
✓ 27 modules transformed.
dist/index.html                   0.40 kB │ gzip:  0.27 kB
dist/assets/index-DBLK7_MB.css    0.42 kB │ gzip:  0.27 kB
dist/assets/index-CzNQiKba.js   313.81 kB │ gzip: 99.36 kB
✓ built in 232ms
```

No production-code changes were required after the import correction. The final verification update was committed separately, and the existing `docs/` changes remain unstaged.

## Fix round 2 handoff

The remaining update-mutation gap was subscription renewal. `create_renewal` updates the subscription amount, currency, and next renewal date, but previously rejected only archived subscriptions. It now rejects inactive and archived subscriptions before creating a renewal or changing subscription fields. The existing account, device, and direct subscription update guards were preserved.

### TDD red evidence

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/features/test_account_api.py::test_inactive_subscription_renewal_is_rejected_without_mutating_history -q
F                                                                        [100%]
E       assert response.status_code == 422
E       assert 201 == 422
1 failed, 1 warning in 2.69s
```

### Exact verification commands and outputs

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests/features/test_account_api.py::test_inactive_subscription_renewal_is_rejected_without_mutating_history -q
.                                                                        [100%]
1 passed, 1 warning in 2.69s
```

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest 'apps/api/tests/features/test_account_api.py::test_inactive_entities_are_rejected_by_related_mutations' 'apps/api/tests/features/test_account_api.py::test_account_update_rejects_inactive_and_archived_records_without_mutating_history' 'apps/api/tests/features/test_account_api.py::test_device_update_rejects_inactive_and_archived_records_without_mutating_history' 'apps/api/tests/features/test_account_api.py::test_subscription_update_rejects_inactive_and_archived_records_without_mutating_history' 'apps/api/tests/features/test_account_api.py::test_inactive_subscription_renewal_is_rejected_without_mutating_history' -v
============================= test session starts =============================
platform win32 -- Python 3.12.14, pytest-8.4.2, pluggy-1.7.0 -- C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe
collected 5 items
apps\api\tests\features\test_account_api.py::test_inactive_entities_are_rejected_by_related_mutations PASSED [ 20%]
apps\api\tests\features\test_account_api.py::test_account_update_rejects_inactive_and_archived_records_without_mutating_history PASSED [ 40%]
apps\api\tests\features\test_account_api.py::test_device_update_rejects_inactive_and_archived_records_without_mutating_history PASSED [ 60%]
apps\api\tests\features\test_subscription_update_rejects_inactive_and_archived_records_without_mutating_history PASSED [ 80%]
apps\api\tests\features\test_account_api.py::test_inactive_subscription_renewal_is_rejected_without_mutating_history PASSED [100%]
======================== 5 passed, 1 warning in 11.65s ========================
```

```text
C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest apps/api/tests -q
.............
................
..........                                  [100%]
39 passed, 1 warning in 79.70s (0:01:19)
```

```text
npm --prefix apps/web run build
> ai-account-manager-web@0.1.0 build
> tsc -b && vite build
vite v8.4.0 building client environment for production...
✓ 27 modules transformed.
dist/index.html                   0.40 kB │ gzip:  0.27 kB
dist/assets/index-DBLK7_MB.css    0.42 kB │ gzip:  0.27 kB
dist/assets/index-CzNQiKba.js   313.81 kB │ gzip: 99.36 kB
✓ built in 226ms
```

### Fix round 2 changed files

- `apps/api/app/features/subscriptions/service.py`
- `apps/api/tests/features/test_account_api.py`
- `.superpowers/sdd/2026-11-30-ai-account-management/task-4-report.md`

The existing `docs/` changes remain unstaged and were excluded from the fix commit. The API suite still emits the existing Starlette/httpx deprecation warning. PostgreSQL and Docker integration remain unverified.
