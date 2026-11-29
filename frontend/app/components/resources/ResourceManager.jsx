"use client";

/**
 * ResourceManager: one generic CRUD page (search, sort, paginate, add, edit, delete).
 *
 * Used by app/books/page.jsx and app/authors/page.jsx:  <ResourceManager type="books" />
 * What it shows is described by lib/resources.js; data comes from hooks/useResource.js.
 */

import { useCallback, useMemo, useRef, useState } from "react";
import { PAGE_SIZES, RESOURCES } from "@/lib/resources";
import { useResource } from "@/hooks/useResource";
import { useToast } from "@/components/ui/Toast";
import Button, { Spinner } from "@/components/ui/Button";
import Pagination from "@/components/ui/Pagination";
import { inputClasses } from "@/components/ui/Field";
import { AlertIcon, CloseIcon, InboxIcon, PlusIcon, RefreshIcon, SearchIcon } from "@/components/ui/Icons";
import ResourceTable, { TableSkeleton } from "./ResourceTable";
import RecordFormDialog from "./RecordFormDialog";
import ConfirmDialog from "./ConfirmDialog";

function compare(a, b) {
  if (typeof a === "number" && typeof b === "number") return a - b;
  return String(a ?? "").localeCompare(String(b ?? ""), undefined, { numeric: true, sensitivity: "base" });
}

const capitalise = (text) => text.charAt(0).toUpperCase() + text.slice(1);

