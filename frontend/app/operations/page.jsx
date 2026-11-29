 "use client";

/**
 * /operations page: health of the reports/notifications modules and the outbox
 * dead-letter list, with a retry button for each failed event.
 */

import { useCallback, useEffect, useState } from "react";

const API = "/api/backend";
const services = [
  { name: "Reports / RabbitMQ", path: "/api/v1/reports/health", note: "Configuration check only; it does not prove a worker is consuming jobs." },
  { name: "Notifications / Kafka", path: "/api/v1/notifications/health", note: "Configuration check only; verify the consumer separately." },
];

export default function OperationsPage() {
  const [health, setHealth] = useState({});
  const [refreshing, setRefreshing] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [deadLetters, setDeadLetters] = useState(null);
  const [deadError, setDeadError] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    setRefreshing(true);
    const entries = await Promise.all(services.map(async (service) => {
      try {
        const response = await fetch(`${API}${service.path}`, { cache: "no-store" });
        const data = await response.json().catch(() => ({}));
        return [service.path, { ok: response.ok, data }];
      } catch (error) {
        return [service.path, { ok: false, data: { detail: error.message || "Backend unavailable" } }];
      }
    }));
    setHealth(Object.fromEntries(entries));
    setRefreshing(false);
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  async function loadDeadLetters(event) {
    event.preventDefault(); setDeadError(""); setNotice(""); setDeadLetters(null);
    try {
      const response = await fetch(`${API}/api/v1/admin/outbox/dead-letters?limit=50`, {
        headers: { "X-Admin-API-Key": apiKey }, cache: "no-store",
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
      setDeadLetters(data);
    } catch (error) { setDeadError(error.message || "Could not load dead letters."); }
  }

  async function retry(id) {
    setBusyId(id); setDeadError(""); setNotice("");
    try {
      const response = await fetch(`${API}/api/v1/admin/outbox/${id}/retry`, {
        method: "POST", headers: { "X-Admin-API-Key": apiKey },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Retry failed (${response.status})`);
      setNotice(data.message || `Event ${id} queued for retry.`);
      await loadDeadLetters({ preventDefault() {} });
    } catch (error) { setDeadError(error.message || "Could not retry event."); }
    finally { setBusyId(null); }
  }

  return <div className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
    <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-3xl">
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">Backend observability</p>
        <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">Operations</h1>
        <p className="mt-4 text-lg leading-relaxed text-muted">Inspect broker configuration and review dead-letter events from the transactional outbox.</p>
      </div>
      <button onClick={refresh} disabled={refreshing} className="self-start rounded-xl border border-line px-4 py-2.5 text-sm font-semibold hover:bg-sunken disabled:opacity-50">{refreshing ? "Refreshing…" : "Refresh status"}</button>
    </header>

    <div className="mt-8 grid gap-4 md:grid-cols-2">
      {services.map((service) => {
        const item = health[service.path];
        const healthy = item?.ok && item.data?.status === "configured";
        return <section key={service.path} className="rounded-2xl border border-line bg-surface p-5">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-semibold">{service.name}</h2>
            <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${!item ? "bg-sunken text-muted" : healthy ? "bg-success-soft text-success" : "bg-danger-soft text-danger"}`}>{!item ? "Checking" : healthy ? "Configured" : "Needs attention"}</span>
          </div>
          <p className="mt-2 text-sm text-muted">{service.note}</p>
          <pre className="mt-4 overflow-auto rounded-xl bg-sunken p-3 text-xs">{JSON.stringify(item?.data ?? { status: "checking" }, null, 2)}</pre>
        </section>;
      })}
    </div>

    <section className="mt-6 rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <h2 className="text-xl font-semibold">Transactional outbox dead letters</h2>
      <p className="mt-1 text-sm leading-relaxed text-muted">The admin key is sent only in the request header to your own backend proxy. It is kept in component memory and is not stored in browser storage. Do not use this page on an untrusted shared computer.</p>
      <form onSubmit={loadDeadLetters} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input type="password" autoComplete="off" value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder="ADMIN_API_KEY" aria-label="Admin API key" className="min-w-0 flex-1 rounded-xl border border-line bg-paper px-3 py-2.5 text-sm"/>
        <button type="submit" disabled={!apiKey.trim()} className="rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-brand-ink disabled:opacity-50">Load dead letters</button>
      </form>
      {deadError ? <p role="alert" className="mt-3 rounded-lg bg-danger-soft p-3 text-sm text-danger">{deadError}</p> : null}
      {notice ? <p role="status" className="mt-3 rounded-lg bg-success-soft p-3 text-sm text-success">{notice}</p> : null}
      {deadLetters !== null ? <div className="mt-4 overflow-x-auto">
        {deadLetters.length === 0 ? <p className="rounded-xl bg-sunken p-4 text-sm text-muted">No dead-letter events found.</p> : <table className="w-full min-w-[640px] text-left text-sm">
          <thead><tr className="border-b border-line text-muted"><th className="p-3">ID</th><th className="p-3">Event</th><th className="p-3">Attempts</th><th className="p-3">Last error</th><th className="p-3">Action</th></tr></thead>
          <tbody>{deadLetters.map((event) => <tr key={event.id} className="border-b border-line last:border-0"><td className="p-3 font-mono">{event.id}</td><td className="p-3">{event.event_type}</td><td className="p-3">{event.attempts}</td><td className="max-w-xs p-3 break-words text-muted">{event.last_error || "—"}</td><td className="p-3"><button onClick={() => retry(event.id)} disabled={busyId === event.id} className="rounded-lg border border-line px-3 py-1.5 text-xs font-semibold hover:bg-sunken disabled:opacity-50">{busyId === event.id ? "Retrying…" : "Retry"}</button></td></tr>)}</tbody>
        </table>}
      </div> : null}
    </section>
  </div>;
}
