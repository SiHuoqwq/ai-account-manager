import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../features/auth/AuthProvider";
import "./ledger.css";

export function Brand() {
  return (
    <div className="ledger-brand">
      <i aria-hidden="true">A</i>
      <strong>AI 账号管理</strong>
    </div>
  );
}
const sections = [
  {
    title: "工作空间",
    items: [
      ["/", "工作总览", "◫"],
      ["/notifications", "消息提醒", "◉"],
      ["/tasks", "任务中心", "☷"],
    ],
  },
  {
    title: "资源管理",
    items: [
      ["/accounts", "账号台账", "▤"],
      ["/people", "人员管理", "♧"],
      ["/devices", "设备管理", "▣"],
    ],
  },
  {
    title: "管理工具",
    items: [
      ["/tools", "工具目录", "◇"],
      ["/billing", "费用报表", "▥"],
      ["/settings", "数据与设置", "⚙"],
    ],
  },
];
export function AppLayout() {
  const [leaving, setLeaving] = useState(false),
    [error, setError] = useState("");
  const { user, logout } = useAuth(),
    admin = user?.role === "admin";
  const { pathname } = useLocation();
  const [opened, setOpened] = useState(false);
  const visible = sections.map((group) => ({
    ...group,
    items: group.items
      .filter(
        ([path]) =>
          admin ||
          ["/notifications", "/tasks", "/accounts", "/devices", "/people"].includes(path),
      )
      .map(([path, label, icon]) => [
        !admin && path === "/people" ? "/people/me" : path,
        !admin && path === "/accounts"
          ? "我的账号"
          : !admin && path === "/devices"
            ? "我的设备"
            : !admin && path === "/people" ? "我的详情" : label,
        icon,
      ]),
  }));
  const current =
    visible
      .flatMap((g) => g.items)
      .find(
        ([path]) =>
          path === pathname ||
          (path !== "/" && pathname.startsWith(path + "/")),
      )?.[1] || "工作空间";
  useEffect(() => {
    document.documentElement.lang = "zh-CN";
    document.title = current + " · AI 账号管理";
    setOpened(false);
  }, [pathname, current]);
  return (
    <div className="ledger-shell">
      <aside className={opened ? "open" : ""}>
        <Brand />
        <nav aria-label="主导航">
          {visible
            .filter((g) => g.items.length > 0)
            .map((g) => (
              <section key={g.title}>
                <h2>{g.title}</h2>
                {g.items.map(([path, label, icon]) => (
                  <NavLink
                    key={path}
                    end={path === "/"}
                    to={path}
                    onClick={() => setOpened(false)}
                  >
                    <i aria-hidden="true">{icon}</i>
                    {label}
                  </NavLink>
                ))}
              </section>
            ))}
        </nav>
        <div className="ledger-user">
          <span className="ledger-avatar">{admin ? "管" : "员"}</span>
          <div>
            <b>{admin ? "管理员" : "员工"}</b>
            <small>{user?.email}</small>
          </div>
        </div>
      </aside>
      <div className="ledger-body">
        <header className="ledger-top">
          <button
            className="menu"
            aria-expanded={opened}
            onClick={() => setOpened(!opened)}
          >
            菜单
          </button>
          <span>
            工作空间 <em>/</em> <b>{current}</b>
          </span>
          {error && <span role="alert">{error}</span>}
          <button
            className="ledger-logout"
            disabled={leaving}
            onClick={async () => {
              setLeaving(true);
              try {
                await logout();
              } catch {
                setError("退出失败，请重试。");
                setLeaving(false);
              }
            }}
          >
            {leaving ? "正在退出…" : "退出登录"}
          </button>
        </header>
        <Outlet key={user?.email} />
      </div>
    </div>
  );
}
