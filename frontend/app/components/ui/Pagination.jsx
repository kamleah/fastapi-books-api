/**
 * Pagination: page buttons with ellipsis (1 ... 4 5 6 ... 12), previous/next and a
 * rows-per-page selector.
 */
import { cn } from "@/lib/cn";
import { ChevronLeftIcon, ChevronRightIcon } from "./Icons";

/** Build the visible page list, e.g. [1, "…", 4, 5, 6, "…", 12]. */
export function getPageItems(page, pageCount, siblings = 1) {
  const total = siblings * 2 + 5; // first, last, current, siblings, 2 ellipses
  if (pageCount <= total) return Array.from({ length: pageCount }, (_, i) => i + 1);

  const left = Math.max(page - siblings, 2);
  const right = Math.min(page + siblings, pageCount - 1);
  const items = [1];

  if (left > 2) items.push("start-ellipsis");
  else for (let i = 2; i < left; i++) items.push(i);

  for (let i = left; i <= right; i++) items.push(i);

  if (right < pageCount - 1) items.push("end-ellipsis");
  else for (let i = right + 1; i < pageCount; i++) items.push(i);

  items.push(pageCount);
  return items;
}

const pageButton =
  "grid h-9 min-w-9 place-items-center rounded-lg px-2 text-sm font-medium tabular-nums " +
  "transition-colors disabled:pointer-events-none disabled:opacity-40";

export default function Pagination({
  page,
  pageCount,
  total,
  pageSize,
  pageSizeOptions,
  onPageChange,
  onPageSizeChange,
}) {
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);

  return (
    <div className="flex flex-col gap-4 border-t border-line px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted">
        <p aria-live="polite">
          Showing <span className="font-medium text-ink tabular-nums">{from}–{to}</span> of{" "}
          <span className="font-medium text-ink tabular-nums">{total}</span>
        </p>
        <label className="flex items-center gap-2">
          Rows per page
          <select
            value={pageSize}
            onChange={(event) => onPageSizeChange(Number(event.target.value))}
            className="h-9 rounded-lg border border-line bg-surface px-2 text-sm text-ink"
          >
            {pageSizeOptions.map((size) => (
              <option key={size} value={size}>{size}</option>
            ))}
          </select>
        </label>
      </div>

      <nav aria-label="Pagination" className="flex items-center gap-1">
        <button
          type="button"
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          aria-label="Previous page"
          className={cn(pageButton, "text-muted hover:bg-sunken hover:text-ink")}
        >
          <ChevronLeftIcon className="size-4" />
        </button>

        {getPageItems(page, pageCount).map((item) =>
          typeof item === "string" ? (
            <span key={item} aria-hidden="true" className="grid h-9 min-w-6 place-items-center text-muted">
              …
            </span>
          ) : (
            <button
              key={item}
              type="button"
              onClick={() => onPageChange(item)}
              aria-label={`Page ${item}`}
              aria-current={item === page ? "page" : undefined}
              className={cn(
                pageButton,
                item === page
                  ? "bg-brand text-brand-ink"
                  : "text-muted hover:bg-sunken hover:text-ink",
              )}
            >
              {item}
            </button>
          ),
        )}

        <button
          type="button"
          onClick={() => onPageChange(page + 1)}
          disabled={page >= pageCount}
          aria-label="Next page"
          className={cn(pageButton, "text-muted hover:bg-sunken hover:text-ink")}
        >
          <ChevronRightIcon className="size-4" />
        </button>
      </nav>
    </div>
  );
}
