import { useEffect, useState } from "react";

import styles from "./HealthPage.module.css";

export function HealthPage() {
  const [status, setStatus] = useState("loading");

  useEffect(() => {
    fetch("/api/health")
      .then((response) => {
        if (!response.ok) {
          throw new Error("Health request failed");
        }
        return response.json();
      })
      .then((payload: { status: string }) => setStatus(payload.status))
      .catch(() => setStatus("unavailable"));
  }, []);

  return (
    <main className={styles.page}>
      <section className={styles.card}>
        <p className={styles.eyebrow}>Internal AI Account Manager</p>
        <h1 className={styles.title}>Application shell</h1>
        <p className={styles.status}>API health: {status}</p>
      </section>
    </main>
  );
}
