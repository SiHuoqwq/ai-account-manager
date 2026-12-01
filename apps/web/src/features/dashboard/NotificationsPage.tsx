import { Link } from "react-router-dom";
import { api, useResource, type Account, type Subscription } from "../../business/data";
import { LoadState, PageHead, Table } from "../../business/ui";

type Notice = { id: number; entity_id: number; entity_type: string; target_user_id: number; notification_type: string; trigger_date: string; status: string };
const descriptions: Record<string, [string, string]> = {
  renewal_3_day: ["续费前 3 天提醒", "请核对下一期续费安排"],
  renewal_14_day: ["续费前 14 天提醒", "请核对下一期续费安排"],
  renewal_30_day: ["续费前 30 天提醒", "请核对下一期续费安排"],
  idle_subscription: ["付费订阅无人使用", "请确认是否分配账号或停止续费"],
  inactive_subscription: ["长期未确认使用", "请核实该订阅是否仍在使用"],
  missing_owner: ["账号缺少负责人", "请为账号指定负责人"],
  duplicate_purchase_candidate: ["疑似重复购买", "请在工作总览核实相关订阅"],
  employee_offboarding_risk: ["离职账号待回收", "请核对员工的访问权限和交接进度"],
  offboarding_billing_review: ["离职订阅待核对", "请在任务中心核对续费或移交安排"],
};
const states: Record<string,string> = { unread:"未读", read:"已读", handled:"已处理" };

function groupNotices(notices: Notice[]) {
  const groups = new Map<string, Notice[]>();
  for (const n of notices) {
    const key = [n.notification_type,n.entity_type,n.entity_id,n.trigger_date,n.status].join("/");
    const group = groups.get(key);
    if (group) group.push(n);
    else groups.set(key,[n]);
  }
  return Array.from(groups.values()).sort((a,b) =>
    (b[0].trigger_date || "").localeCompare(a[0].trigger_date || "") || b[0].id - a[0].id);
}

export function NotificationsPage() {
  const {data,error,reload} = useResource("notices", () => Promise.all([
    api<Notice[]>("notifications"), api<Account[]>("accounts"), api<Subscription[]>("subscriptions"),
  ]));
  if (!data) return <LoadState error={error} reload={reload}/>;
  const [notices,accounts,subscriptions] = data;
  const groups = groupNotices(notices);
  return <main className="ledger-page">
    <PageHead title="消息提醒" subtitle="查看续费、使用情况和离职交接提醒。"/>
    <section className="ledger-card">
      <div className="ledger-section"><h2>提醒记录</h2><span>{groups.length} 项 · 最近在前</span></div>
      <Table heads={["提醒事项","关联账号 / 套餐","提醒日期","送达状态","查看"]} empty="暂无消息提醒" rows={groups.map(group => {
        const n = group[0];
        const sub = n.entity_type === "subscription" ? subscriptions.find(s => s.id === n.entity_id) : undefined;
        const accountId = sub?.account_id ?? (n.entity_type === "account" ? n.entity_id : undefined);
        const account = accounts.find(a => a.id === accountId);
        const [title, instruction] = descriptions[n.notification_type] || ["业务提醒","请核对相关记录"];
        const task = ["lifecycle_task","account_assignment"].includes(n.entity_type);
        return [
          <><b>{title}</b><small>{instruction}</small></>,
          account ? <><b>{account.tool_name}</b> · {account.identifier}<small>{sub?.plan_name}</small></> :
            task ? "离职交接" : "历史记录",
          n.trigger_date || "—", <>{states[n.status] || "待查看"}<small>{group.length} 位接收人</small></>,
          account ? <Link to={"/accounts/" + account.id}>查看账号</Link> : task ? <Link to="/tasks">查看任务</Link> : "—",
        ];
      })}/>
    </section>
  </main>;
}
