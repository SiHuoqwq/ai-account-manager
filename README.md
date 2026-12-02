# AI 账号管理软件

供约 20 人团队使用的内部 Web 应用。管理员可以从一个账号查到使用人、登录设备、套餐、续费和交接记录，也可以从员工反查其名下的账号。员工登录后可以查看自己的账号、确认使用情况和提交申请。

[三格项目说明](docs/项目提交.md) · [演示录屏](docs/demo/演示.mp4) · [完整界面截图](docs/demo/README.md) · [原始需求与增强理由](docs/process/requirements-review.md)

![浅蓝主题的管理员工作总览](docs/demo/管理首页.png)

### 开始使用

**[下载 Windows 64 位离线包（约 23 MB）](https://github.com/SiHuoqwq/ai-account-manager/raw/refs/heads/main/downloads/ai-account-manager-windows-x64.zip)**。完整解压后双击 `启动账号管理.cmd`，浏览器会自动打开。首次启动会建立含 4 位成员、5 个账号、3 台设备和 5 项订阅的本地演示台账。用 `data/首次登录.txt` 中的账号密码登录，即可查看人员详情、共享账号费用分摊和中文提醒。

也可以让有本机终端权限的 AI 在解压目录运行 `启动账号管理.cmd --no-browser`，检查 `/api/health` 并返回本地网址。完整步骤见包内《启动说明.txt》。

- **从源码运行 Windows 演示**，按下方 Windows demo with SQLite 的两个 PowerShell 命令块启动后端和前端。首次初始化会在本机终端显示随机演示密码。分别用管理员 `admin@example.com` 和员工 `lin@example.com` 登录，即可体验两个角色。
- **在公司内网部署**，使用下方 Docker Compose 步骤。PostgreSQL 保存公司台账，后台服务每小时生成提醒。管理员通过终端初始化，再到「人员管理」添加成员。
- **核对费用**，先在「账号台账」登记套餐和原币，再到「费用报表」看人民币月均预算。付款后登记续费，报表会另列付款月实付。历史外币付款缺少汇率时单独提示。
- **办理离职**，在「任务中心」选择员工并发起离职，按账号处理回收、设备退出、共享改密和订阅移交。管理员在对应 AI 平台操作后回填处理结果。

Internal web application for managing AI tool accounts, subscriptions, employees, devices, assignments, and lifecycle work. Store account identifiers and management metadata here. Keep provider passwords, verification codes, API keys, and payment card details in their designated systems.

## Internal deployment with Docker Compose

Run the commands from the repository root with Docker Engine and Compose v2. Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD` to a unique nonempty value before starting. Keep the single quotes around passwords containing `$`. PostgreSQL uses this value when initializing a fresh data volume. For an existing volume, supply the current database password.

```sh
docker compose --env-file .env -f infra/docker-compose.yml config --quiet
docker compose --env-file .env -f infra/docker-compose.yml up --build --wait
docker compose --env-file .env -f infra/docker-compose.yml ps
```

Open [the web UI](http://127.0.0.1:8080). [The health endpoint](http://127.0.0.1:8080/api/health) returns `{"status":"ok"}`. Only the web port is published. Caddy serves the compiled React files and forwards `/api` requests to FastAPI on the same origin. The API waits for PostgreSQL, runs `alembic upgrade head`, then starts Uvicorn. To diagnose startup, run `docker compose --env-file .env -f infra/docker-compose.yml logs db api web`.

After API readiness, the `alerts` service runs `python -m app.features.alerts.run --interval-seconds 3600`. It generates reminders immediately and repeats one hour after each completed pass. Inspect its output with `docker compose --env-file .env -f infra/docker-compose.yml logs alerts`.

For a fresh internal deployment, create the first administrator interactively. Enter the email address and password at the prompts. Using this command again with the same email updates that account.

```sh
docker compose --env-file .env -f infra/docker-compose.yml exec api python -c "from getpass import getpass; from app.auth.service import add_user; add_user(input('Admin email: ').strip(), getpass('Admin password: '), 'admin')"
```

For a dedicated **empty demo database**, run the following in place of creating an administrator. The seed command prints the fictional accounts and generated password.

```sh
docker compose --env-file .env -f infra/docker-compose.yml exec api python -m app.demo
```

The HTTP listener defaults to loopback. For access from employee browsers, put your internal HTTPS reverse proxy in front of it. Set `WEB_BIND` and `WEB_PORT` if that proxy requires a different listener.

## Backups and recovery

Compose stores PostgreSQL data in the `postgres_data` volume and application backup files in the separate `backups` volume mounted at `/app/backups`. Ordinary `docker compose down` preserves both. Adding `-v` removes both. Keep an off-host copy for host recovery.

To save a full PostgreSQL archive, run these commands from the repository root. Give each archive a distinct filename.

```sh
docker compose --env-file .env -f infra/docker-compose.yml exec -u postgres db pg_dump -U ai_manager -d ai_manager -Fc -f /tmp/ai-manager-001.dump
docker compose --env-file .env -f infra/docker-compose.yml exec -u postgres db pg_restore --list /tmp/ai-manager-001.dump
docker compose --env-file .env -f infra/docker-compose.yml cp db:/tmp/ai-manager-001.dump ./ai-manager-001.dump
```

To recover into a **fresh deployment with empty volumes**, use the application version that created the archive. From its repository root, place the archive at `./ai-manager-001.dump`, configure its `.env`, and run the following. Starting the API after the restore applies any pending migrations.

```sh
docker compose --env-file .env -f infra/docker-compose.yml up -d --wait db
docker compose --env-file .env -f infra/docker-compose.yml cp ./ai-manager-001.dump db:/tmp/recovery.dump
docker compose --env-file .env -f infra/docker-compose.yml exec db pg_restore --exit-on-error --single-transaction --no-owner -U ai_manager -d ai_manager /tmp/recovery.dump
docker compose --env-file .env -f infra/docker-compose.yml up --build --wait
```

A PostgreSQL archive contains the database. To retain previously saved application backup files as well, copy the contents of `/app/backups` off-host separately.

## Windows demo with SQLite

Use PowerShell, Python 3.11+ and Node.js 22.12+ (22.x). The following commands put Python dependencies, npm packages, demo data, and backup files inside this checkout. You can substitute the path to your local Python executable for `py -3`.

In the first terminal, from the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ./apps/api
Set-Location apps/api
New-Item -ItemType Directory -Force ./data | Out-Null
$env:DATABASE_URL = 'sqlite:///./data/demo.sqlite3'
$env:AI_DATA_STORAGE = (Join-Path (Get-Location) 'data/private')
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m app.demo
..\..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run `app.demo` once per fresh database. Keep its printed password for subsequent logins as `admin@example.com` (administrator) or `lin@example.com` (employee). For later launches, set the same working directory and environment variables, apply migrations, and start Uvicorn.

In a second terminal, from the repository root:

```powershell
Set-Location apps/web
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the local demo](http://127.0.0.1:5173). Vite sends `/api` requests to the local API on port 8000. Stop both processes with Ctrl+C.

## API tests

From the repository root, using the same project-local virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install "./apps/api[test]"
.\.venv\Scripts\python.exe -m pytest apps/api/tests
```

