 "use client";

/**
 * /search page: keyword search (GET /api/v1/search) over Elasticsearch.
 */

import { useState } from "react";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [size, setSize] = useState("10");
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function search(event) {
    event.preventDefault();
    if (!query.trim()) return;
    setLoading(true); setError(""); setResults(null);
    try {
      const response = await fetch(`/api/backend/api/v1/search?q=${encodeURIComponent(query)}&page=1&size=${size}`, { cache: "no-store" });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Search failed (${response.status}). Check Elasticsearch is running.`);
      setResults(data);
    } catch (caught) {
      setError(caught.message || "Could not complete search.");
    } finally { setLoading(false); }
  }

  return <div className="mx-auto w-full max-w-5xl px-4 py-10 sm:px-6 sm:py-14">
    <header className="max-w-2xl">
      <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">Catalogue discovery</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">Search books</h1>
      <p className="mt-4 text-lg leading-relaxed text-muted">Keyword search powered by the backend search service. For meaning-based discovery, use AI Tools → Semantic book search.</p>
    </header>
    <form onSubmit={search} className="mt-8 rounded-2xl border border-line bg-surface p-4 shadow-sm sm:p-6">
      <label htmlFor="search-query" className="text-sm font-medium">Search terms</label>
      <div className="mt-2 flex flex-col gap-3 sm:flex-row">
        <input id="search-query" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={200} placeholder="Title, author, ISBN, or keyword…" className="min-w-0 flex-1 rounded-xl border border-line bg-paper px-4 py-3 outline-none focus:border-brand"/>
        <select value={size} onChange={(e) => setSize(e.target.value)} aria-label="Results per page" className="rounded-xl border border-line bg-paper px-3 py-3">
          <option value="5">5 results</option><option value="10">10 results</option><option value="20">20 results</option><option value="50">50 results</option>
        </select>
        <button type="submit" disabled={loading || !query.trim()} className="rounded-xl bg-brand px-5 py-3 font-semibold text-brand-ink disabled:opacity-50">{loading ? "Searching…" : "Search"}</button>
      </div>
    </form>
    {error ? <div role="alert" className="mt-5 rounded-xl border border-danger/30 bg-danger-soft p-4 text-sm text-danger">{error}</div> : null}
    {results !== null ? <section className="mt-6 rounded-2xl border border-line bg-surface p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Search results</h2>
        <span className="rounded-full bg-brand-soft px-3 py-1 text-xs font-semibold text-brand">{Number(results.total ?? results.results?.length ?? 0).toLocaleString()} matches</span>
      </div>
      {Array.isArray(results.results) && results.results.length ? <ul className="mt-4 divide-y divide-line">
        {results.results.map((book, index) => <li key={book.book_id ?? book.id ?? `${book.isbn ?? "result"}-${index}`} className="py-4 first:pt-0 last:pb-0">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0">
              <h3 className="font-semibold">{book.title || "Untitled book"}</h3>
              <p className="mt-1 text-sm text-muted">{book.author_name || (book.author_id ? `Author #${book.author_id}` : "Author not provided")}</p>
              <p className="mt-1 text-xs text-muted">ISBN: {book.isbn || "—"}{book.score != null ? ` · Relevance ${Number(book.score).toFixed(2)}` : ""}</p>
            </div>
            {book.price != null ? <span className="shrink-0 rounded-lg bg-sunken px-3 py-1.5 text-sm font-semibold">{Number(book.price).toLocaleString(undefined, { maximumFractionDigits: 2 })}</span> : null}
          </div>
        </li>)}
      </ul> : <p className="mt-4 rounded-xl bg-sunken p-4 text-sm text-muted">No matching books found. Try a different title, author, or ISBN.</p>}
      <details className="mt-4 border-t border-line pt-3"><summary className="cursor-pointer text-xs font-semibold text-muted">Raw API response</summary><pre className="mt-3 max-h-[24rem] overflow-auto whitespace-pre-wrap break-words rounded-xl bg-sunken p-4 text-xs">{JSON.stringify(results, null, 2)}</pre></details>
    </section> : null}
  </div>;
}