// `type` selects the config ("books" or "authors").
export default function ResourceManager({ type }) {
  const cfg = RESOURCES[type];
  const toast = useToast();
  const cardRef = useRef(null);

  // UI state: search text, current page, rows per page.
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  // The backend receives page/page_size. Older API versions that return a plain
  // array are still supported through the hook's client-side pagination fallback.
  const { records, total: apiTotal, serverPaginated, loading, refreshing, error, reload, create, update, remove } = useResource(cfg.endpoint, page, pageSize);
  // Fetch a larger author page for the book-author labels and form selector.
  const { records: authors } = useResource(type === "books" ? `${RESOURCES.authors.endpoint}?page=1&page_size=100` : null, 1, 100);
  const [sort, setSort] = useState({ key: null, dir: "asc" });
  const [form, setForm] = useState(null); // { record: object | null } while the dialog is open
  const [deleting, setDeleting] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const authorsById = useMemo(() => new Map(authors.map((author) => [author.id, author.name])), [authors]);
  const authorName = useCallback((id) => authorsById.get(id), [authorsById]);

  const sortValue = useCallback(
    (record, column) => {
      const value = record[column.key];
      if (column.kind === "author") return authorName(value) ?? value;
      if (column.kind === "price") return Number(value);
      return value;
    },
    [authorName],
  );

  // `useMemo` recomputes only when its inputs change. Step 1: filter rows by the search text.
  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return records;
    return records.filter((record) => {
      const haystack = cfg.searchKeys.map((key) => String(record[key] ?? ""));
      if (type === "books") haystack.push(authorName(record.author_id) ?? "");
      return haystack.some((value) => value.toLowerCase().includes(term));
    });
  }, [records, search, cfg.searchKeys, type, authorName]);

  // Step 2: sort the filtered rows.
  const sorted = useMemo(() => {
    const column = cfg.columns.find((c) => c.key === sort.key);
    if (!column) return filtered;
    const direction = sort.dir === "asc" ? 1 : -1;
    return [...filtered].sort((a, b) => direction * compare(sortValue(a, column), sortValue(b, column)));
  }, [filtered, sort, cfg.columns, sortValue]);

  // Step 3: pagination. If the API paginates, trust its total; otherwise slice the array here.
  const totalForPagination = serverPaginated ? apiTotal : sorted.length;
  const pageCount = Math.max(1, Math.ceil(totalForPagination / pageSize));
  const safePage = Math.min(page, pageCount);
  const visible = serverPaginated ? sorted : sorted.slice((safePage - 1) * pageSize, safePage * pageSize);

  function goToPage(next) {
    setPage(next);
    const top = cardRef.current?.getBoundingClientRect().top ?? 0;
    if (top < 0) cardRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // Cycle: ascending → descending → original order.
  function toggleSort(key) {
    setSort((current) => {
      if (current.key !== key) return { key, dir: "asc" };
      if (current.dir === "asc") return { key, dir: "desc" };
      return { key: null, dir: "asc" };
    });
    setPage(1);
  }

  // Called by the form dialog: PATCH when editing an existing record, POST when adding a new one.
  async function handleSubmit(payload) {
    if (form.record) {
      await update(form.record.id, payload);
      toast.success(`${capitalise(cfg.singular)} updated.`);
    } else {
      await create(payload);
      toast.success(`${capitalise(cfg.singular)} added.`);
    }
    setForm(null);
  }

  // Delete after the user confirms in the dialog; show a success or error toast.
  async function confirmDelete() {
    setDeleteBusy(true);
    try {
      await remove(deleting.id);
      toast.success(`${capitalise(cfg.singular)} deleted.`);
    } catch (caught) {
      toast.error(caught.message || `Could not delete the ${cfg.singular}.`);
    } finally {
      setDeleteBusy(false);
      setDeleting(null);
    }
  }

  const hasRecords = records.length > 0;
  const showInitialError = Boolean(error) && !hasRecords && !loading;
  const deletingName = deleting?.title || deleting?.name || `#${deleting?.id}`;

  return (
    <div className="mx-auto w-full max-w-6xl px-4 pt-10 sm:px-6 sm:pt-14">
      <header className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-xl">
          <h1 className="text-4xl font-semibold sm:text-5xl">{cfg.title}</h1>
          <p className="mt-3 text-muted">{cfg.description}</p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="icon"
            onClick={reload}
            disabled={refreshing}
            aria-label={`Refresh ${cfg.title.toLowerCase()}`}
            title="Refresh"
          >
            {refreshing ? <Spinner className="size-4" /> : <RefreshIcon className="size-4" />}
          </Button>
          <Button onClick={() => setForm({ record: null })}>
            <PlusIcon className="size-4" />
            Add {cfg.singular}
          </Button>
        </div>
      </header>

      <section ref={cardRef} className="mt-8 scroll-mt-24 overflow-hidden rounded-2xl border border-line bg-surface shadow-sm">
        <div className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="relative w-full sm:max-w-xs">
            <SearchIcon className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
            <input
              type="search"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
              placeholder={`Search ${cfg.title.toLowerCase()}…`}
              aria-label={`Search ${cfg.title.toLowerCase()}`}
              className={`${inputClasses} pl-9 [&::-webkit-search-cancel-button]:appearance-none`}
            />
            {search ? (
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setPage(1);
                }}
                aria-label="Clear search"
                className="absolute right-2 top-1/2 grid size-6 -translate-y-1/2 place-items-center rounded-md text-muted hover:bg-sunken hover:text-ink"
              >
                <CloseIcon className="size-3.5" />
              </button>
            ) : null}
          </div>
          <p className="text-sm text-muted" aria-live="polite">
            <span className="font-medium text-ink tabular-nums">{serverPaginated ? apiTotal : sorted.length}</span>{" "}
            {(serverPaginated ? apiTotal : sorted.length) === 1 ? cfg.singular : cfg.title.toLowerCase()}
            {search.trim() ? " found" : ""}
          </p>
        </div>

        {error && hasRecords ? (
          <p role="alert" className="flex items-start gap-2 border-b border-line bg-danger-soft px-4 py-3 text-sm text-danger sm:px-6">
            <AlertIcon className="mt-0.5 size-4 shrink-0" />
            <span className="break-words">{error}</span>
          </p>
        ) : null}

        {loading ? (
          <TableSkeleton columns={cfg.columns.length} />
        ) : showInitialError ? (
          <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
            <span className="grid size-12 place-items-center rounded-full bg-danger-soft text-danger">
              <AlertIcon className="size-6" />
            </span>
            <div>
              <p className="font-display text-lg font-semibold">Couldn’t load {cfg.title.toLowerCase()}</p>
              <p className="mx-auto mt-1 max-w-md break-words text-sm text-muted">{error}</p>
            </div>
            <Button variant="secondary" onClick={reload} loading={refreshing}>
              Try again
            </Button>
          </div>
        ) : visible.length === 0 ? (
          <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
            <span className="grid size-12 place-items-center rounded-full bg-sunken text-muted">
              <InboxIcon className="size-6" />
            </span>
            {search.trim() ? (
              <>
                <p className="font-display text-lg font-semibold">No {cfg.title.toLowerCase()} match “{search.trim()}”</p>
                <Button variant="secondary" onClick={() => setSearch("")}>
                  Clear search
                </Button>
              </>
            ) : (
              <>
                <p className="font-display text-lg font-semibold">No {cfg.title.toLowerCase()} yet</p>
                <Button onClick={() => setForm({ record: null })}>
                  <PlusIcon className="size-4" />
                  Add {cfg.singular}
                </Button>
              </>
            )}
          </div>
        ) : (
          <ResourceTable
            cfg={cfg}
            rows={visible}
            pageKey={`${safePage}-${pageSize}-${sort.key}-${sort.dir}-${search}`}
            sort={sort}
            onSort={toggleSort}
            onEdit={(record) => setForm({ record })}
            onDelete={setDeleting}
            authorName={authorName}
          />
        )}

        {!loading && totalForPagination > 0 ? (
          <Pagination
            page={safePage}
            pageCount={pageCount}
            total={totalForPagination}
            pageSize={pageSize}
            pageSizeOptions={PAGE_SIZES}
            onPageChange={goToPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setPage(1);
            }}
          />
        ) : null}
      </section>

      <RecordFormDialog
        open={form !== null}
        cfg={cfg}
        record={form?.record ?? null}
        authors={authors}
        onSubmit={handleSubmit}
        onClose={() => setForm(null)}
      />

      <ConfirmDialog
        open={deleting !== null}
        title={`Delete ${cfg.singular}?`}
        description={`“${deletingName}” will be permanently removed. This can’t be undone.`}
        confirmLabel={`Delete ${cfg.singular}`}
        busy={deleteBusy}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </div>
  );
}
