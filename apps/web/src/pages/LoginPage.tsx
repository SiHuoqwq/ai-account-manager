import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../features/auth/AuthProvider";
import { Brand } from "../layouts/AppLayout";
export function LoginPage() {
  const { login, loading } = useAuth(),
    navigate = useNavigate();
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    document.documentElement.lang = "zh-CN";
    document.title = "登录 · AI 账号管理";
  }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      await login(
        String(data.get("email")).trim(),
        String(data.get("password")),
      );
      navigate("/", { replace: true });
    } catch {
      setError("登录失败，请检查邮箱、密码及网络连接。");
      setBusy(false);
    }
  }
  return (
    <main className="ledger-login">
      <div className="ledger-login-art">
        <Brand />
        <div className="ledger-orbit" aria-hidden="true">
          <i />
          <i />
          <i />
          <b>AI</b>
        </div>
        <div className="ledger-login-caption">账号 · 人员 · 设备</div>
      </div>
      <div className="ledger-entry">
        <form onSubmit={submit}>
          <h1>登录工作空间</h1>
          <p>使用公司分配的邮箱和密码登录。</p>
          <label>
            工作邮箱
            <input
              type="email"
              name="email"
              autoComplete="username"
              placeholder="name@company.com"
              required
            />
          </label>
          <label>
            登录密码
            <input
              type="password"
              name="password"
              autoComplete="current-password"
              required
            />
          </label>
          {error && (
            <p className="ledger-error" role="alert">
              {error}
            </p>
          )}
          <button disabled={busy || loading} className="ledger-primary">
            {busy ? "正在登录…" : "登录"}
          </button>
        </form>
      </div>
    </main>
  );
}
