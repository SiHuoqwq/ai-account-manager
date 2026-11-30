# AI 账号管理系统 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deployable internal web application that manages AI tools, accounts, subscriptions, costs, employees, devices, assignments, lifecycle tasks, requests, alerts, audits, imports, exports, and backups.

**Architecture:** Use a React and TypeScript frontend served by Vite, a FastAPI backend with SQLAlchemy and Alembic, and PostgreSQL as the production database. The backend owns authentication, authorization, validation, business rules, audit events, file operations, and scheduled in-app notifications. Docker Compose runs the web application, API, database, and backup volume.

**Tech Stack:** React, TypeScript, Vite, React Router, TanStack Query, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, pytest, Vitest, Playwright, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-11-30-ai-account-management-design.md`

## Global Constraints

- The first release is an internal web system for approximately 20 users.
- The first release includes email and password login and reserves an integration boundary for enterprise SSO.
- The first release does not store AI account passwords, verification codes, API keys, or payment card information.
- Employees can view complete account identifiers for accounts with an active assignment to themselves.
- Administrators can view and manage all data.
- Monthly, quarterly, and annual fees are normalized to monthly cost.
- Fees support common currencies, with CNY as the default display and reporting currency.
- Currency conversion uses administrator-maintained exchange rates and exchange-rate dates.
- All timestamps use the Asia/Shanghai timezone for display and recording.
- Reminders are in-app in the first release and target administrators and relevant responsible users.
- The first release includes Excel import and export for tools, employees, accounts, subscriptions, devices, and assignments.
- The first release provides administrator-controlled manual database backup and restore.
- Important entities are archived or deactivated instead of physically deleted.
- ORM models are defined under `apps/api/app/models/` and are kept separate from routes and services.
- API inputs use Pydantic validation and database queries use parameterized ORM queries.
- React components use Tailwind classes or CSS Modules and do not use inline style objects.

## Review Focus

- An employee with several active assignments can only see those accounts and related devices, including after an assignment ends.
- A shared account can have multiple employees and devices while retaining one responsible owner and complete audit history.
- A yearly or quarterly subscription with a non-CNY currency produces the expected monthly CNY amount using the stored rate and rate date.
- A duplicate Excel import previews differences and applies changes only after administrator confirmation.
- A restore or export operation is restricted to administrators and creates an audit event with the operation scope.

### Task 1: Repository and application skeleton

**Files:**
- Create: `apps/api/pyproject.toml`
- Create: `apps/api/app/main.py`
- Create: `apps/api/app/core/config.py`
- Create: `apps/api/tests/test_health.py`
- Create: `apps/web/package.json`
- Create: `apps/web/src/main.tsx`
- Create: `apps/web/src/app/router.tsx`
- Create: `apps/web/src/pages/HealthPage.tsx`
- Create: `infra/docker-compose.yml`
- Create: `.env.example`
- Create: `README.md`

**Interfaces:**
- Produces `GET /api/health` with `{ "status": "ok" }`.
- Produces a web shell with a route that can load the health response.
- Produces a Docker Compose development environment with API, web, and PostgreSQL services.

- [ ] **Step 1: Write the failing API health test**

  Add `test_health_returns_ok` using the FastAPI test client and assert HTTP 200 plus the exact status payload.

- [ ] **Step 2: Run the API test to verify it fails**

  Run `pytest apps/api/tests/test_health.py -v`.

- [ ] **Step 3: Implement the API and web skeleton**

  Configure application settings through environment variables, expose the health route, configure the Vite client, and add the initial Docker Compose services.

- [ ] **Step 4: Run the API test and start the stack**

  Run `pytest apps/api/tests/test_health.py -v` and `docker compose -f infra/docker-compose.yml config`.

- [ ] **Step 5: Commit**

  Commit with `chore: scaffold internal web application`.

### Task 2: Authentication and role-based authorization

**Files:**
- Create: `apps/api/app/auth/schemas.py`
- Create: `apps/api/app/auth/service.py`
- Create: `apps/api/app/auth/router.py`
- Create: `apps/api/app/auth/dependencies.py`
- Create: `apps/api/tests/auth/test_login.py`
- Create: `apps/api/tests/auth/test_permissions.py`
- Create: `apps/web/src/features/auth/api.ts`
- Create: `apps/web/src/features/auth/AuthProvider.tsx`
- Create: `apps/web/src/pages/LoginPage.tsx`

**Interfaces:**
- Produces `POST /api/auth/login`.
- Produces `GET /api/auth/me`.
- Produces `require_user()` and `require_admin()` dependencies for protected routes.
- Defines roles `admin` and `employee`.

- [ ] **Step 1: Write failing tests**

  Cover successful login, invalid credentials, employee access to `/api/auth/me`, employee rejection from an admin-only route, and password hashing without storing the plaintext password.

- [ ] **Step 2: Run the tests to verify they fail**

  Run `pytest apps/api/tests/auth -v`.

- [ ] **Step 3: Implement authentication**

  Add the user table, password hashing, secure session or HttpOnly token handling, login route, current-user route, and role dependencies.

- [ ] **Step 4: Add login UI and rerun tests**

  Add the login page, auth provider, protected route handling, and run `pytest apps/api/tests/auth -v`.

- [ ] **Step 5: Commit**

  Commit with `feat: add authentication and role authorization`.

### Task 3: Core schema, migrations, persistent sessions, and account relationships

**Files:**
- Create: `apps/api/app/db/base.py`
- Create: `apps/api/app/db/session.py`
- Create: `apps/api/app/models/tool.py`
- Modify: `apps/api/app/models/user.py`
- Create: `apps/api/app/models/account.py`
- Create: `apps/api/app/models/subscription.py`
- Create: `apps/api/app/models/device.py`
- Create: `apps/api/app/models/assignment.py`
- Create: `apps/api/app/models/lifecycle_task.py`
- Create: `apps/api/app/models/request.py`
- Create: `apps/api/app/models/renewal.py`
- Create: `apps/api/app/models/notification.py`
- Create: `apps/api/app/models/audit.py`
- Create: `apps/api/app/models/session.py`
- Modify: `apps/api/app/auth/service.py`
- Modify: `apps/api/app/auth/dependencies.py`
- Create: `apps/api/alembic/versions/001_initial_schema.py`
- Create: `apps/api/tests/models/test_relationships.py`

**Interfaces:**
- Produces SQLAlchemy models and Alembic migration for all entities in the design specification.
- Produces active assignment queries for employee-scoped account visibility.
- Produces archive and deactivate fields for important entities.
- Connects authentication to the database User model and persistent session records.

- [ ] **Step 1: Write failing relationship tests**

  Cover one account assigned to multiple employees and devices, one employee assigned to multiple accounts, ended assignments being excluded, renewal records preserving historical dates and amounts, session records surviving service reload, and inactive users being rejected.

- [ ] **Step 2: Run the tests to verify they fail**

  Run `pytest apps/api/tests/models/test_relationships.py -v`.

- [ ] **Step 3: Implement models and migration**

  Define foreign keys, indexes, unique constraints, status values, timezone-aware timestamps, archived fields, and the initial Alembic migration. Replace in-memory user and session lookup with database-backed records while preserving the existing auth endpoint contracts.

- [ ] **Step 4: Run migration and tests**

  Run `alembic upgrade head` against the test database and `pytest apps/api/tests/models/test_relationships.py -v`.

- [ ] **Step 5: Commit**

  Commit with `feat: add account management data model`.

### Task 4: Account, people, device, subscription, and assignment APIs

**Files:**
- Create: `apps/api/app/features/accounts/schemas.py`
- Create: `apps/api/app/features/accounts/service.py`
- Create: `apps/api/app/features/accounts/router.py`
- Create: `apps/api/app/features/people/router.py`
- Create: `apps/api/app/features/devices/router.py`
- Create: `apps/api/app/features/subscriptions/service.py`
- Create: `apps/api/app/features/subscriptions/router.py`
- Create: `apps/api/tests/features/test_account_api.py`
- Create: `apps/api/tests/features/test_scoped_visibility.py`

**Interfaces:**
- Produces CRUD APIs for tools, users, accounts, subscriptions, devices, assignments, and renewal history.
- Produces employee-scoped account responses with complete identifiers for active assignments.
- Produces administrator-only mutation endpoints.

- [ ] **Step 1: Write failing API tests**

  Cover account creation, assignment creation, employee-scoped listing, administrator listing, assignment ending, and renewal-history creation.

- [ ] **Step 2: Run the tests to verify they fail**

  Run `pytest apps/api/tests/features/test_account_api.py apps/api/tests/features/test_scoped_visibility.py -v`.

- [ ] **Step 3: Implement services and routes**

  Put visibility checks in backend services, validate assignment dates, require a responsible owner for shared accounts, and write audit events for all mutations.

- [ ] **Step 4: Run the tests to verify they pass**

  Run the same pytest command and inspect the API schema for the documented response fields.

- [ ] **Step 5: Commit**

  Commit with `feat: add account and assignment APIs`.

### Task 5: Multi-currency cost calculation and alerts

**Files:**
- Create: `apps/api/app/features/billing/calculation.py`
- Create: `apps/api/app/features/billing/router.py`
- Create: `apps/api/app/features/alerts/service.py`
- Create: `apps/api/app/features/alerts/router.py`
- Create: `apps/api/tests/features/test_billing.py`
- Create: `apps/api/tests/features/test_alerts.py`
- Create: `apps/web/src/features/dashboard/DashboardPage.tsx`
- Create: `apps/web/src/features/billing/CostReportPage.tsx`

**Interfaces:**
- Produces `calculate_monthly_cost(amount, billing_cycle)`.
- Produces `convert_to_cny(amount, currency, exchange_rate)`.
- Produces dashboard aggregates and in-app notifications.

- [ ] **Step 1: Write failing calculation tests**

  Assert monthly, quarterly, and annual normalization, default CNY behavior, conversion of USD and EUR using the stored exchange rate and rate date, company totals counting each subscription once, and equal shared-account allocation across active users.

- [ ] **Step 2: Run the tests to verify they fail**

  Run `pytest apps/api/tests/features/test_billing.py -v`.

- [ ] **Step 3: Implement billing and alert services**

  Preserve original amount and currency, calculate monthly original-currency cost, calculate monthly CNY cost, store exchange-rate metadata, calculate shared-account allocation without inflating company totals, generate alerts for 30, 14, and 3 days before renewal, 60-day inactivity, missing owner, and employee offboarding risk, and create duplicate-purchase candidates from overlapping accounts with matching tool, plan, and responsible-owner signals.

- [ ] **Step 4: Run billing and alert tests**

  Run `pytest apps/api/tests/features/test_billing.py apps/api/tests/features/test_alerts.py -v`.

- [ ] **Step 5: Commit**

  Commit with `feat: add multi-currency billing and alerts`.

### Task 6: Lifecycle tasks and employee requests

**Files:**
- Create: `apps/api/app/features/workflows/service.py`
- Create: `apps/api/app/features/workflows/router.py`
- Create: `apps/api/tests/features/test_lifecycle_workflows.py`
- Create: `apps/api/tests/features/test_account_requests.py`
- Create: `apps/web/src/features/workflows/TaskCenterPage.tsx`
- Create: `apps/web/src/features/workflows/RequestForm.tsx`

**Interfaces:**
- Produces task APIs for onboarding, offboarding, renewal, handoff, and deactivation.
- Produces employee request APIs for account problems and change requests.
- Produces task generation when an employee is marked inactive.

- [ ] **Step 1: Write failing workflow tests**

  Cover onboarding task creation, offboarding task generation for active assignments, shared-account password-change task generation, request submission by employees, administrator assignment, completion, and audit entries.

- [ ] **Step 2: Run the tests to verify they fail**

  Run `pytest apps/api/tests/features/test_lifecycle_workflows.py apps/api/tests/features/test_account_requests.py -v`.

- [ ] **Step 3: Implement workflows and request handling**

  Define status transitions, responsible users, due dates, processing notes, and automatic closure of assignments after offboarding tasks are completed. Shared-account password-change tasks store the account, responsible person, completion result, and external password-management reference without storing a password.

- [ ] **Step 4: Run the tests and verify UI flows**

  Run the same pytest command and test the employee request form and administrator task center with the seeded accounts.

- [ ] **Step 5: Commit**

  Commit with `feat: add lifecycle tasks and account requests`.

### Task 7: Import, export, backup, restore, and audit UI

**Files:**
- Create: `apps/api/app/features/import_export/templates.py`
- Create: `apps/api/app/features/import_export/service.py`
- Create: `apps/api/app/features/import_export/router.py`
- Create: `apps/api/app/features/backups/service.py`
- Create: `apps/api/app/features/backups/router.py`
- Create: `apps/api/tests/features/test_import_export.py`
- Create: `apps/api/tests/features/test_backup_permissions.py`
- Create: `apps/web/src/features/settings/ImportExportPage.tsx`
- Create: `apps/web/src/features/settings/AuditLogPage.tsx`

**Interfaces:**
- Produces Excel templates and import preview for tools, employees, accounts, subscriptions, devices, and assignments.
- Produces administrator-only export, backup, and restore endpoints.
- Produces audit-log filtering by operator, entity, and date.

- [ ] **Step 1: Write failing import, permission, and audit tests**

  Cover valid import, missing references, duplicate preview, administrator confirmation, employee rejection, export audit entry, backup audit entry, and restore confirmation requirements.

- [ ] **Step 2: Run the tests to verify they fail**

  Run `pytest apps/api/tests/features/test_import_export.py apps/api/tests/features/test_backup_permissions.py -v`.

- [ ] **Step 3: Implement import/export and backup services**

  Validate the complete import batch before applying updates, return row-level errors, preserve original values, write exports to controlled storage, and protect restore operations with administrator authorization and explicit confirmation.

- [ ] **Step 4: Run tests and verify sample files**

  Run the same pytest command and verify generated Excel files open with the required sheets and headers.

- [ ] **Step 5: Commit**

  Commit with `feat: add data import export and backup controls`.

### Task 8: Complete frontend, end-to-end verification, and delivery materials

**Files:**
- Create: `apps/web/src/layouts/AppLayout.tsx`
- Create: `apps/web/src/pages/AccountsPage.tsx`
- Create: `apps/web/src/pages/AccountDetailPage.tsx`
- Create: `apps/web/src/pages/PeoplePage.tsx`
- Create: `apps/web/src/pages/DevicesPage.tsx`
- Create: `apps/web/src/pages/SettingsPage.tsx`
- Create: `apps/web/tests/account-visibility.spec.ts`
- Create: `apps/web/tests/admin-workflow.spec.ts`
- Create: `docs/user-guide.md`
- Create: `docs/demo-script.md`
- Create: `docs/process/production-log.md`
- Create: `docs/process/requirements-review.md`
- Modify: `README.md`

**Interfaces:**
- Produces the complete browser workflow for administrator and employee roles.
- Produces a seeded demo environment with representative personal and shared accounts.
- Produces user-facing documentation and an eight-to-ten-minute demonstration script.

- [ ] **Step 1: Write failing browser tests**

  Cover employee login and account visibility, administrator account creation, shared-account assignment, renewal display in CNY, offboarding task completion, and rejected employee access to administrator pages.

- [ ] **Step 2: Run browser tests to verify expected failures**

  Run `npm --prefix apps/web run test:e2e`.

- [ ] **Step 3: Implement the complete frontend**

  Add shared layout, tables, forms, detail tabs, filters, charts, notification panel, task center, request form, import preview, audit view, and role-aware navigation.

- [ ] **Step 4: Run all verification commands**

  Run API unit tests, frontend unit tests, browser tests, `docker compose -f infra/docker-compose.yml config`, and a production frontend build.

- [ ] **Step 5: Prepare the delivery materials**

  Add seeded demo data, document local and Docker deployment, capture screenshots for the three required material sections, record prompts and important changes in `docs/process/production-log.md`, and record the final demonstration flow.

- [ ] **Step 6: Commit**

  Commit with `feat: complete ai account management application`.

## Verification Checklist

- [ ] Administrator can create and edit tools, accounts, subscriptions, employees, devices, assignments, tasks, requests, and exchange rates.
- [ ] Employee can see only active assignments and related devices.
- [ ] Shared accounts show all active users and one responsible owner.
- [ ] Monthly cost calculations preserve original currency and report CNY conversion.
- [ ] Renewal, inactivity, missing-owner, and offboarding-risk alerts appear in the application.
- [ ] Onboarding and offboarding tasks can be assigned and completed.
- [ ] Excel import validates references, previews duplicates, and records the confirmed result.
- [ ] Export, backup, and restore are administrator-only and auditable.
- [ ] Passwords, API keys, verification codes, and payment card information never enter the database.
- [ ] The demo environment can be started through Docker Compose and the README explains recovery.


## 首版业务验收补充

| 情境 | 可核对的结果 |
| --- | --- |
| 开户名义与经办人不同 | 台账分别记录注册名义（个人或公司）、办理开通的人、当前负责人。修改负责人保留原注册名义。 |
| 新员工报到 | 管理员按岗位维护工具清单，为新人逐项选择开通、分配现有账号或跳过并说明原因。重复打开同一次入职流程沿用原清单。 |
| 一个人离开共享账号 | 离职生效立即停用本系统登录；逐号记录移除访问、设备退出和外部改密结果，交接记录分别保存经办人、接收人和时间，其他成员继续使用。 |
| 已解绑仍付费 | 清单保留离职时的订阅快照；管理员按项确认已停续费、继续使用并移交、或待核实。解绑后仍未处置的付费订阅持续提醒。 |
| 盘点闲置 | 付费且零有效使用人立即列出；有使用人但超过 60 天未确认的标为待核实。使用和扣款结论以人工确认或登记账单为依据。 |
| 核对费用 | 月均预算和当月登记实付分列。年付 1200 元的月均成本为 100 元，付款月实付为 1200 元。无人使用的成本列为未分配，人员分摊加未分配应等于公司总额。 |
| 三格交付 | 制作思路保存起初判断；制作过程逐次保存用户发给 AI 的原话、调整原因和对应截图；产物填入可播放的最终录屏和可访问的 GitHub 仓库链接。用虚构账号演示。 |

