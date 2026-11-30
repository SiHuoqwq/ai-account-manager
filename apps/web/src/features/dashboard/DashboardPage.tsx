import { Children, useEffect, useState } from "react";
import { useAuth } from "../auth/AuthProvider";

type Dashboard = {
  account_count: number;
  monthly_cny_cost: string;
  registered_monthly_payments_cny: string;
  missing_payment_exchange_rate_count: number;
  idle_subscriptions: Array<{ subscription_id: number }>;
  by_person: Array<{ user_id: number; user_name: string; allocated_cost_cny: string; missing_exchange_rate_count: number }>;
  by_tool: Array<{ tool_id: number; tool_name: string; monthly_cny_cost: string; missing_exchange_rate_count: number }>;
  allocated_employee_cost_cny: string;
  unallocated_cost_cny: string;
  missing_exchange_rate_count: number;
  renewal_queue: Array<{ subscription_id: number; next_renewal_date: string; days_until_renewal: number }>;
  inactive_subscriptions: Array<{ subscription_id: number }>;
  missing_owners: Array<{ account_id: number; registered_name: string }>;
  duplicate_candidates: Array<{ subscription_ids: number[]; plan_name: string }>;
  offboarding_risks: Array<{ assignment_id?: number; task_id?: number; subscription_id?: number; account_id: number; user_id: number }>;
};

const cardStyle = { background: "#13232a", border: "1px solid #29434a", borderRadius: 16, padding: 20 };

