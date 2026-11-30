import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../features/auth/AuthProvider";
import {
  api,
  personName,
  useResource,
  type Account,
  type Person,
  type Tool,
  type Subscription,
} from "../business/data";
import {
  Badge,
  Editor,
  Filter,
  LoadState,
  PageHead,
  Search,
  Table,
  choices,
} from "../business/ui";

export function AccountEditor({
  account,
  tools,
  people,
  done,
  close,
}: {
  account?: Account;
  tools: Tool[];
  people: Person[];
  done: (a: Account) => void;
  close: () => void;
}) {
  return (
    <Editor
      title={account ? "编辑账号" : "新增账号"}
      fields={[
        {
          name: "registered_name",
          label: "注册名义（个人或公司）",
          required: true,
          value: account?.registered_name,
        },
        {
          name: "identifier",
          label: "账号标识",
          required: true,
          value: account?.identifier,
        },
        {
          name: "tool_id",
          label: "所属工具",
          required: true,
          options: tools
            .filter((t) => t.is_active || t.id === account?.tool_id)
            .map((t) => [String(t.id), t.name]),
          value: account?.tool_id,
        },
        {
          name: "shared",
          label: "使用方式",
          required: true,
          options: [
            ["false", "个人使用"],
            ["true", "共享使用"],
          ],
          value: String(account?.shared || false),
        },
        {
          name: "owner_user_id",
          label: "负责人",
          options: people
            .filter((p) => p.is_active || p.id === account?.owner_user_id)
            .map((p) => [String(p.id), personName(people, p.id)]),
          value: account?.owner_user_id,
        },
        {
          name: "status",
          label: "状态",
          required: true,
          options: choices(["active", "inactive"]),
          value: account?.status || "active",
        },
        {
          name: "notes",
          label: "使用说明",
          type: "textarea",
          value: account?.notes,
        },
      ]}
      onClose={close}
      onSave={async (v) => {
        if (v.shared === "true" && !v.owner_user_id)
          throw new Error("请为共享账号选择负责人。");
        const result = await api<Account>(
          account ? "accounts/" + account.id : "accounts",
          account ? "PATCH" : "POST",
          {
            ...v,
            tool_id: Number(v.tool_id),
            shared: v.shared === "true",
            owner_user_id: Number(v.owner_user_id) || null,
          },
        );
        done(result);
      }}
    />
  );
}

export function AccountsPage() {
  const admin = useAuth().user?.role === "admin";
  const navigate = useNavigate();
  const [query, setQuery] = useState(""),
    [tool, setTool] = useState(""),
    [owner, setOwner] = useState(""),
    [status, setStatus] = useState(""),
    [plan, setPlan] = useState(""),
    [due, setDue] = useState("");
  const [editor, setEditor] = useState("");
  const { data, error, reload } = useResource("accounts" + admin, () =>
    Promise.all([
      api<Account[]>("accounts"),
      api<Subscription[]>("subscriptions"),
      admin ? api<Person[]>("people") : [],
      admin ? api<Tool[]>("tools") : [],
    ]),
  );
  if (!data) return <LoadState error={error} reload={reload} />;
  const [accounts, subs, people, tools] = data;
  const unique = (values: string[]): [string, string][] =>
    Array.from(new Set(values))
      .sort()
      .map((v) => [v, v]);
  const rows = accounts.filter(
    (a) =>
      (!status || a.status === status) &&
      (!owner || String(a.owner_user_id) === owner) &&
      (!tool || a.tool_name === tool) &&
      (a.registered_name + " " + a.identifier)
        .toLowerCase()
        .includes(query.trim().toLowerCase()) &&
      (!(plan || due) ||
        subs.some(
          (s) =>
            s.account_id === a.id &&
            (!plan || s.plan_name === plan) &&
            (!due || s.next_renewal_date <= due),
        )),
  );
  return (
    <main className="ledger-page">
      <PageHead
        title={admin ? "账号台账" : "我的账号"}
        subtitle={
          admin
            ? "查看注册信息、使用关系与套餐续费日期。"
            : "查看分配给你的账号、设备与使用说明。"
        }
      >
        {admin && (
          <>
            <button onClick={() => setEditor("tool")}>登记工具</button>
            <button
              className="ledger-primary"
              onClick={() => setEditor("account")}
            >
              ＋ 新增账号
            </button>
          </>
        )}
      </PageHead>
      <section className="ledger-card">
        <div className="ledger-section">
          <h2>账号目录</h2>
          <span>{rows.length} 个账号</span>
        </div>
        <div className="ledger-toolbar">
          <Search
            value={query}
            onChange={setQuery}
            placeholder="搜索注册名义或账号标识"
          />
          <Filter
            name="全部工具"
            options={unique(accounts.map((a) => a.tool_name))}
            value={tool}
            onChange={setTool}
          />
          <Filter
            name="全部状态"
            options={choices(["active", "inactive", "archived"])}
            value={status}
            onChange={setStatus}
          />
          {admin && (
            <Filter
              name="全部负责人"
              value={owner}
              onChange={setOwner}
              options={people.map((p) => [
                String(p.id),
                personName(people, p.id),
              ])}
            />
          )}
          <Filter
            name="全部套餐"
            options={unique(subs.map((s) => s.plan_name))}
            value={plan}
            onChange={setPlan}
          />
          <label>
            续费截至{" "}
            <input
              aria-label="续费截至"
              type="date"
              value={due}
              onChange={(e) => setDue(e.target.value)}
            />
          </label>
        </div>
        <Table
          heads={[
            "注册名义 / 账号标识",
            "工具",
            "使用方式",
            ...(admin ? ["负责人"] : []),
            "套餐 / 续费日",
            "状态",
          ]}
          rows={rows.map((a) => [
            <Link className="ledger-identity" to={"/accounts/" + a.id}>
              <b>{a.registered_name}</b>
              <small>{a.identifier}</small>
            </Link>,
            a.tool_name,
            a.shared ? "共享" : "个人",
            ...(admin ? [personName(people, a.owner_user_id)] : []),
            subs
              .filter((s) => s.account_id === a.id)
              .map((s) => (
                <div key={s.id}>
                  {s.plan_name}
                  <small>{s.next_renewal_date}</small>
                </div>
              )),
            <Badge value={a.status} />,
          ])}
          empty="没有符合条件的账号"
        />
      </section>
      {editor === "account" && (
        <AccountEditor
          tools={tools}
          people={people}
          close={() => setEditor("")}
          done={(a) => navigate("/accounts/" + a.id)}
        />
      )}
      {editor === "tool" && (
        <Editor
          title="登记工具"
          fields={[
            { name: "name", label: "工具名称", required: true },
            { name: "vendor", label: "厂商", required: true },
          ]}
          onClose={() => setEditor("")}
          onSave={async (v) => {
            await api("tools", "POST", v);
            reload();
          }}
        />
      )}
    </main>
  );
}
