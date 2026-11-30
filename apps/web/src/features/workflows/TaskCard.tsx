import { useState } from "react";
import { fields, Select } from "./Controls";
import { labels, type Task, type Account, type Choice, type Device, type Mutate } from "./api";

export function TaskCard({ task, accounts, devices, people, admin, mutate }: {
  task: Task; accounts: Account[]; devices: Device[]; people: Choice[]; admin: boolean; mutate: Mutate
}) {
  const action = task.action ?? task.task_type;
  const options = action === "onboard" ? ["assign", "provision", "skip"] :
    action === "renewal" ? ["renew", "cancel", "transfer", "verify"] : action === "billing_review" ? ["verify", "cancel", "transfer"] : [];
  const [resolution, setResolution] = useState(options[0] ?? "");
  const path = "tasks/" + task.id;
  const snap = task.snapshot;
  const person = (id: number | null) => people.find(p => p.id === id)?.label ?? (id ? "#" + id : "未指定");
  const open = ["pending", "in_progress"].includes(task.status);
  return <details className="wf-card">
    <summary><strong>{labels[action]} · {snap?.account_name || snap?.tool_name || accounts.find(a => a.id === task.account_id)?.name || "任务 #" + task.id}</strong>
      <span>{labels[task.resolution === "verify" && open ? "verify" : task.status]}</span></summary>
    <p>负责人 {person(task.assignee_user_id)}　 截止 {task.due_date ?? "未设置"}　 优先级 {labels[task.priority]}</p>
    {task.user_id && admin && <p>关联员工 {person(task.user_id)}</p>}
    {snap?.identifier && <p>账号标识　{snap.identifier}</p>}
    {snap?.device_name && <p>退出设备 {snap.device_name}</p>}
    {snap?.plan_name && <p>订阅快照　{snap.plan_name} · {snap.amount} {snap.currency} · 续费日 {snap.next_renewal_date}</p>}
    {task.processing_notes && <p>处理记录　{task.processing_notes}</p>}
    {task.external_reference && <p>外部工单　{task.external_reference}</p>}
    {task.completed_at && <p>{labels[task.resolution ?? ""]}　经办人 {person(task.completed_by_user_id)}　{task.completed_at.replace("T"," ").slice(0,19)}
      {task.recipient_user_id && "　接收人 " + person(task.recipient_user_id)}</p>}
    {admin && open && <details><summary>分派与排期</summary><form onSubmit={e => void mutate(path, "PATCH", { ...fields(e), status: "in_progress" })}>
      <Select label="负责人" name="assignee_user_id" options={people} initial={task.assignee_user_id ?? ""}/>
      <label>截止日期<input type="date" name="due_date" defaultValue={task.due_date ?? ""}/></label>
      <label>优先级<select name="priority" defaultValue={task.priority}>{["low","medium","high","urgent"].map(p => <option value={p} key={p}>{labels[p]}</option>)}</select></label>
      <button>保存分派</button></form></details>}
    {open && !(admin && action === "confirm") && <form onSubmit={event => {
      const data = fields(event);
      void mutate(path, "PATCH", { ...data, status: resolution === "verify" ? "in_progress" : "completed" });
    }}>
      {options.length > 0 && <label>处理方式<select name="resolution" value={resolution} onChange={e => setResolution(e.target.value)}>
        {options.map(o => <option key={o} value={o}>{labels[o]}</option>)}</select></label>}
      {resolution === "assign" && <Select label="分配账号" name="account_id" options={accounts.filter(a => a.status === "active" && a.tool_id === snap?.tool_id).map(a => ({id:a.id,label:a.identifier}))}/>}
      {resolution === "provision" && <><label>开户名义<input name="registered_name" required/></label><label>账号标识<input name="identifier" required/></label></>}
      {["assign","provision"].includes(resolution) && <Select label="绑定办公设备" name="device_id" required={false}
        options={devices.filter(d => d.user_id === task.user_id && d.status === "active").map(d => ({id:d.id,label:d.name}))}/>}
      {(action === "handover" || resolution === "transfer") && <Select label="交接接收人" name="recipient_user_id" options={people.filter(p => p.id !== task.user_id)}/>}
      {action === "password_change" && <label>外部改密工单编号<input name="external_reference" required maxLength={240}/></label>}
      {resolution === "renew" && <label>下次续费日期<input required name="next_renewal_date" type="date"/></label>}
      <label>{resolution === "skip" ? "跳过原因" : "处理结果"}<textarea name="processing_notes" maxLength={2000}
        required={resolution === "skip" || ["revoke","logout","password_change","deactivation_check"].includes(action)}/></label>
      <button>{resolution === "verify" ? "保留为待核实" : action === "confirm" ? "确认已开通" : "完成任务"}</button>
    </form>}
    {admin && task.status === "completed" && <button onClick={() => void mutate(path, "PATCH", {status:"archived"})}>归档任务</button>}
  </details>;
}
