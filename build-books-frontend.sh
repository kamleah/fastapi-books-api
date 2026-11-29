#!/bin/bash
set -euo pipefail

mkdir -p frontend/app/books frontend/app/authors \
  frontend/app/components \
  'frontend/app/api/backend/[...path]'

cat > 'frontend/app/api/backend/[...path]/route.js' <<'EOF'
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

async function proxy(request, context) {
  const { path = [] } = await context.params;
  const base = process.env.FASTAPI_BASE_URL || "http://api:8000";
  const incoming = new URL(request.url);
  const target =
    `${base}/${path.map(encodeURIComponent).join("/")}${incoming.search}`;

  const headers = new Headers();
  for (const key of ["content-type", "accept", "authorization"]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }

  try {
    const response = await fetch(target, {
      method: request.method,
      headers,
      body: ["GET", "HEAD"].includes(request.method)
        ? undefined
        : await request.arrayBuffer(),
      cache: "no-store",
    });

    return new Response(response.body, {
      status: response.status,
      headers: {
        "content-type":
          response.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
      },
    });
  } catch {
    return NextResponse.json(
      { detail: "Could not connect to the FastAPI backend." },
      { status: 502 },
    );
  }
}

export {
  proxy as GET,
  proxy as POST,
  proxy as PATCH,
  proxy as PUT,
  proxy as DELETE,
};
EOF

cat > frontend/app/components/ResourceManager.jsx <<'EOF'
"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

const config = {
  books: {
    title: "Books",
    endpoint: "/api/backend/api/v1/books",
    fields: [
      { key: "title", label: "Title", required: true },
      { key: "isbn", label: "ISBN", required: true },
      { key: "price", label: "Price", type: "number", required: true },
      { key: "author_id", label: "Author ID", type: "number", required: true },
    ],
    searchable: ["title", "isbn", "author_id"],
  },
  authors: {
    title: "Authors",
    endpoint: "/api/backend/api/v1/authors",
    fields: [
      { key: "name", label: "Full name", required: true },
      { key: "email", label: "Email", type: "email", required: true },
    ],
    searchable: ["name", "email"],
  },
};

