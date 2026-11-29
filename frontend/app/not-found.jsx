/**
 * 404 page.
 */
import Link from "next/link";
import { buttonClasses } from "@/components/ui/Button";

export const metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col items-center px-4 py-28 text-center">
      <p className="font-display text-7xl font-semibold text-brand">404</p>
      <h1 className="mt-4 text-3xl font-semibold">This page isn’t on the shelf</h1>
      <p className="mt-3 text-muted">The link may be broken, or the page may have moved.</p>
      <Link href="/" className={buttonClasses({ className: "mt-8" })}>
        Back to the assistant
      </Link>
    </div>
  );
}
