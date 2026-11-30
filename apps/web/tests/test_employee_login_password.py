"""Run with pytest after installing the API, web dependencies and Playwright Chromium.

Set PLAYWRIGHT_CHANNEL to use a locally installed browser (e.g. msedge).
The test runs its own Vite and FastAPI servers against a temporary SQLite database.
"""
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from openpyxl import Workbook
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[3]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for_health(url, process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError("Test server exited before becoming ready")
        try:
            with urlopen(url + "/api/health", timeout=1) as response:
                if json.load(response)["status"] == "ok":
                    return
        except (URLError, TimeoutError):
            time.sleep(.1)
    raise RuntimeError("Test server did not become ready")


def login(page, url, email, password):
    page.goto(url + "/login")
    page.get_by_label("工作邮箱").fill(email)
    page.get_by_label("登录密码").fill(password)
    page.get_by_role("button", name="登录", exact=True).click()
    page.wait_for_url(lambda current: not current.endswith("/login"))


def set_password(admin, row, password):
    row.get_by_role("button", name="设置本系统登录密码").click()
    dialog = admin.get_by_role("dialog")
    expect(dialog).to_contain_text("第三方平台密码由对应平台管理")
    dialog.locator('[name="password"]').fill(password)
    dialog.get_by_label("确认新密码").fill(password)
    dialog.get_by_role("button", name="确认保存").click()
    expect(dialog).to_have_count(0)


def test_excel_employee_login_password(tmp_path):
    db_file = tmp_path / "accounts.sqlite"
    admin_email = "admin@example.com"
    employee_email = "imported@example.com"
    admin_password, initial, replacement = (secrets.token_urlsafe(20) for _ in range(3))
    env = dict(os.environ, DATABASE_URL="sqlite:///" + db_file.as_posix(),
               AI_DATA_STORAGE=str(tmp_path / "storage"), AI_MANAGER_BOOTSTRAP_USERS=json.dumps([
                   {"email": admin_email, "role": "admin", "password": admin_password}]))
    api_dir = ROOT / "apps/api"
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=api_dir, env=env, check=True)
    with ExitStack() as stack:
        def start(cmd, cwd):
            process = subprocess.Popen(cmd, cwd=cwd, env=env)
            stack.callback(process.wait)
            stack.callback(process.terminate)
            return process

        api_port = free_port()
        api_url = f"http://127.0.0.1:{api_port}"
        backend = start([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(api_port)], api_dir)
        wait_for_health(api_url, backend)
        web_port = free_port()
        url = f"http://127.0.0.1:{web_port}"
        vite_script = (
            "import {createServer} from 'vite';"
            "const server = await createServer({server:" +
            json.dumps({"host": "127.0.0.1", "port": web_port, "strictPort": True,
                        "proxy": {"/api": api_url}}) + "}); await server.listen();"
        )
        web = start(["node", "--input-type=module", "-e", vite_script], ROOT / "apps/web")
        wait_for_health(url, web)
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(channel=os.environ.get("PLAYWRIGHT_CHANNEL"))
        stack.callback(browser.close)
        admin, employee = browser.new_page(), browser.new_page()
        login(admin, url, admin_email, admin_password)
        workbook = Workbook()
        workbook.active.title = "员工"
        workbook.active.append(["编号", "邮箱"])
        workbook.active.append([50, employee_email])
        excel = tmp_path / "employee.xlsx"
        workbook.save(excel)
        admin.goto(url + "/settings")
        admin.get_by_label("选择 Excel 文件").set_input_files(excel)
        admin.get_by_role("button", name="预览差异").click()
        admin.get_by_role("button", name="确认导入").click()
        expect(admin.get_by_role("status")).to_contain_text("已写入 1 条")

        endpoint = url + "/api/people/50/login-password"
        credentials = {"email": employee_email, "password": initial}
        assert employee.request.post(url + "/api/auth/login", data=credentials).status == 401
        assert admin.request.put(endpoint, data={"password": "short"}).status == 422
        admin.goto(url + "/people")
        row = admin.get_by_role("row").filter(has_text=employee_email)
        set_password(admin, row, initial)
        login(employee, url, employee_email, initial)
        expect(employee.get_by_role("heading", name="我的账号")).to_be_visible()
        assert employee.request.put(endpoint, data={"password": replacement}).status == 403
        second = browser.new_page()
        assert second.request.post(url + "/api/auth/login", data=credentials).ok
        set_password(admin, row, replacement)
        for session in [employee, second]:
            assert session.request.get(url + "/api/auth/me").status == 401
        assert employee.request.post(url + "/api/auth/login", data=credentials).status == 401
        login(employee, url, employee_email, replacement)
        assert admin.request.get(url + "/api/auth/me").ok
        with sqlite3.connect(db_file) as db:
            stored, = db.execute("select password_hash from users where id=50").fetchone()
            assert stored.startswith("pbkdf2_sha256$") and replacement not in stored
            audits = db.execute(
                "select actor_user_id, summary, before_data, after_data from audit_logs "
                "where action='reset_login_password' and entity_type='user' and entity_id=50"
            ).fetchall()
            assert len(audits) == 2
            assert all(actor and summary == "设置本系统登录密码" and before in (None, "null")
                       and after in (None, "null") for actor, summary, before, after in audits)
