import { useEffect, useState } from "react";
import { localTime, settingsRequest } from "./api";

type Log = {
  id: number; actor: string | null; actor_id: number | null; time: string;
  action: string; entity: string; entity_id: number | null; summary: string | null;
  before: unknown; after: unknown;
};

const entities: Record<string, string> = {
  excel: "Excel 文件", backup: "数据库备份", tool: "工具", user: "员工", account: "账号",
  subscription: "套餐", device: "设备", account_assignment: "员工绑定", device_assignment: "设备绑定",
  lifecycle_task: "生命周期任务", renewal: "续费记录", notification: "通知", account_request: "员工申请",
};
const actions: Record<string, string> = {
  export: "导出", import: "导入", restore: "恢复", backup: "备份", create: "创建", update: "修改",
  bind: "绑定", unbind: "解绑", state_change: "状态变更", archive: "归档",
};

export default function AuditLogPage() {
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [logs, setLogs] = useState<Log[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setError("");
    setLogs(null);
    settingsRequest<Log[]>("/audits?" + query + "&offset=" + offset)
      .then(data => { if (active) setLogs(data); })
      .catch(err => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [query, offset]);

  return <section className="ledger-card">
    <header className="ledger-section"><h2>审计日志</h2></header>
    <form className="ledger-toolbar" onSubmit={event => {
      event.preventDefault();
      const params = new URLSearchParams();
      new FormData(event.currentTarget).forEach((v, k) => { if (v) params.set(k, String(v)); });
      setOffset(0);
      setQuery(params.toString());
    }}>
      <label>操作人编号 <input name="operator" type="number" min="1" /></label>
      <label>记录类型 <select name="entity"><option value="">全部类型</option>
        {Object.entries(entities).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
      </select></label>
      <label>起始日期 <input name="start" type="date" /></label>
      <label>结束日期 <input name="end" type="date" /></label><button>筛选</button>
    </form>
    {error ? <p role="alert" className="ledger-error">{error}</p> :
      !logs?.length ? <p className="ledger-empty">{logs ? "没有符合条件的记录" : "正在读取日志…"}</p> :
      <div className="ledger-table"><table><thead><tr>
        {["操作时间（上海）", "操作人", "操作", "记录", "变更详情"].map(h => <th key={h}>{h}</th>)}
      </tr></thead><tbody>{logs.map(log => <tr key={log.id}>
        <td>{localTime(log.time)}</td><td>{log.actor || "系统"}<small>{log.actor_id && "#" + log.actor_id}</small></td>
        <td>{actions[log.action] || log.action}</td><td>{entities[log.entity] || log.entity} {log.entity_id}</td>
        <td><details><summary>{log.summary || "查看详情"}</summary>
          <p>变更前</p><pre>{JSON.stringify(log.before, null, 2) ?? "—"}</pre>
          <p>变更后</p><pre>{JSON.stringify(log.after, null, 2) ?? "—"}</pre>
        </details></td>
      </tr>)}</tbody></table></div>}
    <footer className="ledger-toolbar"><button disabled={offset === 0} onClick={() => setOffset(offset - 100)}>上一页</button>
      <span>第 {offset / 100 + 1} 页</span><button disabled={logs?.length !== 100} onClick={() => setOffset(offset + 100)}>下一页</button>
    </footer>
  </section>;
}