export function DashboardPage() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [generationStatus, setGenerationStatus] = useState("");

  async function confirmUse(id: number) {
    try {
      const response = await fetch(`/api/alerts/subscriptions/${id}/confirm-use`, { method: "POST", credentials: "include" });
      if (!response.ok) throw new Error();
      setDashboard(current => current && ({
        ...current,
        inactive_subscriptions: current.inactive_subscriptions.filter(item => item.subscription_id !== id),
      }));
      setGenerationStatus(`已记录订阅 #${id} 的使用确认`);
    } catch {
      setGenerationStatus("使用确认保存失败，请刷新后重试");
    }
  }

  async function reviewDuplicate(ids: number[], decision: "duplicate" | "retain") {
    try {
      const response = await fetch(`/api/alerts/duplicates/${ids.join("/")}?decision=${decision}`, { method: "POST", credentials: "include" });
      if (!response.ok) throw new Error();
      setDashboard(current => current && ({
        ...current,
        duplicate_candidates: current.duplicate_candidates.filter(item => item.subscription_ids.join("/") !== ids.join("/")),
      }));
      setGenerationStatus("已保存重复购买核实结果");
    } catch {
      setGenerationStatus("核实结果保存失败，请刷新后重试");
    }
  }

  async function generateAlerts() {
    setGenerationStatus("正在生成提醒…");
    try {
      const response = await fetch("/api/alerts/generate", { method: "POST", credentials: "include" });
      if (!response.ok) throw new Error("无法生成提醒");
      const result = await response.json() as { notifications: unknown[] };
      setGenerationStatus(`已生成 ${result.notifications.length} 条新通知`);
    } catch {
      setGenerationStatus("无法生成提醒");
    }
  }

  useEffect(() => {
    fetch("/api/dashboard", { credentials: "include" })
      .then((response) => {
        if (!response.ok) throw new Error("无法加载管理首页");
        return response.json() as Promise<Dashboard>;
      })
      .then(setDashboard)
      .catch((reason: Error) => setError(reason.message));
  }, []);

  if (error) return <main style={{ padding: 32, color: "#ffb4a2", background: "#0b1518", minHeight: "100vh" }}>{error}</main>;
  if (!dashboard) return <main style={{ padding: 32, color: "#b8ccd0", background: "#0b1518", minHeight: "100vh" }}>正在加载管理首页…</main>;

  return (
    <main style={{ minHeight: "100vh", padding: "48px 6vw", background: "#0b1518", color: "#e4f1f2", fontFamily: "'IBM Plex Mono', monospace" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "end", gap: 24, marginBottom: 36 }}>
        <div>
          <p style={{ color: "#8bd3c7", letterSpacing: "0.16em", fontSize: 12, margin: 0 }}>AI 账号管理</p>
          <h1 style={{ fontFamily: "'Bricolage Grotesque', sans-serif", fontSize: "clamp(2.2rem, 5vw, 4.5rem)", lineHeight: 0.95, margin: "12px 0 0", maxWidth: 640 }}>管理首页</h1>
        </div>
        <a href="/billing" style={{ color: "#0b1518", background: "#8bd3c7", borderRadius: 999, padding: "12px 18px", textDecoration: "none", fontWeight: 700, whiteSpace: "nowrap" }}>查看费用报表 ↗</a>
      </header>
      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 14, marginBottom: 14 }}>
        <div style={cardStyle}><span style={{ color: "#8da8ae", fontSize: 12 }}>有效账号</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>{dashboard.account_count}</strong></div>
        <div style={{ ...cardStyle, background: "#8bd3c7", color: "#0b1518" }}><span style={{ fontSize: 12 }}>月均预算（人民币）</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>¥{dashboard.monthly_cny_cost}</strong></div>
        <div style={cardStyle}><span style={{ color: "#8da8ae", fontSize: 12 }}>即将续费</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>{dashboard.renewal_queue.length}</strong></div>
        <div style={cardStyle}><span style={{ color: "#8da8ae", fontSize: 12 }}>离职风险</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>{dashboard.offboarding_risks.length}</strong></div>
      </section>
      <p>当月登记实付 ¥{dashboard.registered_monthly_payments_cny} {dashboard.missing_payment_exchange_rate_count > 0 && `（${dashboard.missing_payment_exchange_rate_count} 笔缺少汇率）`}</p>
      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 14 }}>
        <Panel title="按人员分摊"><List empty="暂无人员分摊">{dashboard.by_person.map((item) => <li key={item.user_id}>{item.user_name} · ¥{item.allocated_cost_cny}{item.missing_exchange_rate_count > 0 && "（部分汇率待补）"}</li>)}</List></Panel>
        <Panel title="按工具月均成本"><List empty="暂无工具费用">{dashboard.by_tool.map((item) => <li key={item.tool_id}>{item.tool_name} · ¥{item.monthly_cny_cost}{item.missing_exchange_rate_count > 0 && "（部分汇率待补）"}</li>)}</List></Panel>
        <Panel title="闲置付费订阅"><List empty="暂无闲置订阅">{dashboard.idle_subscriptions.map((item) => <li key={item.subscription_id}>订阅 #{item.subscription_id} · 无有效使用人</li>)}</List></Panel>
      </section>
      <p>人员分摊成本 ¥{dashboard.allocated_employee_cost_cny} · 未分配成本 ¥{dashboard.unallocated_cost_cny}</p>
      {dashboard.missing_exchange_rate_count > 0 && <p role="status">{dashboard.missing_exchange_rate_count} 个订阅缺少汇率，当前总额仅包含已知金额。</p>}
      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 14 }}>
        <Panel title="续费提醒"><List empty="暂无续费提醒">{dashboard.renewal_queue.map((item) => <li key={item.subscription_id}>订阅 #{item.subscription_id}<small>{item.days_until_renewal} 天 · {item.next_renewal_date}</small></li>)}</List></Panel>
        <Panel title="待核实与无负责人"><List empty="暂无待核实事项">{dashboard.missing_owners.map((item) => <li key={item.account_id}>无负责人 · {item.registered_name}<small>账号 #{item.account_id}</small></li>)}{dashboard.inactive_subscriptions.map((item) => <li key={item.subscription_id}>超过 60 天未确认<small>订阅 #{item.subscription_id}</small> <button onClick={() => confirmUse(item.subscription_id)}>已核实仍在使用</button></li>)}</List></Panel>
        <Panel title="疑似重复购买"><List empty="暂无疑似重复购买">{dashboard.duplicate_candidates.map((item, index) => <li key={index}>{item.plan_name}<small>订阅 #{item.subscription_ids.join(" / ")}</small> <button onClick={() => reviewDuplicate(item.subscription_ids, "duplicate")}>确认重复</button> <button onClick={() => reviewDuplicate(item.subscription_ids, "retain")}>保留两项</button></li>)}</List></Panel>
        <Panel title="离职风险"><List empty="暂无离职风险">{dashboard.offboarding_risks.map((item) => <li key={item.task_id ? `task-${item.task_id}` : `assignment-${item.assignment_id}`}>账号 #{item.account_id} · 人员 #{item.user_id} · {item.task_id ? `订阅 #${item.subscription_id} 待处置（任务 #${item.task_id}）` : "使用关系待回收"}</li>)}</List></Panel>
      </section>
      <p><button onClick={generateAlerts}>生成今日提醒</button> <a href="/notifications" style={{ color: "#8bd3c7" }}>查看通知</a> <span role="status">{generationStatus}</span></p>
    </main>
  );
}

export function NotificationsPage() {
  const { user } = useAuth();
  const [notifications, setNotifications] = useState<Array<{ id: number; notification_type: string; entity_type: string; entity_id: number; trigger_date: string; status: string }> | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    fetch("/api/notifications", { credentials: "include" })
      .then((response) => { if (!response.ok) throw new Error(); return response.json(); })
      .then(setNotifications).catch(() => setError(true));
  }, []);
  return <main style={{ padding: "48px 6vw", minHeight: "100vh", background: "#0b1518", color: "#e4f1f2" }}>
    {user?.role === "admin" && <a href="/" style={{ color: "#8bd3c7" }}>← 管理首页</a>}
    <h1>通知中心</h1>
    {error ? <p role="alert">无法加载通知</p> : notifications === null ? <p>正在加载…</p> : <List empty="暂无通知">{notifications.map((item) => <li key={item.id}>{item.notification_type.replace(/_/g, " ")} · {item.entity_type} #{item.entity_id} · {item.trigger_date} · {item.status}</li>)}</List>}
  </main>;
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return <section style={cardStyle}><h2 style={{ fontSize: 14, margin: 0, color: "#8bd3c7", letterSpacing: "0.08em", textTransform: "uppercase" }}>{title}</h2>{children}</section>;
}

function List({ empty, children }: { empty: string; children: React.ReactNode }) {
  const items = Children.toArray(children);
  return <ul style={{ padding: 0, margin: "18px 0 0", listStyle: "none", color: "#d4e2e4" }}>{items.length ? items : <li style={{ color: "#8da8ae" }}>{empty}</li>}</ul>;
}
