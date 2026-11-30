import { useState } from "react";
import { Link } from "react-router-dom";
import {
  api,
  useResource,
  personName,
  labels,
  type Person,
  type Account,
  type Device,
} from "../business/data";
import {
  Editor,
  LoadState,
  Table,
  PageHead,
  Search,
  Filter,
  choices,
  type Field,
} from "../business/ui";

export function PeoplePage() {
  const [passwordTarget, setPasswordTarget] = useState<Person>();
  const [passwordNotice, setPasswordNotice] = useState("");
  const [query, setQuery] = useState(""),
    [role, setRole] = useState(""),
    [editing, setEditing] = useState<Person | null | undefined>(undefined);
  const { data, error, reload } = useResource("people", () =>
    Promise.all([
      api<Person[]>("people"),
      api<Account[]>("accounts"),
      api<Device[]>("devices"),
    ]),
  );
  if (!data) return <LoadState error={error} reload={reload} />;
  const [people, accounts, devices] = data;
  const list = people.filter(
    (p) =>
      (!role || p.role === role) &&
      [p.name, p.email, p.department, p.job_title]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  const fields: Field[] = [
    { name: "name", label: "姓名", required: true, value: editing?.name },
    ...(!editing
      ? [
          { name: "email", label: "登录邮箱", type: "email", required: true },
          {
            name: "password",
            label: "系统登录密码",
            type: "password",
            required: true,
          },
        ]
      : []),
    { name: "department", label: "部门", value: editing?.department },
    { name: "job_title", label: "岗位", value: editing?.job_title },
    {
      name: "role",
      label: "角色",
      required: true,
      options: choices(["employee", "admin"]),
      value: editing?.role || "employee",
    },
    {
      name: "joined_on",
      label: "入职日期",
      type: "date",
      value: editing?.joined_on,
    },
  ];
  return (
    <main className="ledger-page">
      <PageHead
        title="人员管理"
        subtitle="按成员核对岗位、使用账号及办公设备。"
      >
        <button className="ledger-primary" onClick={() => setEditing(null)}>
          ＋ 新增员工
        </button>
      </PageHead>
      {passwordNotice && <p role="status">{passwordNotice}</p>}
      <section className="ledger-card">
        <div className="ledger-section">
          <h2>成员名册</h2>
          <span>{list.length} 位成员</span>
        </div>
        <div className="ledger-toolbar">
          <Search
            value={query}
            onChange={setQuery}
            placeholder="搜索姓名、邮箱或部门"
          />
          <Filter
            name="全部角色"
            options={choices(["admin", "employee"])}
            value={role}
            onChange={setRole}
          />
        </div>
        <Table
          heads={[
            "姓名 / 邮箱",
            "部门 / 岗位",
            "角色",
            "在职状态",
            "使用账号",
            "办公设备",
            "操作",
          ]}
          rows={list.map((p) => [
            <>
              <b>{personName(people, p.id)}</b>
              <small>{p.email}</small>
            </>,
            <>
              {p.department || "—"}
              <small>{p.job_title}</small>
            </>,
            labels[p.role],
            p.is_active ? "在职" : "已停用",
            <>
              {accounts
                .filter((a) => a.active_user_ids.includes(p.id))
                .map((a) => (
                  <div key={a.id}>
                    <Link to={"/accounts/" + a.id}>{a.registered_name}</Link>
                  </div>
                ))}
            </>,
            devices
              .filter((d) => d.user_id === p.id)
              .map((d) => d.name)
              .join("、") || "—",
            <div className="ledger-actions">
              <button onClick={() => setEditing(p)}>编辑</button>
              {p.role === "employee" && <button onClick={() => {
                setPasswordNotice("");
                setPasswordTarget(p);
              }}>设置本系统登录密码</button>}
            </div>,
          ])}
        />
      </section>
      {passwordTarget && <Editor
        title="设置本系统登录密码"
        description={passwordTarget.email + " 的密码仅用于登录本系统。第三方平台密码由对应平台管理。保存后，该员工已登录的设备需要重新登录。"}
        fields={[
          { name: "password", label: "新密码（12–128 个字符）", type: "password", required: true, minLength: 12, maxLength: 128 },
          { name: "confirmation", label: "确认新密码", type: "password", required: true, minLength: 12, maxLength: 128 },
        ]}
        onClose={() => setPasswordTarget(undefined)}
        onSave={async ({ password, confirmation }) => {
          if (password !== confirmation) throw new Error("两次输入的密码不一致。");
          await api("people/" + passwordTarget.id + "/login-password", "PUT", { password });
          setPasswordNotice("已为 " + passwordTarget.email + " 设置本系统登录密码。");
        }}
      />}
      {editing !== undefined && (
        <Editor
          title={editing ? "编辑员工" : "新增员工"}
          fields={fields}
          onClose={() => setEditing(undefined)}
          onSave={async (v) => {
            await api(
              editing ? "people/" + editing.id : "people",
              editing ? "PATCH" : "POST",
              { ...v, joined_on: v.joined_on || null },
            );
            reload();
          }}
        />
      )}
    </main>
  );
}
