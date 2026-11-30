import { Link } from "react-router-dom";
import { api, useResource } from "./data";
import { LoadState, Table } from "./ui";
import { labels, type Task } from "../features/workflows/api";

type Audit = {
  id: number;
  entity_id: number;
  action: string;
  actor: string | null;
  time: string;
};
const actionNames: Record<string, string> = {
  create: "创建",
  update: "修改",
  state_change: "变更状态",
};
async function loadAudit(accountId: number) {
  const result: Audit[] = [];
  for (let offset = 0; ; offset += 100) {
    const page = await api<Audit[]>(
      "settings/audits?entity=account&offset=" + offset,
    );
    result.push(...page.filter((a) => a.entity_id === accountId));
    if (page.length < 100) return result;
  }
}
export function AccountActivity({
  id,
  showAudit,
}: {
  id: number;
  showAudit: boolean;
}) {
  const tasks = useResource("tasks" + id, async () =>
    (await api<Task[]>("workflows/tasks")).filter((t) => t.account_id === id),
  );
  const audits = useResource("audit" + id + showAudit, () =>
    showAudit ? loadAudit(id) : Promise.resolve([]),
  );
  if (showAudit) {
    if (!audits.data)
      return <LoadState error={audits.error} reload={audits.reload} />;
    return (
      <section className="ledger-card">
        <div className="ledger-section">
          <h2>账号变更记录</h2>
        </div>
        <Table
          heads={["操作时间", "经办人", "操作"]}
          rows={audits.data.map((r) => [
            new Date(r.time).toLocaleString("zh-CN", {
              timeZone: "Asia/Shanghai",
            }),
            r.actor || "系统",
            actionNames[r.action] || r.action,
          ])}
        />
      </section>
    );
  }
  if (!tasks.data)
    return <LoadState error={tasks.error} reload={tasks.reload} />;
  return (
    <section className="ledger-card">
      <div className="ledger-section">
        <h2>关联任务</h2>
        <Link to="/tasks">进入任务中心</Link>
      </div>
      <Table
        heads={["事项", "截止日期", "状态"]}
        rows={tasks.data.map((t) => [
          labels[t.action || t.task_type] || "账号处理",
          t.due_date || "—",
          labels[t.status] || t.status,
        ])}
      />
    </section>
  );
}
