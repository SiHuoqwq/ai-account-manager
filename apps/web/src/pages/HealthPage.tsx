import { api, useResource } from "../business/data";
import { PageHead, LoadState } from "../business/ui";
export function HealthPage() {
  const { data, error, reload } = useResource("health", () =>
    api<{ status: string }>("health"),
  );
  return (
    <main className="ledger-page">
      <PageHead title="服务状态" />
      <section className="ledger-card">
        {data ? (
          <div className="ledger-section">
            <h2>接口服务</h2>
            <span>{data.status === "ok" ? "运行正常" : "状态异常"}</span>
          </div>
        ) : (
          <LoadState error={error} reload={reload} />
        )}
      </section>
    </main>
  );
}
