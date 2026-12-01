import { useEffect, useState } from "react";
import AuditLogPage from "./AuditLogPage";
import "./export.css";
import { confirmation, localTime, settingsRequest, settingsUrl } from "./api";

const scopes = ["工具", "员工", "账号", "套餐", "设备", "员工绑定", "设备绑定"];
const actions = { create: "新增", update: "更新", unchanged: "无变化" };
type PreviewRow = {
  sheet: string; row: number; id: number; action: keyof typeof actions;
  before: Record<string, unknown>; after: Record<string, unknown>;
};
type Report = {
  token: string | null; rows: PreviewRow[];
  errors: { sheet: string; row: number; message: string }[];
};
type Backup = { id: string; created_at: string; bytes: number };

function valueText(value: unknown) {
  if (typeof value === "boolean") return value ? "是" : "否";
  return value == null ? "—" : String(value);
}

function TransferPanel() {
  const [scope, setScope] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [page, setPage] = useState(0);

  async function preview() {
    if (!file) return;
    setBusy(true);
    setReport(null);
    setMessage("");
    try {
      const data = await settingsRequest<Report>("/import/preview", { method: "POST", body: file });
      setReport(data);
      setPage(0);
    } catch (error) { setMessage((error as Error).message); }
    finally { setBusy(false); }
  }

  async function apply() {
    if (!report?.token) return;
    setBusy(true);
    try {
      const result = await settingsRequest<{ count: number }>("/import/confirm", confirmation({ token: report.token }));
      setMessage("导入完成，已写入 " + result.count + " 条记录");
    } catch (error) { setMessage((error as Error).message); }
    finally { setBusy(false); setReport(null); }
  }

  return <>
    <section className="ledger-card"><header className="ledger-section"><h2>导入 Excel</h2>
      <a href={settingsUrl + "/template"} download="导入模板.xlsx">下载模板</a></header>
      <p style={{ paddingInline: 20 }}>按模板表头填写。关联字段使用记录编号，可引用同一文件中的记录。更新时，空白单元格保留原值。</p>
      <div className="ledger-toolbar"><input aria-label="选择 Excel 文件" type="file" accept=".xlsx" disabled={busy}
        onChange={e => { setFile(e.target.files?.[0] || null); setReport(null); setMessage(""); }} />
        <button disabled={!file || busy} onClick={preview}>预览差异</button></div>
      {report && <>
        <div className="ledger-section"><h2>导入预览</h2><span>{report.rows.length} 条记录 · {report.errors.length} 处错误</span></div>
        {report.errors.length > 0 && <ul role="alert" className="ledger-error">{report.errors.map(e =>
          <li key={e.sheet + e.row}>{e.sheet} · 第 {e.row} 行 · {e.message}</li>)}</ul>}
        <div className="ledger-table"><table><thead><tr><th>工作表 / 行</th><th>记录编号</th><th>操作</th><th>字段变更</th></tr></thead>
          <tbody>{report.rows.slice(page * 50, (page + 1) * 50).map(row => <tr key={row.sheet + row.row}>
            <td>{row.sheet} · 第 {row.row} 行</td><td>{row.id}</td><td>{actions[row.action]}</td>
            <td>{row.action === "unchanged" ? "—" : Object.entries(row.after)
              .filter(([field, v]) => (row.before[field] ?? null) !== v)
              .map(([field, v]) => <div key={field}><b>{field}</b>　{valueText(row.before[field])} → {valueText(v)}</div>)}</td>
          </tr>)}</tbody></table></div>
        <div className="ledger-toolbar">{report.rows.length > 50 && <>
          <button disabled={!page} onClick={() => setPage(page - 1)}>上一页</button><span>第 {page + 1} 页</span>
          <button disabled={(page + 1) * 50 >= report.rows.length} onClick={() => setPage(page + 1)}>下一页</button></>}
          <button className="ledger-primary" disabled={!report.token || busy} onClick={apply}>确认导入</button>
        </div></>}
      {message && <p role="status" className="ledger-toolbar">{message}</p>}
    </section>
    <section className="ledger-card"><header className="ledger-section"><h2>导出 Excel</h2></header>
      <div className="sheet-export">
        <fieldset><legend>工作表范围</legend>
          <div className="sheet-options">{["", ...scopes].map(sheet =>
            <label key={sheet}>
              <input type="radio" name="export-scope" value={sheet} checked={scope === sheet}
                onChange={() => setScope(sheet)} />
              <span>{sheet || "全部工作表"}</span>
            </label>
          )}</div>
        </fieldset>
        <a href={settingsUrl + "/export?scope=" + encodeURIComponent(scope)} download="账号数据.xlsx">下载工作簿</a>
      </div>
    </section>
  </>;
}

