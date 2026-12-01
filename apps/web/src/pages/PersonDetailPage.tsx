import { Link, useParams } from "react-router-dom";
import { api, labels, money, useResource, type Person } from "../business/data";
import { Badge, LoadState, PageHead, Table } from "../business/ui";
import { useAuth } from "../features/auth/AuthProvider";
import "./person-detail.css";

type Plan = { name: string; amount: string; currency: string; cycle: string; start: string; renew: string; due: boolean };
type AccountRow = { id: number; tool: string; identifier: string; registered_name: string; recorded: string; shared: boolean; devices: number[]; plans: Plan[] };
type DeviceRow = { id: number; number: string; name: string; kind: string; status: string };
interface Overview {
  person: Person;
  accounts: AccountRow[];
  devices: DeviceRow[];
  history: { label: string; start: string; end: string | null; status: string }[];
  monthly: string;
  missing_rates: number;
  renewals_due: number;
}

function deviceLink(device: DeviceRow) {
  return <Link to={"/devices?q=" + encodeURIComponent(device.number)}>{device.name}</Link>;
}

export function PersonDetailPage() {
  const { personKey } = useParams();
  const admin = useAuth().user?.role === "admin";
  const { data, error, reload } = useResource("person-" + personKey,
    () => api<Overview>("people/" + personKey + "/overview"));
  if (!data) return <LoadState error={error} reload={reload} />;
  const { person, accounts, devices } = data;
  const metrics = [
    ["当前使用账号", accounts.length + " 个"],
    ["办公设备", devices.length + " 台"],
    ["个人月均分摊", money(data.monthly, "CNY")],
    ["未来 30 天续费", data.renewals_due + " 笔"],
  ];
  return <main className="ledger-page person-overview">
    <PageHead title={person.name || person.email} subtitle={[person.department, person.job_title, person.email, person.is_active ? "在职" : "已停用"].filter(Boolean).join(" · ")}>
      {admin && <Link to="/people">返回人员名册</Link>}
    </PageHead>
    <dl className="person-metrics">{metrics.map(([label, value]) =>
      <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    {data.missing_rates > 0 && <p>有 {data.missing_rates} 笔订阅缺少汇率，个人月均分摊仅合计可折算部分。</p>}
    <section className="ledger-card">
      <div className="ledger-section"><h2>当前使用账号</h2><span>{accounts.length} 个账号</span></div>
      {accounts.map(account => <article key={account.id} className="person-account">
        <header><div><strong>{account.tool}</strong><span>{account.shared ? "共享账号" : "个人账号"}</span></div>
          <Link to={"/accounts/" + account.id}>查看账号 →</Link></header>
        <b>{account.identifier}</b>
        <p>注册名义　{account.registered_name}　 ·　 账号录入　{account.recorded}</p>
        <p>登录设备　{devices.filter(d => account.devices.includes(d.id)).map(d =>
          <span key={d.id} className="person-device">{deviceLink(d)}</span>)}{account.devices.length === 0 && "暂无关联设备"}</p>
        {account.plans.length ? <Table heads={["套餐", "每期价格", "开通日期（套餐开始）", "下次续费"]} rows={account.plans.map(plan =>
          [plan.name, money(plan.amount, plan.currency) + " / " + labels[plan.cycle], plan.start,
            <>{plan.renew}{plan.due && <small>30 天内续费</small>}</>])}/> : <p>暂无生效套餐</p>}
      </article>)}
      {!accounts.length && <p className="person-empty">暂无正在使用的账号</p>}
    </section>
    <section className="ledger-card"><div className="ledger-section"><h2>办公设备</h2><span>{devices.length} 台</span></div>
      <Table heads={["设备名称", "资产编号", "类型", "状态"]} rows={devices.map(d =>
        [deviceLink(d), d.number, labels[d.kind], <Badge value={d.status}/>])}/>
    </section>
    <details className="ledger-card person-history"><summary>历史绑定记录（{data.history.length}）</summary>
      <Table heads={["账号或设备", "绑定日期", "结束日期", "状态"]} rows={data.history.map(h =>
        [h.label, h.start, h.end || "—", labels[h.status] || h.status])}/>
    </details>
  </main>;
}
