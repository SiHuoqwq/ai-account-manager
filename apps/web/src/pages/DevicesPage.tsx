import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../features/auth/AuthProvider";
import {
  api,
  useResource,
  personName,
  labels,
  type Device,
  type Person,
  type Account,
} from "../business/data";
import {
  PageHead,
  Table,
  Badge,
  Filter,
  Search,
  Editor,
  LoadState,
  choices,
  type Field,
} from "../business/ui";
const types = ["laptop", "desktop", "tablet", "phone", "other"];
export function DevicesPage() {
  const admin = useAuth().user?.role === "admin";
  const [params] = useSearchParams();
  const [editing, setEditing] = useState<Device | null | undefined>(),
    [query, setQuery] = useState(params.get("q") || ""),
    [kind, setKind] = useState("");
  const { data, error, reload } = useResource("devices" + admin, () =>
    Promise.all([
      api<Device[]>("devices"),
      api<Account[]>("accounts"),
      admin ? api<Person[]>("people") : [],
    ]),
  );
  if (!data) return <LoadState error={error} reload={reload} />;
  const [devices, accounts, people] = data;
  const rows = devices.filter(
    (d) =>
      (!kind || kind === d.device_type) &&
      [d.name, d.device_number, d.department]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  const fields: Field[] = [
    { name: "name", label: "设备名称", required: true, value: editing?.name },
    ...(!editing
      ? [{ name: "device_number", label: "设备编号", required: true }]
      : []),
    {
      name: "device_type",
      label: "设备类型",
      required: true,
      options: choices(types),
      value: editing?.device_type || "laptop",
    },
    { name: "department", label: "部门", value: editing?.department },
    {
      name: "user_id",
      label: "使用人",
      options: people.map((p) => [String(p.id), personName(people, p.id)]),
      value: editing?.user_id,
    },
    {
      name: "status",
      label: "设备状态",
      required: true,
      options: choices(["active", "inactive", "retired"]),
      value: editing?.status || "active",
    },
    {
      name: "notes",
      label: "设备备注",
      type: "textarea",
      value: editing?.notes,
    },
  ];
  return (
    <main className="ledger-page">
      <PageHead
        title={admin ? "设备管理" : "我的设备"}
        subtitle="按设备查看当前登录的工具账号。"
      >
        {admin && (
          <button className="ledger-primary" onClick={() => setEditing(null)}>
            ＋ 新增设备
          </button>
        )}
      </PageHead>
      <section className="ledger-card">
        <div className="ledger-section">
          <h2>设备清单</h2>
          <span>{rows.length} 台设备</span>
        </div>
        <div className="ledger-toolbar">
          <Search
            value={query}
            onChange={setQuery}
            placeholder="搜索设备、编号或部门"
          />
          <Filter
            name="全部类型"
            value={kind}
            onChange={setKind}
            options={choices(types)}
          />
        </div>
        <Table
          heads={[
            "设备 / 编号",
            "类型",
            "部门",
            ...(admin ? ["使用人"] : []),
            "登录账号",
            "状态",
            ...(admin ? ["操作"] : []),
          ]}
          rows={rows.map((d) => [
            <>
              <b>{d.name}</b>
              <small>{d.device_number}</small>
            </>,
            labels[d.device_type],
            d.department || "—",
            ...(admin ? [personName(people, d.user_id)] : []),
            accounts
              .filter((a) => a.active_device_ids.includes(d.id))
              .map((a) => (
                <div key={a.id}>
                  <Link to={"/accounts/" + a.id}>{a.registered_name}</Link>
                </div>
              )),
            <Badge value={d.status} />,
            ...(admin
              ? [
                  d.status === "active" && (
                    <button onClick={() => setEditing(d)}>编辑</button>
                  ),
                ]
              : []),
          ])}
        />
      </section>
      {editing !== undefined && (
        <Editor
          title={editing ? "编辑设备" : "新增设备"}
          fields={fields}
          onClose={() => setEditing(undefined)}
          onSave={async (v) => {
            await api(
              editing ? "devices/" + editing.id : "devices",
              editing ? "PATCH" : "POST",
              { ...v, user_id: Number(v.user_id) || null },
            );
            reload();
          }}
        />
      )}
    </main>
  );
}
