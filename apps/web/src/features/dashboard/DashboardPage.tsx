import "./overview.css";
import { Children, useEffect, useState } from "react";
export { NotificationsPage } from "./NotificationsPage";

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

  if (error) return <main className="ledger-page ledger-error" role="alert">{error}</main>;
  if (!dashboard) return <main className="ledger-page" role="status">正在加载管理首页…</main>;
  const metrics = [
    ["公司月均预算", "¥" + dashboard.monthly_cny_cost],
    ["有效账号", dashboard.account_count],
    ["即将续费", dashboard.renewal_queue.length],
    ["离职风险", dashboard.offboarding_risks.length],
  ];
  const peakCost = Math.max(1, ...dashboard.by_tool.map(tool => Number(tool.monthly_cny_cost)));
  return (
    <main className="ledger-page overview">
      <header className="ledger-head"><h1>工作总览</h1><a href="/billing">查看费用报表 →</a></header>
      <dl className="person-metrics">{metrics.map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
      )}</dl>
      <p>当月登记实付 ¥{dashboard.registered_monthly_payments_cny} {dashboard.missing_payment_exchange_rate_count > 0 && `（${dashboard.missing_payment_exchange_rate_count} 笔缺少汇率）`}</p>
      <section className="overview-grid">
        <Panel title="按人员分摊"><List empty="暂无人员分摊">{dashboard.by_person.map((item) => <li key={item.user_id}>{item.user_name} · ¥{item.allocated_cost_cny}{item.missing_exchange_rate_count > 0 && "（部分汇率待补）"}</li>)}</List></Panel>
        <Panel title="按工具月均成本"><List empty="暂无工具费用">{dashboard.by_tool.map((item) => <li key={item.tool_id}><div className="cost-label"><span>{item.tool_name}</span><b>¥{item.monthly_cny_cost}</b></div><meter aria-label={item.tool_name + "月均成本"} min={0} max={peakCost} value={Number(item.monthly_cny_cost)} />{item.missing_exchange_rate_count > 0 && "（部分汇率待补）"}</li>)}</List></Panel>
        <Panel title="闲置付费订阅"><List empty="暂无闲置订阅">{dashboard.idle_subscriptions.map((item) => <li key={item.subscription_id}>订阅 #{item.subscription_id} · 无有效使用人</li>)}</List></Panel>
      </section>
      <p>人员分摊成本 ¥{dashboard.allocated_employee_cost_cny} · 未分配成本 ¥{dashboard.unallocated_cost_cny}</p>
      {dashboard.missing_exchange_rate_count > 0 && <p role="status">{dashboard.missing_exchange_rate_count} 个订阅缺少汇率，当前总额仅包含已知金额。</p>}
      <section className="overview-grid">
        <Panel title="续费提醒"><List empty="暂无续费提醒">{dashboard.renewal_queue.map((item) => <li key={item.subscription_id}>订阅 #{item.subscription_id}<small>{item.days_until_renewal} 天 · {item.next_renewal_date}</small></li>)}</List></Panel>
        <Panel title="待核实与无负责人"><List empty="暂无待核实事项">{dashboard.missing_owners.map((item) => <li key={item.account_id}>无负责人 · {item.registered_name}<small>账号 #{item.account_id}</small></li>)}{dashboard.inactive_subscriptions.map((item) => <li key={item.subscription_id}>超过 60 天未确认<small>订阅 #{item.subscription_id}</small> <button onClick={() => confirmUse(item.subscription_id)}>已核实仍在使用</button></li>)}</List></Panel>
        <Panel title="疑似重复购买"><List empty="暂无疑似重复购买">{dashboard.duplicate_candidates.map((item, index) => <li key={index}>{item.plan_name}<small>订阅 #{item.subscription_ids.join(" / ")}</small> <button onClick={() => reviewDuplicate(item.subscription_ids, "duplicate")}>确认重复</button> <button onClick={() => reviewDuplicate(item.subscription_ids, "retain")}>保留两项</button></li>)}</List></Panel>
        <Panel title="离职风险"><List empty="暂无离职风险">{dashboard.offboarding_risks.map((item) => <li key={item.task_id ? `task-${item.task_id}` : `assignment-${item.assignment_id}`}>账号 #{item.account_id} · 人员 #{item.user_id} · {item.task_id ? `订阅 #${item.subscription_id} 待处置（任务 #${item.task_id}）` : "使用关系待回收"}</li>)}</List></Panel>
      </section>
      <p><button onClick={generateAlerts}>生成今日提醒</button> <a href="/notifications">查看通知</a> <span role="status">{generationStatus}</span></p>
    </main>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="ledger-card overview-panel"><h2 >{title}</h2>{children}</section>;
}

function List({ empty, children }: { empty: string; children: React.ReactNode }) {
  const items = Children.toArray(children);
  return <ul>{items.length ? items : <li>{empty}</li>}</ul>;
}

