"use client";

/**
 * AiToolPage: one component that renders all the /ai-tools/* pages.
 *
 * `tool` picks an entry from TOOL_META (endpoint + description). Each tool simply calls a /genai/* endpoint
 * through the proxy and prints the result - a good place to see how every AI endpoint is called.
 */

import Link from "next/link";
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const API = "/api/backend";
const TOOL_META = {
  chat: { title: "GenAI Chat", description: "Send a prompt to the configured generative AI provider.", endpoint: "/genai/chat" },
  summarize: { title: "Text Summarizer", description: "Turn long text into a concise, readable summary.", endpoint: "/genai/summarize" },
  rag: { title: "Ask Your Library (RAG)", description: "Ask a question using the retrieval-augmented generation pipeline.", endpoint: "/genai/rag" },
  semantic: { title: "Semantic Search", description: "Find books by meaning instead of matching exact keywords.", endpoint: "/genai/semantic-search" },
  embeddings: { title: "Index Book Embeddings", description: "Create or refresh vector embeddings used by semantic search.", endpoint: "/genai/books/index-embeddings" },
  summary: { title: "Book Summary", description: "Generate an AI summary from a book's stored metadata.", endpoint: "/genai/books/{book_id}/summary" },
  analysis: { title: "Structured Book Analysis", description: "Generate structured metadata insights for a selected book.", endpoint: "/genai/books/{book_id}/structured-analysis" },
};

function Panel({ children }) {
  return <section className="rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-7">{children}</section>;
}

function Output({ value, busy }) {
  if (busy) return <p className="mt-4 rounded-xl bg-sunken p-4 text-sm text-muted" role="status">Working… the AI provider may take a few seconds.</p>;
  if (value == null) return null;
  const content = typeof value === "string" ? value : (value.summary ?? value.response ?? value.answer ?? value.message ?? value.result);
  return <div className="mt-5 max-h-[32rem] overflow-auto rounded-xl border border-line bg-sunken p-4">
    {content != null ? <div className="md break-words"><ReactMarkdown remarkPlugins={[remarkGfm]}>{String(content)}</ReactMarkdown></div> : null}
    {value && typeof value === "object" && value.model ? <p className="mt-3 border-t border-line pt-2 text-xs text-muted">Model: {value.model}</p> : null}
    {typeof value !== "string" && !content ? <pre className="whitespace-pre-wrap break-words text-sm leading-relaxed">{JSON.stringify(value, null, 2)}</pre> : null}
    {typeof value === "object" && content && Object.keys(value).some((key) => !["summary", "response", "answer", "message", "result", "model"].includes(key)) ? <details className="mt-3 border-t border-line pt-2"><summary className="cursor-pointer text-xs font-semibold text-muted">Technical response details</summary><pre className="mt-2 whitespace-pre-wrap break-words text-xs">{JSON.stringify(value, null, 2)}</pre></details> : null}
  </div>;
}

