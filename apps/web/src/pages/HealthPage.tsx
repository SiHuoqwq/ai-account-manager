import { useEffect, useState } from "react";

export function HealthPage() {
  const [status, setStatus] = useState("loading");

  useEffect(() => {
    fetch("/api/health")
      .then((response) => response.json())
      .then((payload: { status: string }) => setStatus(payload.status))
      .catch(() => setStatus("unavailable"));
  }, []);

  return (
    <main className="min-h-screen bg-slate-950 p-8 text-slate-100">
      <section className="mx-auto max-w-3xl rounded-xl bg-slate-900 p-8 shadow-lg">
        <p className="text-sm uppercase tracking-widest text-sky-400">Internal AI Account Manager</p>
        <h1 className="mt-3 text-3xl font-semibold">Application shell</h1>
        <p className="mt-4 text-slate-300">API health: {status}</p>
      </section>
    </main>
  );
}
