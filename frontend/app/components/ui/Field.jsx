/**
 * Field: label + hint + input wrapper and the shared input styling.
 */
import { cn } from "@/lib/cn";

export const inputClasses =
  "h-10 w-full min-w-0 rounded-lg border border-line bg-surface px-3 text-sm text-ink " +
  "placeholder:text-muted/70 transition-colors hover:border-muted/50 focus-visible:border-brand " +
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/25";

export function Field({ label, htmlFor, hint, className, children }) {
  return (
    <div className={cn("grid gap-1.5", className)}>
      <label htmlFor={htmlFor} className="text-sm font-medium">
        {label}
      </label>
      {children}
      {hint ? <p className="text-xs text-muted">{hint}</p> : null}
    </div>
  );
}
