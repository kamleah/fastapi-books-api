/**
 * Footer shown on every page; it also hosts the ApiStatus indicator.
 */
import Link from "next/link";
import Logo from "./Logo";
import ApiStatus from "./ApiStatus";
import { NAV_LINKS } from "@/lib/nav";

export default function Footer() {
  const year = new Date().getFullYear();

  return (
    <footer className="mt-20 border-t border-line bg-surface/60">
      <div className="mx-auto grid w-full max-w-6xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-[1.4fr_1fr_1fr]">
        <div className="max-w-sm">
          <Logo />
          <p className="mt-4 text-sm leading-relaxed text-muted">
            Ask questions about books and authors, and keep your catalogue tidy in one place.
          </p>
        </div>

        <nav aria-label="Footer">
          <h2 className="font-sans text-sm font-semibold">Pages</h2>
          <ul className="mt-4 space-y-2.5 text-sm">
            {NAV_LINKS.map(({ href, label }) => (
              <li key={href}>
                <Link href={href} className="text-muted transition-colors hover:text-ink">
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div>
          <h2 className="font-sans text-sm font-semibold">System</h2>
          <div className="mt-4 space-y-2.5 text-sm text-muted">
            <ApiStatus />
            <p>Answers stream from Gemini through your FastAPI service.</p>
          </div>
        </div>
      </div>

      <div className="border-t border-line">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-2 px-4 py-5 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>© {year} Books AI Assistant</p>
          <p>Built with Next.js, Tailwind CSS and FastAPI</p>
        </div>
      </div>
    </footer>
  );
}
