/**
 * ResourceTable: renders the rows (desktop table / mobile cards), sortable column
 * headers and edit/delete buttons.
 */
import { cn } from "@/lib/cn";
import { swatchFor } from "@/lib/resources";
import { EditIcon, SortIcon, TrashIcon } from "@/components/ui/Icons";

function CellValue({ column, record, authorName }) {
  const value = record[column.key];

  if (column.primary) {
    return (
      <span className="flex items-center gap-3">
        <span aria-hidden="true" className={cn("h-8 w-1 shrink-0 rounded-full", swatchFor(record.id))} />
        <span className="font-medium">{value ?? "—"}</span>
      </span>
    );
  }
  if (column.kind === "price") {
    return <span className="tabular-nums">{value == null ? "—" : Number(value).toFixed(2)}</span>;
  }
  if (column.kind === "mono") {
    return <span className="font-mono text-xs">{value ?? "—"}</span>;
  }
  if (column.kind === "author") {
    return <span>{authorName(value) ?? (value == null ? "—" : `Author #${value}`)}</span>;
  }
  return <span className="break-all sm:break-normal">{value ?? "—"}</span>;
}

function RowActions({ cfg, record, onEdit, onDelete }) {
  const name = record.title || record.name || `#${record.id}`;
  const btn =
    "grid size-8 place-items-center rounded-lg text-muted transition-colors active:scale-95";
  return (
    <div className="flex justify-end gap-1">
      {cfg.editable ? (
        <button
          type="button"
          onClick={() => onEdit(record)}
          aria-label={`Edit ${name}`}
          title="Edit"
          className={cn(btn, "hover:bg-sunken hover:text-ink")}
        >
          <EditIcon className="size-4" />
        </button>
      ) : null}
      <button
        type="button"
        onClick={() => onDelete(record)}
        aria-label={`Delete ${name}`}
        title="Delete"
        className={cn(btn, "hover:bg-danger-soft hover:text-danger")}
      >
        <TrashIcon className="size-4" />
      </button>
    </div>
  );
}

export function TableSkeleton({ columns = 4, rows = 6 }) {
  return (
    <div role="status" aria-label="Loading records" className="divide-y divide-line">
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} className="flex items-center gap-6 px-4 py-4 sm:px-6">
          {Array.from({ length: columns }, (_, col) => (
            <div
              key={col}
              className="h-4 animate-pulse rounded bg-sunken"
              style={{ flex: col === 0 ? 2 : 1, animationDelay: `${row * 80}ms` }}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

export default function ResourceTable({ cfg, rows, pageKey, sort, onSort, onEdit, onDelete, authorName }) {
  return (
    <>
      {/* Desktop table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-line bg-sunken/60 text-muted">
              <th scope="col" className="w-16 px-6 py-3 font-medium">ID</th>
              {cfg.columns.map((column) => {
                const active = sort.key === column.key;
                return (
                  <th
                    key={column.key}
                    scope="col"
                    aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}
                    className={cn("px-4 py-3 font-medium", column.align === "right" && "text-right")}
                  >
                    {column.sortable ? (
                      <button
                        type="button"
                        onClick={() => onSort(column.key)}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-md transition-colors hover:text-ink",
                          active && "text-ink",
                        )}
                      >
                        {column.label}
                        <SortIcon direction={active ? sort.dir : undefined} />
                      </button>
                    ) : (
                      column.label
                    )}
                  </th>
                );
              })}
              <th scope="col" className="w-28 px-6 py-3 text-right font-medium">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map((record, index) => (
              <tr
                key={`${pageKey}-${record.id}`}
                className="animate-row transition-colors hover:bg-sunken/50"
                style={{ animationDelay: `${Math.min(index, 12) * 22}ms` }}
              >
                <td className="px-6 py-3.5 tabular-nums text-muted">{record.id}</td>
                {cfg.columns.map((column) => (
                  <td key={column.key} className={cn("px-4 py-3.5", column.align === "right" && "text-right")}>
                    <CellValue column={column} record={record} authorName={authorName} />
                  </td>
                ))}
                <td className="px-6 py-2.5">
                  <RowActions cfg={cfg} record={record} onEdit={onEdit} onDelete={onDelete} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile cards */}
      <ul className="divide-y divide-line md:hidden">
        {rows.map((record, index) => {
          const [primary, ...rest] = cfg.columns;
          return (
            <li
              key={`${pageKey}-${record.id}`}
              className="animate-row px-4 py-4"
              style={{ animationDelay: `${Math.min(index, 8) * 30}ms` }}
            >
              <div className="flex items-start justify-between gap-3">
                <CellValue column={primary} record={record} authorName={authorName} />
                <RowActions cfg={cfg} record={record} onEdit={onEdit} onDelete={onDelete} />
              </div>
              <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 pl-4 text-sm">
                <dt className="text-muted">ID</dt>
                <dd className="tabular-nums">{record.id}</dd>
                {rest.map((column) => (
                  <div key={column.key} className="contents">
                    <dt className="text-muted">{column.label}</dt>
                    <dd className="min-w-0">
                      <CellValue column={column} record={record} authorName={authorName} />
                    </dd>
                  </div>
                ))}
              </dl>
            </li>
          );
        })}
      </ul>
    </>
  );
}
