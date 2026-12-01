import { Link } from "react-router-dom";
import { api, labels, useResource } from "../../business/data";
import { LoadState, PageHead, Table } from "../../business/ui";

type Allocation = { user_id: number; user_name: string; allocated_cost_cny: string };
type Item = {
  account_id: number; account_identifier: string; tool_name: string; plan_name: string;
  billing_cycle: string; original_amount: string; original_currency: string; monthly_original_cost: string;
  monthly_cny_cost: string | null; exchange_rate_date: string | null; participant_ids: number[];
  employee_allocations: Allocation[]; unallocated_cost_cny: string | null;
};
type Report = {
  total_monthly_cny_cost: string; allocated_employee_cost_cny: string; unallocated_cost_cny: string;
  registered_monthly_payments_cny: string; missing_payment_exchange_rate_count: number; missing_exchange_rate_count: number;
  items: Item[];
  by_person: { user_id: number; user_name: string; allocated_cost_cny: string; missing_exchange_rate_count: number }[];
  by_tool: { tool_id: number; tool_name: string; monthly_cny_cost: string; missing_exchange_rate_count: number }[];
  registered_payments: { paid_on: string; original_amount: string; original_currency: string; amount_cny: string | null;
    exchange_rate: string | null; exchange_rate_date: string | null; employee_allocations: Allocation[]; unallocated_cost_cny: string | null }[];
};
const cny = (value?: string | null) => value == null ? "汇率待补" : "¥" + value;
const names = (rows: Allocation[]) => rows.map(a => a.user_name + " " + cny(a.allocated_cost_cny)).join("、") || "—";

export function CostReportPage() {
  const { data, error, reload } = useResource("billing", () => api<Report>("billing/cost-report"));
  if (!data) return <LoadState error={error} reload={reload}/>;
  const metrics = [
    ["公司月均预算", data.total_monthly_cny_cost], ["已分摊到人员", data.allocated_employee_cost_cny],
    ["未分配月均成本", data.unallocated_cost_cny], ["当月登记实付", data.registered_monthly_payments_cny],
  ];
  return <main className="ledger-page person-overview">
    <PageHead title="费用报表" subtitle="按人员、工具和订阅核对月均成本，金额以人民币汇总。"/>
    <dl className="person-metrics">{metrics.map(([label, amount]) => <div key={label}><dt>{label}</dt><dd>{cny(amount)}</dd></div>)}</dl>
    {data.missing_exchange_rate_count > 0 && <p>{data.missing_exchange_rate_count} 个订阅待补汇率，预算仅合计已折算部分。</p>}
    <section className="ledger-card"><div className="ledger-section"><h2>按人员分摊</h2><span>按有效使用人均摊</span></div>
      <Table heads={["人员 / 月均合计", "工具", "使用账号", "套餐", "账号月均成本", "个人月均分摊"]} rows={
        data.by_person.flatMap(person => data.items.filter(item => item.participant_ids.includes(person.user_id)).map((item, index) => [
          index === 0 ? <><b>{person.user_name}</b><small>合计 {cny(person.allocated_cost_cny)}{person.missing_exchange_rate_count > 0 && "（部分待折算）"}</small></> : <small>{person.user_name}</small>,
          item.tool_name, <Link to={"/accounts/" + item.account_id}>{item.account_identifier}</Link>, item.plan_name,
          cny(item.monthly_cny_cost), <b>{cny(item.employee_allocations.find(a => a.user_id === person.user_id)?.allocated_cost_cny)}</b>,
        ]))}/>
    </section>
    <section className="ledger-card"><div className="ledger-section"><h2>订阅费用明细</h2><span>月付按 1 个月、季付按 3 个月、年付按 12 个月折算</span></div>
      <Table heads={["工具 / 套餐", "每期套餐价（原币）", "月均成本（原币）", "月均人民币", "人员分摊明细", "未分配", "汇率日期"]} rows={data.items.map(i => [
        <>{i.tool_name}<small>{i.plan_name}</small></>, i.original_amount + " " + i.original_currency + " / " + labels[i.billing_cycle],
        i.monthly_original_cost + " " + i.original_currency, cny(i.monthly_cny_cost), names(i.employee_allocations), cny(i.unallocated_cost_cny), i.exchange_rate_date || "—",
      ])}/>
    </section>
    <section className="ledger-card"><div className="ledger-section"><h2>按工具月均成本</h2></div>
      <Table heads={["工具", "月均人民币"]} rows={data.by_tool.map(t => [t.tool_name,cny(t.monthly_cny_cost) + (t.missing_exchange_rate_count ? "（部分待折算）" : "")])}/>
    </section>
    <section className="ledger-card"><div className="ledger-section"><h2>当月登记实付</h2><span>{data.missing_payment_exchange_rate_count ? data.missing_payment_exchange_rate_count + " 笔付款待补汇率" : cny(data.registered_monthly_payments_cny)}</span></div>
      <Table heads={["付款日期","原币实付","折合人民币","付款日分摊","未分配","汇率 / 日期"]} rows={data.registered_payments.map(p => [
        p.paid_on, p.original_amount + " " + p.original_currency, cny(p.amount_cny),names(p.employee_allocations),cny(p.unallocated_cost_cny),
        [p.exchange_rate,p.exchange_rate_date].filter(Boolean).join(" / ") || "—",
      ])} empty="本月暂无登记付款"/>
    </section>
  </main>;
}
