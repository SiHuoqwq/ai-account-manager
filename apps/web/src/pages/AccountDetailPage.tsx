import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../features/auth/AuthProvider";
import {
  api,
  personName,
  today,
  useResource,
  type Account,
  type Assignment,
  type Device,
  type Person,
  type Renewal,
  type Subscription,
  type Tool,
} from "../business/data";
import { PageHead, LoadState, Table, Editor, Badge } from "../business/ui";
import { AccountEditor } from "./AccountsPage";
import { AccountActivity } from "../business/AccountActivity";
import { SubscriptionPanel } from "../business/SubscriptionPanel";

export function AccountDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const [tab, setTab] = useState("基本信息"),
    [action, setAction] = useState(""),
    [ending, setEnding] = useState<Assignment>();
  const filter = "?account_id=" + id;
  const { data, error, reload } = useResource(
    "account" + id + admin,
    async () => {
      const account = await api<Account>("accounts/" + id);
      return Promise.all([
        account,
        api<Assignment[]>("assignments" + filter),
        api<Device[]>("devices"),
        api<Subscription[]>("subscriptions" + filter),
        admin ? api<Assignment[]>("device-assignments" + filter) : [],
        admin ? api<Person[]>("people") : [],
        admin ? api<Tool[]>("tools") : [],
        admin ? api<Renewal[]>("renewals") : [],
      ]);
    },
  );
  if (!data) return <LoadState error={error} reload={reload} />;
  const [
    a,
    assignments,
    devices,
    subscriptions,
    bindings,
    people,
    tools,
    renewals,
  ] = data;
  const editable = admin && a.status === "active";
  const isDevices = tab === "登录设备";
  const endpoint = isDevices ? "device-assignments" : "assignments";
  const links = (isDevices ? bindings : assignments).filter(
    (r) =>
      admin ||
      (r.status === "active" &&
        r.start_date <= today() &&
        (!r.end_date || r.end_date >= today())),
  );
  const deviceName = (id?: number) =>
    devices.find((d) => d.id === id)?.name || "设备 #" + id;
  const close = () => {
    setAction("");
    setEnding(undefined);
  };
  return (
    <main className="ledger-page">
      <Link className="ledger-back" to="/accounts">
        ← 返回账号列表
      </Link>
      <PageHead title={a.registered_name} subtitle={a.identifier}>
        {editable && (
          <button onClick={() => setAction("edit")}>编辑账号</button>
        )}
        {admin && a.status !== "archived" && (
          <button onClick={() => setAction("archive")}>归档</button>
        )}
      </PageHead>
      <nav className="ledger-tabs" aria-label="账号详情栏目">
        {[
          "基本信息",
          "使用人员",
          "登录设备",
          "套餐费用",
          ...(admin ? ["关联任务", "审计记录"] : []),
        ].map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </nav>
      {tab === "基本信息" && (
        <section className="ledger-card">
          <div className="ledger-section">
            <h2>{a.tool_name}</h2>
            <Badge value={a.status} />
          </div>
          <dl className="ledger-facts">
            <div>
              <dt>注册名义</dt>
              <dd>{a.registered_name}</dd>
            </div>
            <div>
              <dt>账号标识</dt>
              <dd>{a.identifier}</dd>
            </div>
            <div>
              <dt>使用方式</dt>
              <dd>{a.shared ? "共享账号" : "个人账号"}</dd>
            </div>
            {admin && (
              <>
                <div>
                  <dt>开通经办人</dt>
                  <dd>{personName(people, a.opened_by_user_id)}</dd>
                </div>
                <div>
                  <dt>当前负责人</dt>
                  <dd>{personName(people, a.owner_user_id)}</dd>
                </div>
              </>
            )}
            <div>
              <dt>使用说明</dt>
              <dd>{a.notes || "未填写"}</dd>
            </div>
          </dl>
        </section>
      )}
      {(tab === "使用人员" || isDevices) && (
        <section className="ledger-card">
          <div className="ledger-section">
            <h2>{tab}</h2>
            {editable && (
              <button onClick={() => setAction("bind")}>
                {isDevices ? "绑定设备" : "分配员工"}
              </button>
            )}
          </div>
          {isDevices && !admin ? (
            <Table
              heads={["设备名称", "设备编号"]}
              rows={devices
                .filter((d) => a.active_device_ids.includes(d.id))
                .map((d) => [d.name, d.device_number])}
            />
          ) : (
            <Table
              heads={[
                isDevices ? "设备" : "使用人员",
                "开始日期",
                "结束日期",
                "状态",
                "备注",
                ...(admin ? ["操作"] : []),
              ]}
              rows={links.map((r) => [
                isDevices
                  ? deviceName(r.device_id)
                  : admin
                    ? personName(people, r.user_id)
                    : user?.email,
                r.start_date,
                r.end_date || "—",
                <Badge value={r.status} />,
                r.notes || "—",
                ...(admin
                  ? [
                      r.status === "active" && (
                        <button
                          onClick={() => {
                            setEnding(r);
                            setAction("end");
                          }}
                        >
                          结束绑定
                        </button>
                      ),
                    ]
                  : []),
              ])}
            />
          )}
        </section>
      )}
      {(tab === "关联任务" || tab === "审计记录") && (
        <AccountActivity id={a.id} showAudit={tab === "审计记录"} />
      )}
      {tab === "套餐费用" && (
        <SubscriptionPanel
          accountId={a.id}
          subscriptions={subscriptions}
          renewals={
            admin ? renewals.filter((r) => r.account_id === a.id) : undefined
          }
          editable={editable}
          reload={reload}
        />
      )}
      {action === "edit" && (
        <AccountEditor
          account={a}
          people={people}
          tools={tools}
          close={close}
          done={reload}
        />
      )}
      {action === "archive" && (
        <Editor
          title="归档账号"
          description={
            "确认归档「" + a.registered_name + "」？员工将无法继续查看此账号。"
          }
          fields={[]}
          onClose={close}
          onSave={async () => {
            await api("accounts/" + id, "DELETE");
            reload();
          }}
        />
      )}
      {action === "bind" && (
        <Editor
          title={isDevices ? "绑定设备" : "分配员工"}
          onClose={close}
          fields={[
            {
              name: "target",
              label: isDevices ? "设备" : "员工",
              required: true,
              options: isDevices
                ? devices
                    .filter(
                      (d) =>
                        d.status === "active" &&
                        !a.active_device_ids.includes(d.id),
                    )
                    .map((d) => [
                      String(d.id),
                      d.name + " · " + d.device_number,
                    ])
                : people
                    .filter(
                      (p) => p.is_active && !a.active_user_ids.includes(p.id),
                    )
                    .map((p) => [String(p.id), personName(people, p.id)]),
            },
            {
              name: "start_date",
              label: "开始日期",
              type: "date",
              required: true,
              value: today(),
            },
            { name: "end_date", label: "结束日期", type: "date" },
            { name: "notes", label: "备注", type: "textarea" },
          ]}
          onSave={async ({ target, ...v }) => {
            await api(endpoint, "POST", {
              ...v,
              account_id: a.id,
              [isDevices ? "device_id" : "user_id"]: Number(target),
              end_date: v.end_date || null,
            });
            reload();
          }}
        />
      )}
      {action === "end" && ending && (
        <Editor
          title="结束绑定"
          fields={[
            {
              name: "end_date",
              label: "结束日期",
              type: "date",
              required: true,
              value: today(),
              min: ending.start_date,
            },
            { name: "notes", label: "处理说明", type: "textarea" },
          ]}
          onClose={close}
          onSave={async (v) => {
            await api(endpoint + "/" + ending.id + "/end", "POST", v);
            reload();
          }}
        />
      )}
    </main>
  );
}
