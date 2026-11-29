import { cn } from "@/lib/cn";

/** Three book spines. Used as the brand mark in the header and footer. */
export function LogoMark({ className }) {
  return (
    <svg viewBox="0 0 28 28" aria-hidden="true" className={cn("size-7", className)}>
      <rect x="3" y="7" width="6" height="18" rx="1.5" className="fill-brand" />
      <rect x="11" y="3" width="6" height="22" rx="1.5" className="fill-azure" />
      <rect x="19" y="9" width="6" height="16" rx="1.5" className="fill-ochre" />
      <rect x="2" y="25" width="24" height="1.5" rx="0.75" className="fill-ink" opacity="0.7" />
    </svg>
  );
}

export default function Logo({ className }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark />
      <span className="font-display text-lg font-semibold tracking-tight">Books AI</span>
    </span>
  );
}
