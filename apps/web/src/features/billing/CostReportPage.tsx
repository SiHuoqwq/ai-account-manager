import { useEffect, useState } from "react";

type CostItem = {
  subscription_id: number;
  plan_name: string;
  original_amount: string;
  original_currency: string;
  monthly_original_cost: string;
  exchange_rate_date: string | null;
  monthly_cny_cost: string | null;
  company_total_cny: string | null;
  allocated_employee_cost_cny: string | null;
  unallocated_cost_cny: string | null;
  employee_allocations: Array<{ user_id: number; allocated_cost_cny: string }>;
};

type CostReport = { reporting_currency: string; total_monthly_cny_cost: string; allocated_employee_cost_cny: string; unallocated_cost_cny: string; missing_exchange_rate_count: number; registered_monthly_payments_cny: string; missing_payment_exchange_rate_count: number; by_person: Array<{ user_id: number; user_name: string; allocated_cost_cny: string; missing_exchange_rate_count: number }>; by_tool: Array<{ tool_id: number; tool_name: string; monthly_cny_cost: string; missing_exchange_rate_count: number }>; registered_payments: Array<{ renewal_id: number; paid_on: string; original_amount: string; original_currency: string; amount_cny: string | null; employee_allocations: Array<{ user_name: string; allocated_cost_cny: string }>; unallocated_cost_cny: string | null; exchange_rate: string | null; exchange_rate_date: string | null }>; items: CostItem[] };

const cny = (value: string | null) => value === null ? "汇率待补" : `¥${value}`;

export function CostReportPage() {
  const [report, setReport] = useState<CostReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/billing/cost-report", { credentials: "include" })
      .then((response) => {
        if (!response.ok) throw new Error("无法加载费用报表");
        return response.json() as Promise<CostReport>;
      })
      .then(setReport)
      .catch((reason: Error) => setError(reason.message));
  }, []);

  if (error) return <main style={{ padding: 32, color: "#ffb4a2", background: "#0b1518", minHeight: "100vh" }}>{error}</main>;
  if (!report) return <main style={{ padding: 32, color: "#b8ccd0", background: "#0b1518", minHeight: "100vh" }}>正在加载费用报表…</main>;

  return <main style={{ minHeight: "100vh", padding: "48px 6vw", background: "#0b1518", color: "#e4f1f2", fontFamily: "'IBM Plex Mono', monospace" }}>
    <a href="/" style={{ color: "#8bd3c7", textDecoration: "none" }}>← 管理首页</a>
    <header style={{ display: "flex", justifyContent: "space-between", alignItems: "end", gap: 20, margin: "28px 0" }}>
      <div><p style={{ color: "#8bd3c7", letterSpacing: "0.16em", fontSize: 12, margin: 0 }}>{report.reporting_currency}</p><h1 style={{ fontFamily: "'Bricolage Grotesque', sans-serif", fontSize: "clamp(2.2rem, 5vw, 4.5rem)", margin: "12px 0 0", lineHeight: 0.95 }}>费用报表</h1></div>
      <strong style={{ fontSize: 24, whiteSpace: "nowrap" }}>¥{report.total_monthly_cny_cost}<small style={{ display: "block", color: "#8da8ae", fontSize: 11, textAlign: "right", marginTop: 6 }}>月均预算公司总额</small></strong>
    </header>
    <p>人员分摊成本 ¥{report.allocated_employee_cost_cny} · 未分配成本 ¥{report.unallocated_cost_cny}</p>
    {report.missing_exchange_rate_count > 0 && <p role="status">{report.missing_exchange_rate_count} 个订阅缺少汇率，当前总额仅包含已知金额。</p>}
    <div style={{ overflowX: "auto", background: "#13232a", border: "1px solid #29434a", borderRadius: 16 }}><table style={{ width: "100%", borderCollapse: "collapse", minWidth: 920 }}><thead><tr>{["套餐", "原始金额", "月均原币金额", "月均人民币", "公司总额", "人员分摊", "未分配", "人员明细", "汇率日期"].map((label) => <th key={label} style={{ textAlign: "left", padding: "16px 18px", color: "#8bd3c7", fontSize: 11, letterSpacing: "0.08em", borderBottom: "1px solid #29434a" }}>{label}</th>)}</tr></thead><tbody>{report.items.map((item) => <tr key={item.subscription_id}>{[item.plan_name, `${item.original_amount} ${item.original_currency}`, item.monthly_original_cost, cny(item.monthly_cny_cost), cny(item.company_total_cny), cny(item.allocated_employee_cost_cny), cny(item.unallocated_cost_cny), item.employee_allocations.map((allocation) => `人员 #${allocation.user_id}: ¥${allocation.allocated_cost_cny}`).join(" · ") || "—", item.exchange_rate_date ?? (item.original_currency === "CNY" ? "人民币默认" : "汇率日期待补")].map((value, index) => <td key={index} style={{ padding: "16px 18px", borderBottom: "1px solid #20383e", color: index === 3 ? "#8bd3c7" : "#d4e2e4" }}>{value}</td>)}</tr>)}</tbody></table></div>
    <p style={{ color: "#8da8ae", fontSize: 12, marginTop: 18 }}>公司总额按有效订阅计一次，人员费用按有效使用人平均分摊，无有效使用人的成本列为未分配。</p>
    <h2>当月登记实付 ¥{report.registered_monthly_payments_cny}</h2>
    {report.missing_payment_exchange_rate_count > 0 && <p>{report.missing_payment_exchange_rate_count} 笔付款缺少汇率，待核对。</p>}
    <ul>{report.registered_payments.map((item) => <li key={item.renewal_id}>{item.paid_on} · {item.original_amount} {item.original_currency} · {cny(item.amount_cny)} · 汇率 {item.exchange_rate ?? "—"}（{item.exchange_rate_date ?? "—"}） · 付款日分摊 {item.employee_allocations.map(a => `${a.user_name} ¥${a.allocated_cost_cny}`).join("、") || "—"} · 未分配 {cny(item.unallocated_cost_cny)}</li>)}</ul>
    <h2>按人员分摊</h2><ul>{report.by_person.map((row) => <li key={row.user_id}>{row.user_name} · ¥{row.allocated_cost_cny}{row.missing_exchange_rate_count > 0 && "（部分汇率待补）"}</li>)}</ul>
    <h2>按工具月均成本</h2><ul>{report.by_tool.map((row) => <li key={row.tool_id}>{row.tool_name} · ¥{row.monthly_cny_cost}{row.missing_exchange_rate_count > 0 && "（部分汇率待补）"}</li>)}</ul>
  </main>;
}
