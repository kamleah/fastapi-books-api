import { cn } from "@/lib/cn";

const SPINES = [
  { h: 62, color: "bg-brand" },
  { h: 88, color: "bg-azure" },
  { h: 70, color: "bg-ochre" },
  { h: 100, color: "bg-plum" },
  { h: 76, color: "bg-brand" },
  { h: 54, color: "bg-ochre" },
  { h: 92, color: "bg-azure" },
  { h: 68, color: "bg-plum" },
  { h: 82, color: "bg-brand" },
];

/**
 * Decorative shelf of book spines. This is the page's one entrance moment:
 * the spines rise once, left to right, when the page loads.
 */
export default function ShelfHero({ className }) {
  return (
    <div aria-hidden="true" className={cn("flex flex-col", className)}>
      <div className="flex h-28 items-end gap-1.5 px-2 sm:h-32">
        {SPINES.map((spine, index) => (
          <div
            key={index}
            className={cn("relative w-5 origin-bottom animate-spine rounded-t-[3px] sm:w-6", spine.color)}
            style={{ height: `${spine.h}%`, animationDelay: `${index * 70 + 150}ms` }}
          >
            <span className="absolute inset-x-0 top-2.5 h-px bg-white/45" />
            <span className="absolute inset-x-0 top-4 h-px bg-white/25" />
          </div>
        ))}
      </div>
      <div className="h-1.5 rounded-full bg-ink/80" />
    </div>
  );
}
