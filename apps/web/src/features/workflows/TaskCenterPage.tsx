import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import { api, labels, type Account, type Device, type Mutate, type Person, type Subscription, type Task, type Template, type Ticket, type Tool } from "./api";
import { Select, fields } from "./Controls";
import RequestForm from "./RequestForm";
import { TaskCard } from "./TaskCard";
import "./workflows.css";

export default function TaskCenterPage() {
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const [data, setData] = useState<{tasks: Task[]; tickets: Ticket[]; accounts: Account[]; people: Person[];
    devices: Device[]; subscriptions: Subscription[]; tools: Tool[]; templates: Template[]}>();
  const [tab, setTab] = useState("tasks");
  const [kind, setKind] = useState("onboarding");
  const [job, setJob] = useState("");
  const [checked, setChecked] = useState<number[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    const [tasks, tickets, accounts, people, devices, subscriptions, tools, templates] = await Promise.all([
      api<Task[]>("workflows/tasks"), api<Ticket[]>("workflows/requests"), api<Account[]>("accounts"),
      admin ? api<Person[]>("people") : [], admin ? api<Device[]>("devices") : [],
      admin ? api<Subscription[]>("subscriptions") : [], admin ? api<Tool[]>("tools") : [],
      admin ? api<Template[]>("workflows/templates") : []
    ]);
    setData({tasks, tickets, accounts, people, devices, subscriptions, tools, templates});
  }, [admin]);
  useEffect(() => { if (user) void load().catch((e: Error) => setMessage(e.message)); }, [load, user]);
  const mutate: Mutate = async (path, method, payload) => {
    setBusy(true);
    try {
      await api("workflows/" + path, method, payload);
      await load();
      setMessage("已保存");
      return true;
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "操作失败");
      return false;
    } finally { setBusy(false); }
  };
  const people = (data?.people ?? []).filter(p => p.is_active).map(p => ({id:p.id,label:p.name || p.email}));
  const accounts = (data?.accounts ?? []).filter(a => a.status === "active").map(a => ({id:a.id,label:a.identifier}));
  const employeeFlow = ["onboarding","offboarding"].includes(kind);
  const title = (id: number | null) => data?.people.find(p => p.id === id)?.name || data?.people.find(p => p.id === id)?.email || (id ? "#" + id : "未分派");
  return <main className="wf-center">
    <h1>任务中心</h1>
    <nav aria-label="任务中心视图">{[["tasks","任务清单"],["requests","员工申请"],...(admin ? [["create","发起流程"],["templates","入职模板"]] : [])].map(([id, text]) =>
      <button type="button" key={id} aria-pressed={tab === id} onClick={() => {setTab(id);setMessage("");}}>{text}</button>)}</nav>
    <p role="status">{message || (!data ? "正在加载…" : "")}</p>
    {data && <fieldset disabled={busy}>
      {tab === "tasks" && <section><h2>{admin ? "生命周期任务" : "我的确认任务"}</h2>
        {!data.tasks.length && <p>暂无任务</p>}
        {data.tasks.map(t => <TaskCard key={t.id} task={t} accounts={data.accounts} people={people} devices={data.devices} admin={admin} mutate={mutate}/>)}
      </section>}
      {tab === "create" && admin && <section><h2>发起流程</h2><form onSubmit={event => {
        const payload = fields(event);
        const id = payload.user_id;
        delete payload.user_id;
        if (employeeFlow) void mutate(kind + "/" + id, "POST", payload);
        else void mutate("tasks", "POST", {...payload,task_type:kind});
      }}>
        <label>流程类型<select value={kind} onChange={e => setKind(e.target.value)}>
          {["onboarding","offboarding","renewal","handover","deactivation"].map(key => <option key={key} value={key}>{labels[key]}</option>)}</select></label>
        {employeeFlow ? <Select name="user_id" label="关联员工" options={data.people.filter(p => p.role === "employee" && (p.is_active || kind === "offboarding")).map(p => ({id:p.id,label:(p.name || p.email) + (p.job_title ? " · " + p.job_title : "")}))}/> :
        kind === "renewal" ? <Select label="关联订阅" name="subscription_id" options={data.subscriptions.filter(s => s.status === "active").map(s => ({id:s.id,label:s.plan_name + " · " + (accounts.find(a => a.id === s.account_id)?.label || "#" + s.account_id)}))}/> :
        <Select name="account_id" label="关联账号" options={accounts}/>}
        <Select name="assignee_user_id" label="负责人（默认本人）" required={false} options={people}/>
        <label>截止日期<input type="date" name="due_date"/></label>
        <button>{kind === "offboarding" ? "停用登录并生成离职清单" : "生成任务"}</button>
      </form></section>}
      {admin && tab === "templates" && <section><h2>岗位入职模板</h2>
        <form onSubmit={event => {event.preventDefault();void mutate("templates","PUT",{job_title:job,tool_ids:checked});}}>
          <label>岗位<input list="wf-jobs" value={job} required onChange={e => {
            setJob(e.target.value);setChecked(data.templates.find(t => t.job_title === e.target.value)?.tool_ids ?? []);
          }}/></label>
          <datalist id="wf-jobs">{Array.from(new Set([...data.templates.map(t => t.job_title), ...data.people.map(p => p.job_title).filter(Boolean)])).map(j => <option key={j} value={j ?? ""}/>)}</datalist>
          <fieldset><legend>需要开通的工具</legend>{data.tools.filter(t => t.is_active).map(t =>
            <label className="wf-check" key={t.id}><input type="checkbox" checked={checked.includes(t.id)} onChange={e =>
              setChecked(e.target.checked ? [...checked,t.id] : checked.filter(id => id !== t.id))}/>{t.name}</label>)}</fieldset>
          <button disabled={!checked.length}>保存岗位模板</button>
        </form>
        {data.templates.map(t => <p key={t.job_title}>{t.job_title}　{t.tool_ids.map(id => data.tools.find(tool => tool.id === id)?.name || "#" + id).join("、")}</p>)}
      </section>}
      {tab === "requests" && <section><h2>提交申请</h2><RequestForm accounts={accounts} mutate={mutate}/>
        <h2>{admin ? "申请处理" : "我的申请"}</h2>{!data.tickets.length && <p>暂无申请</p>}
        {data.tickets.map(ticket => <details className="wf-card" key={ticket.id}>
          <summary><strong>{labels[ticket.request_type]} #{ticket.id}</strong><span>{labels[ticket.status]}</span></summary>
          <p>{ticket.description}</p><p>关联账号　{accounts.find(a => a.id === ticket.account_id)?.label ?? (ticket.account_id ? "#" + ticket.account_id : "无")}</p>
          {admin && <p>提交人 {title(ticket.submitted_by_user_id)}　处理人 {title(ticket.processed_by_user_id)}</p>}
          {ticket.processing_notes && <p>处理结果　{ticket.processing_notes}</p>}
          {admin && ["submitted","in_progress"].includes(ticket.status) && <form onSubmit={e => void mutate("requests/" + ticket.id, "PATCH", fields(e))}>
            <Select label="处理人" name="processed_by_user_id" options={people.filter(p => data.people.find(u => u.id === p.id)?.role === "admin")} initial={ticket.processed_by_user_id ?? ""}/>
            <label>处理状态<select name="status">{["in_progress","completed","rejected","cancelled"].map(s => <option key={s} value={s}>{labels[s]}</option>)}</select></label>
            <label>处理说明<textarea name="processing_notes"/></label><button>保存处理结果</button>
          </form>}
        </details>)}
      </section>}
    </fieldset>}
  </main>;
}