function BackupPanel() {
  const [backups, setBackups] = useState<Backup[] | null>(null);
  const [target, setTarget] = useState<Backup | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [restored, setRestored] = useState(false);
  useEffect(() => {
    settingsRequest<Backup[]>("/backups").then(setBackups).catch(err => setMessage(err.message));
  }, []);

  async function create() {
    setBusy(true);
    setTarget(null);
    try {
      const backup = await settingsRequest<Backup>("/backups", { method: "POST" });
      setBackups(items => [backup, ...(items || [])]);
      setMessage("已创建备份");
    } catch (err) { setMessage((err as Error).message); }
    finally { setBusy(false); }
  }

  async function restore() {
    if (!target) return;
    setBusy(true);
    try {
      await settingsRequest("/backups/" + target.id + "/restore", confirmation({}));
      setRestored(true);
      setMessage("数据已恢复，请重新登录");
    } catch (err) { setMessage((err as Error).message); }
    finally { setTarget(null); setBusy(false); }
  }

  return <section className="ledger-card"><header className="ledger-section"><h2>数据库备份</h2>
    <button className="ledger-primary" disabled={busy || restored || !backups} onClick={create}>创建备份</button></header>
    {message && <p className="ledger-toolbar" role="status">{message} {restored && <a href="/login">前往登录</a>}</p>}
    {target && <div className="ledger-toolbar" role="group" aria-label="确认恢复备份">
      <strong>恢复 {localTime(target.created_at)} 的备份？</strong>
      <span>当前数据将被覆盖，所有用户需重新登录。</span>
      <button disabled={busy} onClick={() => setTarget(null)}>取消</button>
      <button disabled={busy} onClick={restore}>确认覆盖并恢复</button>
    </div>}
    {backups?.length ? <div className="ledger-table"><table><thead><tr>
      <th>创建时间（上海）</th><th>备份编号</th><th>大小</th><th>操作</th>
    </tr></thead><tbody>{backups.map(b => <tr key={b.id}><td>{localTime(b.created_at)}</td><td>{b.id}</td>
      <td>{(b.bytes / 1024).toFixed(1)} KB</td>
      <td><button disabled={busy || restored} onClick={() => setTarget(b)}>恢复备份</button></td>
    </tr>)}</tbody></table></div> : <p className="ledger-empty">{backups ? "暂无备份" : message || "正在读取备份…"}</p>}
  </section>;
}

export default function ImportExportPage() {
  const [tab, setTab] = useState("导入导出");
  return <main className="ledger-page"><header className="ledger-head"><h1>数据与设置</h1></header>
    <nav className="ledger-tabs" aria-label="数据管理">{["导入导出", "备份恢复", "审计日志"].map(t =>
      <button key={t} aria-pressed={t === tab} onClick={() => setTab(t)}>{t}</button>)}</nav>
    {tab === "导入导出" && <TransferPanel />}
    {tab === "备份恢复" && <BackupPanel />}
    {tab === "审计日志" && <AuditLogPage />}
  </main>;
}
