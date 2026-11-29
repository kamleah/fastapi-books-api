"use client";

/**
 * /mcp page: a small console for exploring the MCP server (tools, resources, prompts)
 * through /api/mcp.
 */

import Link from "next/link";
import { useCallback, useMemo, useRef, useState } from "react";
import { useAuth } from "@/components/auth/AuthProvider";
import Button, { Spinner } from "@/components/ui/Button";

const PROTOCOL_VERSION = "2025-11-25";

function parseMcpPayload(text) {
  const trimmed = text.trim();
  if (!trimmed) return null;
  try { return JSON.parse(trimmed); } catch {}
  const dataLines = trimmed.split(/\r?\n/).filter((line) => line.startsWith("data:"));
  for (const line of dataLines) {
    try { return JSON.parse(line.slice(5).trim()); } catch {}
  }
  return { raw: trimmed };
}

export default function McpConsolePage() {
  const { loading: authLoading, authenticated, user } = useAuth();
  const [sessionId, setSessionId] = useState("");
  const sessionIdRef = useRef("");
  const protocolVersionRef = useRef(PROTOCOL_VERSION);
  const requestIdRef = useRef(1);
  const [initialized, setInitialized] = useState(false);
  const [busy, setBusy] = useState(false);
  const [tools, setTools] = useState([]);
  const [selectedTool, setSelectedTool] = useState("");
  const [argumentsText, setArgumentsText] = useState("{}");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const selected = useMemo(() => tools.find((tool) => tool.name === selectedTool), [tools, selectedTool]);

  const rpc = useCallback(async ({ method, params = {}, id, session = true }) => {
    const headers = {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
    };
    const activeSessionId = sessionIdRef.current;
    if (activeSessionId && session) {
      headers["mcp-session-id"] = activeSessionId;
      headers["mcp-protocol-version"] = protocolVersionRef.current;
    }
    const response = await fetch("/api/mcp", {
      method: "POST",
      headers,
      body: JSON.stringify({ jsonrpc: "2.0", ...(id !== undefined ? { id } : {}), method, params }),
      cache: "no-store",
    });
    const newSessionId = response.headers.get("mcp-session-id");
    if (newSessionId) { sessionIdRef.current = newSessionId; setSessionId(newSessionId); }
    const text = await response.text();
    const payload = parseMcpPayload(text);
    if (!response.ok) {
      const detail = payload?.error?.message || payload?.detail || payload?.raw || `MCP request failed (${response.status}).`;
      throw new Error(detail);
    }
    if (payload?.error) throw new Error(payload.error.message || "MCP JSON-RPC error.");
    return payload;
  }, []);

  async function initialize() {
    setBusy(true); setError(""); setResult(null); setTools([]); sessionIdRef.current = ""; setSessionId(""); requestIdRef.current = 1; setInitialized(false);
    try {
      const payload = await rpc({
        method: "initialize",
        id: requestIdRef.current++,
        session: false,
        params: {
          protocolVersion: PROTOCOL_VERSION,
          capabilities: {},
          clientInfo: { name: "books-ai-frontend", version: "1.0.0" },
        },
      });
      const negotiated = payload?.result?.protocolVersion || PROTOCOL_VERSION;
      protocolVersionRef.current = negotiated;
      setInitialized(true);
      await rpc({ method: "notifications/initialized", params: {} });
      setResult(payload.result);
    } catch (caught) {
      setError(caught.message || "Could not initialize MCP.");
    } finally { setBusy(false); }
  }

  async function discoverTools() {
    setBusy(true); setError("");
    try {
      const payload = await rpc({ method: "tools/list", id: requestIdRef.current++ });
      const list = payload?.result?.tools || [];
      setTools(list);
      setSelectedTool((current) => list.some((tool) => tool.name === current) ? current : list[0]?.name || "");
      setResult(payload?.result || payload);
    } catch (caught) { setError(caught.message || "Could not discover MCP tools."); }
    finally { setBusy(false); }
  }

  async function callTool(event) {
    event.preventDefault();
    setBusy(true); setError(""); setResult(null);
    try {
      const args = JSON.parse(argumentsText || "{}");
      const payload = await rpc({
        method: "tools/call",
        id: requestIdRef.current++,
        params: { name: selectedTool, arguments: args },
      });
      setResult(payload?.result || payload);
    } catch (caught) {
      setError(caught instanceof SyntaxError ? "Tool arguments must be valid JSON." : caught.message || "Tool call failed.");
    } finally { setBusy(false); }
  }

  async function endSession() {
    sessionIdRef.current = ""; setSessionId(""); setInitialized(false); setTools([]); setSelectedTool(""); setResult(null);
    setError("Local MCP session state cleared. The server session will expire according to its configured timeout.");
  }

  if (authLoading) return <div className="mx-auto max-w-6xl px-4 py-16 text-muted"><Spinner /> Checking sign-in…</div>;
  if (!authenticated) return (
    <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
      <section className="rounded-2xl border border-line bg-surface p-7">
        <h1 className="text-3xl font-semibold">MCP Console</h1>
        <p className="mt-2 text-muted">Sign in with your FastAPI account to initialize an authenticated MCP session.</p>
        <Link href="/login?next=%2Fmcp" className="mt-5 inline-flex rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-ink">Sign in</Link>
      </section>
    </div>
  );

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">Authenticated workspace</p>
          <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">MCP Console</h1>
          <p className="mt-3 text-sm text-muted">Signed in as {user?.email || user?.id || "authenticated user"}. JWT stays in an HTTP-only cookie.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button onClick={initialize} loading={busy}>Initialize MCP session</Button>
          <Button variant="secondary" onClick={endSession} disabled={!initialized || busy}>Clear session</Button>
        </div>
      </header>

      <section className="mt-7 grid gap-4 rounded-2xl border border-line bg-surface p-5 sm:grid-cols-3">
        <div><p className="text-xs uppercase tracking-wide text-muted">Authentication</p><p className="mt-1 font-semibold text-success">JWT authenticated</p></div>
        <div><p className="text-xs uppercase tracking-wide text-muted">MCP connection</p><p className="mt-1 font-semibold">{initialized ? "Initialized" : "Not initialized"}</p></div>
        <div><p className="text-xs uppercase tracking-wide text-muted">Session ID</p><p className="mt-1 break-all font-mono text-xs">{sessionId || "Not assigned yet"}</p></div>
      </section>

      {initialized ? (
        <section className="mt-6 rounded-2xl border border-line bg-surface p-5 sm:p-7">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div><h2 className="text-xl font-semibold">Available tools</h2><p className="mt-1 text-sm text-muted">Discover tools, inspect their schemas, and execute a selected tool.</p></div>
            <Button variant="secondary" onClick={discoverTools} loading={busy}>Discover tools</Button>
          </div>
          {tools.length ? (
            <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
              <div className="max-h-[28rem] space-y-2 overflow-auto">
                {tools.map((tool) => <button key={tool.name} type="button" onClick={() => { setSelectedTool(tool.name); setArgumentsText("{}"); setResult(null); }}
                  className={`w-full rounded-xl border p-3 text-left transition ${selectedTool === tool.name ? "border-brand bg-brand-soft" : "border-line hover:bg-sunken"}`}>
                  <span className="block font-semibold">{tool.name}</span><span className="mt-1 block text-xs text-muted">{tool.description || "No description provided."}</span>
                </button>)}
              </div>
              <div>
                {selected ? <>
                  <h3 className="text-lg font-semibold">{selected.name}</h3>
                  <p className="mt-1 text-sm text-muted">{selected.description}</p>
                  <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-muted">Input schema</p>
                  <pre className="mt-2 max-h-48 overflow-auto rounded-xl bg-sunken p-3 text-xs">{JSON.stringify(selected.inputSchema || {}, null, 2)}</pre>
                  <form onSubmit={callTool} className="mt-4 grid gap-3">
                    <label htmlFor="tool-arguments" className="text-sm font-medium">Tool arguments (JSON)</label>
                    <textarea id="tool-arguments" rows={7} value={argumentsText} onChange={(event) => setArgumentsText(event.target.value)}
                      className="w-full rounded-xl border border-line bg-paper p-3 font-mono text-sm outline-none focus:border-brand" spellCheck={false} />
                    <Button type="submit" disabled={busy || !selectedTool} loading={busy}>Execute tool</Button>
                  </form>
                </> : <p className="text-sm text-muted">Choose a tool after discovering the available tools.</p>}
              </div>
            </div>
          ) : <p className="mt-5 rounded-xl bg-sunken p-4 text-sm text-muted">No tools loaded yet. Select Discover tools.</p>}
        </section>
      ) : null}

      {error ? <p role="alert" className="mt-5 rounded-xl border border-danger/30 bg-danger-soft p-4 text-sm text-danger">{error}</p> : null}
      {result != null ? <section className="mt-5 rounded-2xl border border-line bg-surface p-5 sm:p-7"><h2 className="font-semibold">Response</h2><pre className="mt-3 max-h-[32rem] overflow-auto whitespace-pre-wrap break-words rounded-xl bg-sunken p-4 text-xs leading-relaxed">{JSON.stringify(result, null, 2)}</pre></section> : null}
      <p className="mt-5 text-xs leading-relaxed text-muted">The frontend sends MCP JSON-RPC requests through a same-origin Next.js route. The server validates the JWT on every request. Tool-level permissions must still be enforced by the FastAPI/MCP backend.</p>
    </div>
  );
}
