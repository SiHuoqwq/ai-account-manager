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

type CostReport = { reporting_currency: string; total_monthly_cny_cost: string; allocated_employee_cost_cny: string; unallocated_cost_cny: string; missing_exchange_rate_count: number; items: CostItem[] };

const cny = (value: string | null) => value === null ? "Rate required" : `¥${value}`;

export function CostReportPage() {
  const [report, setReport] = useState<CostReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/billing/cost-report", { credentials: "include" })
      .then((response) => {
        if (!response.ok) throw new Error("Unable to load cost report");
        return response.json() as Promise<CostReport>;
      })
      .then(setReport)
      .catch((reason: Error) => setError(reason.message));
  }, []);

  if (error) return <main style={{ padding: 32, color: "#ffb4a2", background: "#0b1518", minHeight: "100vh" }}>{error}</main>;
  if (!report) return <main style={{ padding: 32, color: "#b8ccd0", background: "#0b1518", minHeight: "100vh" }}>Loading cost report...</main>;

  return <main style={{ minHeight: "100vh", padding: "48px 6vw", background: "#0b1518", color: "#e4f1f2", fontFamily: "'IBM Plex Mono', monospace" }}>
    <a href="/" style={{ color: "#8bd3c7", textDecoration: "none" }}>← Dashboard</a>
    <header style={{ display: "flex", justifyContent: "space-between", alignItems: "end", gap: 20, margin: "28px 0" }}>
      <div><p style={{ color: "#8bd3c7", letterSpacing: "0.16em", fontSize: 12, margin: 0 }}>{report.reporting_currency}</p><h1 style={{ fontFamily: "'Bricolage Grotesque', sans-serif", fontSize: "clamp(2.2rem, 5vw, 4.5rem)", margin: "12px 0 0", lineHeight: 0.95 }}>Cost report</h1></div>
      <strong style={{ fontSize: 24, whiteSpace: "nowrap" }}>¥{report.total_monthly_cny_cost}<small style={{ display: "block", color: "#8da8ae", fontSize: 11, textAlign: "right", marginTop: 6 }}>MONTHLY COMPANY TOTAL</small></strong>
    </header>
    <p>Allocated employee cost ¥{report.allocated_employee_cost_cny} · Unallocated cost ¥{report.unallocated_cost_cny}</p>
    {report.missing_exchange_rate_count > 0 && <p role="status">{report.missing_exchange_rate_count} subscriptions need exchange rate information. Totals include priced subscriptions only.</p>}
    <div style={{ overflowX: "auto", background: "#13232a", border: "1px solid #29434a", borderRadius: 16 }}><table style={{ width: "100%", borderCollapse: "collapse", minWidth: 920 }}><thead><tr>{["Plan", "Original", "Monthly original", "Monthly CNY", "Company total", "Allocated", "Unallocated", "Employee allocation", "Rate date"].map((label) => <th key={label} style={{ textAlign: "left", padding: "16px 18px", color: "#8bd3c7", fontSize: 11, letterSpacing: "0.08em", borderBottom: "1px solid #29434a" }}>{label}</th>)}</tr></thead><tbody>{report.items.map((item) => <tr key={item.subscription_id}>{[item.plan_name, `${item.original_amount} ${item.original_currency}`, item.monthly_original_cost, cny(item.monthly_cny_cost), cny(item.company_total_cny), cny(item.allocated_employee_cost_cny), cny(item.unallocated_cost_cny), item.employee_allocations.map((allocation) => `User #${allocation.user_id}: ¥${allocation.allocated_cost_cny}`).join(" · ") || "—", item.exchange_rate_date ?? (item.original_currency === "CNY" ? "CNY default" : "Rate date required")].map((value, index) => <td key={index} style={{ padding: "16px 18px", borderBottom: "1px solid #20383e", color: index === 3 ? "#8bd3c7" : "#d4e2e4" }}>{value}</td>)}</tr>)}</tbody></table></div>
    <p style={{ color: "#8da8ae", fontSize: 12, marginTop: 18 }}>Company total counts each active subscription once. Allocated employee cost is split equally across active users. Unallocated cost covers subscriptions with no active users.</p>
  </main>;
}