async function callApi(path, method = "GET", payload) {
  const response = await fetch(`${API}${path}`, {
    method,
    headers: payload !== undefined ? { "Content-Type": "application/json", Accept: "application/json" } : { Accept: "application/json" },
    body: payload !== undefined ? JSON.stringify(payload) : undefined,
    cache: "no-store",
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((item) => item.msg).filter(Boolean).join(", ") : data.detail;
    throw new Error(detail || data.error || `Request failed (${response.status})`);
  }
  return data;
}

const inputClass = "mt-2 w-full rounded-xl border border-line bg-paper px-3 py-2.5 text-sm outline-none focus:border-brand";
const buttonClass = "rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-brand-ink transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50";

export default function AiToolPage({ tool }) {
  const [message, setMessage] = useState("");
  const [text, setText] = useState("");
  const [bookId, setBookId] = useState("1");
  const [query, setQuery] = useState("");
  const [question, setQuestion] = useState("");
  const [output, setOutput] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const meta = TOOL_META[tool];

  async function run(path, method = "GET", payload) {
    setBusy(true); setError(""); setOutput(null);
    try { setOutput(await callApi(path, method, payload)); }
    catch (caught) { setError(caught.message || "The request failed. Check the backend logs and endpoint configuration."); }
    finally { setBusy(false); }
  }

  function submit() {
    if (tool === "chat") return run("/genai/chat", "POST", { message });
    if (tool === "summarize") return run("/genai/summarize", "POST", { text });
    if (tool === "rag") return run("/genai/rag", "POST", { question });
    if (tool === "semantic") return run(`/genai/semantic-search?q=${encodeURIComponent(query)}&size=10`);
    if (tool === "embeddings") return run("/genai/books/index-embeddings", "POST", {});
    if (tool === "summary") return run(`/genai/books/${encodeURIComponent(bookId)}/summary`);
    if (tool === "analysis") return run(`/genai/books/${encodeURIComponent(bookId)}/structured-analysis`);
  }

  const valid = tool === "chat" ? Boolean(message.trim())
    : tool === "summarize" ? Boolean(text.trim())
      : tool === "rag" ? Boolean(question.trim())
        : tool === "semantic" ? Boolean(query.trim())
          : tool === "summary" || tool === "analysis" ? Boolean(bookId) && Number(bookId) > 0
            : true;

  return <div className="mx-auto w-full max-w-4xl px-4 py-10 sm:px-6 sm:py-14">
    <Link href="/ai-tools" className="text-sm font-semibold text-brand hover:underline">← All AI tools</Link>
    <header className="mt-5 max-w-3xl">
      <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">Generative AI workspace</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">{meta.title}</h1>
      <p className="mt-4 text-lg leading-relaxed text-muted">{meta.description}</p>
      <p className="mt-3 break-all text-xs text-muted">Backend endpoint: <code>{meta.endpoint}</code></p>
    </header>

    <Panel>
      {tool === "chat" ? <><label htmlFor="message" className="text-sm font-medium">Message</label><textarea id="message" rows={5} maxLength={10000} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Ask a question…" className={inputClass}/></> : null}
      {tool === "summarize" ? <><label htmlFor="text" className="text-sm font-medium">Text to summarize</label><textarea id="text" rows={8} maxLength={20000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste an article, notes, or a passage…" className={inputClass}/><p className="mt-1 text-right text-xs text-muted">{text.length.toLocaleString()} / 20,000</p></> : null}
      {tool === "rag" ? <><label htmlFor="question" className="text-sm font-medium">Question for your library</label><textarea id="question" rows={5} maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Which books cover software architecture?" className={inputClass}/></> : null}
      {tool === "semantic" ? <><label htmlFor="query" className="text-sm font-medium">Describe what you want to find</label><input id="query" value={query} maxLength={500} onChange={(e) => setQuery(e.target.value)} placeholder="Practical books for becoming a better engineering manager" className={inputClass}/></> : null}
      {tool === "summary" || tool === "analysis" ? <><label htmlFor="book-id" className="text-sm font-medium">Book ID</label><input id="book-id" type="number" min="1" step="1" value={bookId} onChange={(e) => setBookId(e.target.value)} className={inputClass}/></> : null}
      {tool === "embeddings" ? <div className="rounded-xl bg-sunken p-4 text-sm leading-relaxed text-muted">This starts the backend embedding-indexing task. Ensure the vector/search service and the GenAI provider are configured on the server before running it.</div> : null}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs text-muted">API keys remain on the backend.</span>
        <button type="button" className={buttonClass} disabled={!valid || busy} onClick={submit}>{busy ? "Working…" : tool === "chat" ? "Send message" : tool === "summarize" ? "Summarize text" : tool === "rag" ? "Ask with RAG" : tool === "semantic" ? "Search by meaning" : tool === "embeddings" ? "Index embeddings" : tool === "summary" ? "Generate summary" : "Analyze book"}</button>
      </div>
      {error ? <p role="alert" className="mt-4 rounded-xl border border-danger/30 bg-danger-soft p-3 text-sm text-danger">{error}</p> : null}
      <Output value={output} busy={busy}/>
    </Panel>
    <p className="mt-5 text-xs leading-relaxed text-muted">If this request fails, confirm the FastAPI backend is running, the endpoint exists in its OpenAPI docs, and the relevant GenAI/Elasticsearch configuration is available to the backend process.</p>
  </div>;
}