export default function ResourceManager({ type }) {
  const cfg = config[type];
  const [records, setRecords] = useState([]);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [form, setForm] = useState({});
  const [editing, setEditing] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(cfg.endpoint, { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Failed to load records.");
      }
      if (!Array.isArray(data)) {
        throw new Error("Expected a list response from FastAPI.");
      }
      setRecords(data);
    } catch (err) {
      setError(err.message || "Could not load records.");
    } finally {
      setLoading(false);
    }
  }, [cfg.endpoint]);

  useEffect(() => {
    load();
  }, [load]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return records;
    return records.filter((record) =>
      cfg.searchable.some((key) =>
        String(record[key] ?? "").toLowerCase().includes(term)
      )
    );
  }, [records, search, cfg.searchable]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const visible = filtered.slice(
    (safePage - 1) * pageSize,
    safePage * pageSize
  );

  function startCreate() {
    setEditing(null);
    setForm({});
    setNotice("");
    setError("");
  }

  function startEdit(record) {
    setEditing(record.id);
    setForm(Object.fromEntries(
      cfg.fields.map(({ key }) => [key, String(record[key] ?? "")])
    ));
    setNotice("");
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");

    const payload = {};
    for (const field of cfg.fields) {
      const value = form[field.key];
      if (value === undefined || value === "") continue;
      payload[field.key] = field.type === "number"
        ? Number(value)
        : value;
    }

    try {
      const isEdit = editing !== null;
      const response = await fetch(
        isEdit ? `${cfg.endpoint}/${editing}` : cfg.endpoint,
        {
          method: isEdit ? "PATCH" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      );

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        const detail = Array.isArray(data.detail)
          ? data.detail.map((item) => item.msg).join(", ")
          : data.detail;
        throw new Error(detail || `Request failed (${response.status}).`);
      }

      setNotice(isEdit ? "Record updated." : "Record created.");
      setForm({});
      setEditing(null);
      await load();
    } catch (err) {
      setError(err.message || "Could not save the record.");
    } finally {
      setSaving(false);
    }
  }

  async function remove(record) {
    if (!window.confirm(`Delete "${record.title || record.name}"?`)) return;
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${cfg.endpoint}/${record.id}`, {
        method: "DELETE",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || `Delete failed (${response.status}).`);
      }
      setNotice("Record deleted.");
      await load();
    } catch (err) {
      setError(err.message || "Could not delete the record.");
    }
  }

  return (
    <main className="manager">
      <header className="manager-heading">
        <div>
          <p className="eyebrow">FASTAPI DATABASE</p>
          <h1>{cfg.title}</h1>
          <p>Manage, search, and browse your {cfg.title.toLowerCase()}.</p>
        </div>
        <button type="button" className="secondary" onClick={load}>
          Refresh
        </button>
      </header>

      <section className="manager-card">
        <h2>{editing !== null ? "Edit book" : `Create ${type === "books" ? "book" : "author"}`}</h2>
        <form className="record-form" onSubmit={save}>
          {cfg.fields.map((field) => (
            <label key={field.key}>
              {field.label}
              <input
                type={field.type || "text"}
                required={field.required}
                min={field.type === "number" ? "0.01" : undefined}
                step={field.key === "price" ? "0.01" : field.type === "number" ? "1" : undefined}
                minLength={field.key === "name" ? 5 : undefined}
                maxLength={field.key === "title" ? 200 : field.key === "name" ? 100 : field.key === "isbn" ? 20 : undefined}
                value={form[field.key] ?? ""}
                onChange={(event) =>
                  setForm((old) => ({ ...old, [field.key]: event.target.value }))
                }
              />
            </label>
          ))}
          <div className="form-actions">
            <button disabled={saving} type="submit">
              {saving ? "Saving…" : editing !== null ? "Save changes" : "Create"}
            </button>
            {editing !== null && (
              <button type="button" className="secondary" onClick={startCreate}>
                Cancel
              </button>
            )}
          </div>
        </form>
        {notice && <p className="success" role="status">{notice}</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </section>

      <section className="manager-card">
        <div className="list-heading">
          <h2>All {cfg.title}</h2>
          <span>{filtered.length} records</span>
        </div>

        <input
          className="search-input"
          type="search"
          placeholder={`Search ${cfg.title.toLowerCase()}…`}
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(1);
          }}
        />

        {loading ? (
          <p>Loading…</p>
        ) : visible.length === 0 ? (
          <p className="muted">No matching records found.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  {cfg.fields.map((field) => <th key={field.key}>{field.label}</th>)}
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((record) => (
                  <tr key={record.id}>
                    <td>{record.id}</td>
                    {cfg.fields.map((field) => (
                      <td key={field.key}>{record[field.key] ?? "—"}</td>
                    ))}
                    <td className="actions">
                      {type === "books" && (
                        <button type="button" className="secondary small" onClick={() => startEdit(record)}>
                          Edit
                        </button>
                      )}
                      <button type="button" className="danger small" onClick={() => remove(record)}>
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="pagination">
          <label>
            Per page
            <select
              value={pageSize}
              onChange={(event) => {
                setPageSize(Number(event.target.value));
                setPage(1);
              }}
            >
              {[5, 10, 20, 50].map((size) => (
                <option key={size} value={size}>{size}</option>
              ))}
            </select>
          </label>
          <span>Page {safePage} of {totalPages}</span>
          <div className="form-actions">
            <button
              className="secondary"
              disabled={safePage <= 1}
              onClick={() => setPage(safePage - 1)}
            >
              Previous
            </button>
            <button
              className="secondary"
              disabled={safePage >= totalPages}
              onClick={() => setPage(safePage + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </main>
  );
}
EOF

cat > frontend/app/books/page.jsx <<'EOF'
import ResourceManager from "../components/ResourceManager";

export default function BooksPage() {
  return <ResourceManager type="books" />;
}
EOF

cat > frontend/app/authors/page.jsx <<'EOF'
import ResourceManager from "../components/ResourceManager";

export default function AuthorsPage() {
  return <ResourceManager type="authors" />;
}
EOF

cat >> frontend/app/globals.css <<'EOF'

/* Books and Authors management */
.manager {
  width: min(1120px, calc(100% - 32px));
  margin: 36px auto 64px;
  color: var(--foreground, #172033);
}
.manager-heading, .list-heading, .pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.manager-heading h1 { margin: 4px 0 8px; font-size: clamp(2rem, 5vw, 3rem); }
.manager-heading p { opacity: .75; }
.manager-card {
  margin-top: 24px;
  padding: 24px;
  border: 1px solid #dfe4ec;
  border-radius: 16px;
  background: var(--panel, #fff);
  box-shadow: 0 8px 28px #18253a0a;
}
.manager-card h2 { margin: 0 0 18px; font-size: 1.2rem; }
.record-form {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}
.record-form label, .pagination label {
  display: grid;
  gap: 7px;
  font-size: .9rem;
  font-weight: 600;
}
.manager input, .manager select {
  width: 100%;
  min-width: 0;
  border: 1px solid #ccd3df;
  border-radius: 9px;
  padding: 11px 12px;
  background: white;
  color: #172033;
  font: inherit;
}
.form-actions, .actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.form-actions { align-self: end; }
.manager button {
  border: 0;
  border-radius: 9px;
  padding: 10px 15px;
  background: #2457d6;
  color: white;
  font-weight: 600;
  cursor: pointer;
}
.manager button:disabled { opacity: .45; cursor: not-allowed; }
.manager button.secondary { background: #edf1f7; color: #25334b; }
.manager button.danger { background: #b42318; }
.manager button.small { padding: 7px 10px; font-size: .82rem; }
.manager .search-input { margin: 14px 0 18px; }
.table-wrap { width: 100%; overflow-x: auto; }
.manager table { width: 100%; border-collapse: collapse; text-align: left; }
.manager th, .manager td {
  padding: 12px 14px;
  border-bottom: 1px solid #e6eaf0;
  white-space: nowrap;
}
.manager th { background: #f5f7fa; font-size: .83rem; }
.manager .pagination { margin-top: 18px; }
.manager .pagination label { display: flex; align-items: center; }
.manager .pagination select { width: auto; }
.manager .success { color: #137547; }
.manager .error { color: #b42318; overflow-wrap: anywhere; }
.manager .muted { opacity: .7; }
.manager .eyebrow { font-size: .78rem; letter-spacing: .12em; font-weight: 700; }
@media (max-width: 600px) {
  .manager-card { padding: 16px; }
  .manager th, .manager td { padding: 10px; }
}
EOF

# Keep the current chat page intact; add links to the new management pages.
python3 - <<'PY'
from pathlib import Path
p = Path("frontend/app/page.jsx")
s = p.read_text()
needle = '      <header className="header">'
replacement = '''      <nav className="app-nav" aria-label="Main navigation">
        <a href="/">AI Chat</a>
        <a href="/books">Books</a>
        <a href="/authors">Authors</a>
      </nav>
      <header className="header">'''
if 'aria-label="Main navigation"' not in s:
    if needle not in s:
        raise SystemExit("Could not find the chat page header; no change made to page.jsx.")
    p.write_text(s.replace(needle, replacement, 1))
PY

cat >> frontend/app/globals.css <<'EOF'

.app-nav {
  display: flex;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
  margin: 18px auto;
}
.app-nav a {
  display: inline-block;
  padding: 9px 14px;
  border-radius: 9px;
  background: #edf1f7;
  color: #25334b;
  text-decoration: none;
  font-weight: 600;
}
EOF

cat > frontend/README-MANAGEMENT.md <<'EOF'
# Books and Authors UI

Routes:
- `/` — existing streaming chat
- `/books` — books management
- `/authors` — authors management

The UI uses client-side search and pagination because the current FastAPI list
routes return arrays and do not accept pagination parameters.

Books endpoints:
- GET/POST `/api/v1/books`
- PATCH/DELETE `/api/v1/books/{id}`

Authors endpoints:
- GET/POST `/api/v1/authors`
- DELETE `/api/v1/authors/{id}`

Author editing is not exposed because the current router does not implement
an author PATCH route.

The Next.js proxy forwards requests to `FASTAPI_BASE_URL`, which should be
`http://api:8000` when both containers share the Compose network.
EOF

zip -qr fastapi-books-authors-frontend.zip frontend \
  -x 'frontend/node_modules/*' 'frontend/.next/*'

echo
echo "Created: fastapi-books-authors-frontend.zip"
echo "Existing chat page preserved; management pages added."
