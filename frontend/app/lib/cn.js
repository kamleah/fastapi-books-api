/** Join class names, skipping falsy values. */
// Tiny helper for conditional Tailwind classes: cn("p-2", isActive && "bg-brand") ->
// "p-2 bg-brand" or "p-2".
export function cn(...parts) {
  return parts.filter(Boolean).join(" ");
}
