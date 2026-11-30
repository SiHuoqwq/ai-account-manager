import { Children, useEffect, useState } from "react";
import { useAuth } from "../auth/AuthProvider";

type Dashboard = {
  account_count: number;
  monthly_cny_cost: string;
  allocated_employee_cost_cny: string;
  unallocated_cost_cny: string;
  missing_exchange_rate_count: number;
  renewal_queue: Array<{ subscription_id: number; next_renewal_date: string; days_until_renewal: number }>;
  inactive_subscriptions: Array<{ subscription_id: number }>;
  missing_owners: Array<{ account_id: number; registered_name: string }>;
  duplicate_candidates: Array<{ subscription_ids: number[]; plan_name: string }>;
  offboarding_risks: Array<{ assignment_id: number; account_id: number; user_id: number }>;
};

const cardStyle = { background: "#13232a", border: "1px solid #29434a", borderRadius: 16, padding: 20 };

export function DashboardPage() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [generationStatus, setGenerationStatus] = useState("");

  async function generateAlerts() {
    setGenerationStatus("Generating reminders…");
    try {
      const response = await fetch("/api/alerts/generate", { method: "POST", credentials: "include" });
      if (!response.ok) throw new Error("Unable to generate reminders");
      const result = await response.json() as { notifications: unknown[] };
      setGenerationStatus(`${result.notifications.length} new notifications`);
    } catch {
      setGenerationStatus("Unable to generate reminders");
    }
  }

  useEffect(() => {
    fetch("/api/dashboard", { credentials: "include" })
      .then((response) => {
        if (!response.ok) throw new Error("Unable to load dashboard");
        return response.json() as Promise<Dashboard>;
      })
      .then(setDashboard)
      .catch((reason: Error) => setError(reason.message));
  }, []);

  if (error) return <main style={{ padding: 32, color: "#ffb4a2", background: "#0b1518", minHeight: "100vh" }}>{error}</main>;
  if (!dashboard) return <main style={{ padding: 32, color: "#b8ccd0", background: "#0b1518", minHeight: "100vh" }}>Loading dashboard...</main>;

  return (
    <main style={{ minHeight: "100vh", padding: "48px 6vw", background: "#0b1518", color: "#e4f1f2", fontFamily: "'IBM Plex Mono', monospace" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "end", gap: 24, marginBottom: 36 }}>
        <div>
          <p style={{ color: "#8bd3c7", letterSpacing: "0.16em", fontSize: 12, margin: 0 }}>AI ACCOUNT CONTROL</p>
          <h1 style={{ fontFamily: "'Bricolage Grotesque', sans-serif", fontSize: "clamp(2.2rem, 5vw, 4.5rem)", lineHeight: 0.95, margin: "12px 0 0", maxWidth: 640 }}>Administrator dashboard</h1>
        </div>
        <a href="/billing" style={{ color: "#0b1518", background: "#8bd3c7", borderRadius: 999, padding: "12px 18px", textDecoration: "none", fontWeight: 700, whiteSpace: "nowrap" }}>Open cost report ↗</a>
      </header>
      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 14, marginBottom: 14 }}>
        <div style={cardStyle}><span style={{ color: "#8da8ae", fontSize: 12 }}>ACTIVE ACCOUNTS</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>{dashboard.account_count}</strong></div>
        <div style={{ ...cardStyle, background: "#8bd3c7", color: "#0b1518" }}><span style={{ fontSize: 12 }}>MONTHLY CNY COST</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>¥{dashboard.monthly_cny_cost}</strong></div>
        <div style={cardStyle}><span style={{ color: "#8da8ae", fontSize: 12 }}>RENEWAL QUEUE</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>{dashboard.renewal_queue.length}</strong></div>
        <div style={cardStyle}><span style={{ color: "#8da8ae", fontSize: 12 }}>OFFBOARDING RISKS</span><strong style={{ display: "block", fontSize: 34, marginTop: 12 }}>{dashboard.offboarding_risks.length}</strong></div>
      </section>
      <p>Allocated employee cost ¥{dashboard.allocated_employee_cost_cny} · Unallocated cost ¥{dashboard.unallocated_cost_cny}</p>
      {dashboard.missing_exchange_rate_count > 0 && <p role="status">{dashboard.missing_exchange_rate_count} subscriptions need exchange rate information. The CNY total includes priced subscriptions only.</p>}
      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 14 }}>
        <Panel title="Renewal queue"><List empty="No renewal reminders.">{dashboard.renewal_queue.map((item) => <li key={item.subscription_id}>Subscription #{item.subscription_id}<small>{item.days_until_renewal} days · {item.next_renewal_date}</small></li>)}</List></Panel>
        <Panel title="Needs attention"><List empty="No open alerts.">{dashboard.missing_owners.map((item) => <li key={item.account_id}>Missing owner · {item.registered_name}<small>Account #{item.account_id}</small></li>)}{dashboard.inactive_subscriptions.map((item) => <li key={item.subscription_id}>Inactive subscription<small>Subscription #{item.subscription_id}</small></li>)}</List></Panel>
        <Panel title="Duplicate candidates"><List empty="No duplicate candidates.">{dashboard.duplicate_candidates.map((item, index) => <li key={index}>{item.plan_name}<small>Subscriptions #{item.subscription_ids.join(" / ")}</small></li>)}</List></Panel>
        <Panel title="Offboarding risks"><List empty="No offboarding risks.">{dashboard.offboarding_risks.map((item) => <li key={item.assignment_id}>Account #{item.account_id} · User #{item.user_id}</li>)}</List></Panel>
      </section>
      <p><button onClick={generateAlerts}>Generate today's notifications</button> <a href="/notifications" style={{ color: "#8bd3c7" }}>View notifications</a> <span role="status">{generationStatus}</span></p>
    </main>
  );
}

export function NotificationsPage() {
  const { user } = useAuth();
  const [notifications, setNotifications] = useState<Array<{ id: number; notification_type: string; entity_type: string; entity_id: number; trigger_date: string; status: string }> | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    fetch("/api/notifications", { credentials: "include" })
      .then((response) => { if (!response.ok) throw new Error(); return response.json(); })
      .then(setNotifications).catch(() => setError(true));
  }, []);
  return <main style={{ padding: "48px 6vw", minHeight: "100vh", background: "#0b1518", color: "#e4f1f2" }}>
    {user?.role === "admin" && <a href="/" style={{ color: "#8bd3c7" }}>← Dashboard</a>}
    <h1>Notifications</h1>
    {error ? <p role="alert">Unable to load notifications.</p> : notifications === null ? <p>Loading…</p> : <List empty="No notifications.">{notifications.map((item) => <li key={item.id}>{item.notification_type.replace(/_/g, " ")} · {item.entity_type} #{item.entity_id} · {item.trigger_date} · {item.status}</li>)}</List>}
  </main>;
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return <section style={cardStyle}><h2 style={{ fontSize: 14, margin: 0, color: "#8bd3c7", letterSpacing: "0.08em", textTransform: "uppercase" }}>{title}</h2>{children}</section>;
}

function List({ empty, children }: { empty: string; children: React.ReactNode }) {
  const items = Children.toArray(children);
  return <ul style={{ padding: 0, margin: "18px 0 0", listStyle: "none", color: "#d4e2e4" }}>{items.length ? items : <li style={{ color: "#8da8ae" }}>{empty}</li>}</ul>;
}
