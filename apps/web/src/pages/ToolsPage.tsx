import { useState } from "react";
import { api, useResource, type Tool } from "../business/data";
import { Editor, PageHead, Table, LoadState, Search } from "../business/ui";
export function ToolsPage() {
  const [query, setQuery] = useState(""),
    [editing, setEditing] = useState<Tool | null | undefined>();
  const { data, error, reload } = useResource("tools", () =>
    api<Tool[]>("tools"),
  );
  if (!data) return <LoadState error={error} reload={reload} />;
  const rows = data.filter((t) =>
    (t.name + " " + t.vendor)
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  return (
    <main className="ledger-page">
      <PageHead
        title="工具目录"
        subtitle="维护可供账号登记使用的工具、厂商和登录入口。"
      >
        <button className="ledger-primary" onClick={() => setEditing(null)}>
          ＋ 登记工具
        </button>
      </PageHead>
      <section className="ledger-card">
        <div className="ledger-toolbar">
          <Search
            placeholder="搜索工具或厂商"
            value={query}
            onChange={setQuery}
          />
        </div>
        <Table
          heads={["工具名称", "厂商", "默认登录入口", "状态", "操作"]}
          rows={rows.map((t) => [
            <b>{t.name}</b>,
            t.vendor,
            t.login_url || "—",
            t.is_active ? "已启用" : "已停用",
            <button onClick={() => setEditing(t)}>编辑</button>,
          ])}
        />
      </section>
      {editing !== undefined && (
        <Editor
          title={editing ? "编辑工具" : "登记工具"}
          onClose={() => setEditing(undefined)}
          fields={[
            {
              name: "name",
              label: "工具名称",
              required: true,
              value: editing?.name,
            },
            {
              name: "vendor",
              label: "厂商",
              required: true,
              value: editing?.vendor,
            },
            {
              name: "website_url",
              label: "官方网站",
              type: "url",
              value: editing?.website_url,
            },
            {
              name: "login_url",
              label: "默认登录入口",
              type: "url",
              value: editing?.login_url,
            },
            ...(editing
              ? [
                  {
                    name: "is_active",
                    label: "启用状态",
                    required: true,
                    options: [
                      ["true", "已启用"],
                      ["false", "已停用"],
                    ] as [string, string][],
                    value: String(editing.is_active),
                  },
                ]
              : []),
          ]}
          onSave={async (v) => {
            await api(
              editing ? "tools/" + editing.id : "tools",
              editing ? "PATCH" : "POST",
              {
                ...v,
                website_url: v.website_url || null,
                login_url: v.login_url || null,
                ...(editing ? { is_active: v.is_active === "true" } : {}),
              },
            );
            reload();
          }}
        />
      )}
    </main>
  );
}
