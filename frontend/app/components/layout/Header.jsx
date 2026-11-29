"use client";

/**
 * Header: logo, main navigation (lib/nav.js), theme toggle and login/logout.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";
import { NAV_LINKS } from "@/lib/nav";
import { CloseIcon, MenuIcon } from "@/components/ui/Icons";
import Logo from "./Logo";
import ThemeToggle from "./ThemeToggle";
import { useAuth } from "@/components/auth/AuthProvider";

function isActive(pathname, href) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export default function Header() {
  const pathname = usePathname();
  const { authenticated, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const [aiExpanded, setAiExpanded] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 4);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (pathname.startsWith("/ai-tools")) setAiExpanded(true);
    setMenuOpen(false);
  }, [pathname]);

  return <header className={cn("sticky top-0 z-40 border-b bg-paper/90 backdrop-blur-lg transition-[border-color,box-shadow] duration-200", scrolled ? "border-line shadow-sm" : "border-transparent")}>
    <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-6 px-4 sm:px-6">
      <Link href="/" aria-label="Books AI home" onClick={() => setMenuOpen(false)} className="rounded-lg"><Logo /></Link>
      <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
        {NAV_LINKS.map(({ href, label, children }) => {
          const active = isActive(pathname, href);
          if (!children) return <Link key={href} href={href} aria-current={active ? "page" : undefined} className={cn("relative rounded-lg px-3 py-2 text-sm font-medium transition-colors", active ? "text-ink" : "text-muted hover:text-ink")}>
            {label}<span aria-hidden="true" className={cn("absolute inset-x-3 -bottom-[13px] h-0.5 origin-left rounded-full bg-brand transition-transform duration-300", active ? "scale-x-100" : "scale-x-0")} />
          </Link>;
          return <div key={href} className="group relative">
            <Link href={href} aria-current={active ? "page" : undefined} className={cn("relative inline-flex items-center gap-1 rounded-lg px-3 py-2 text-sm font-medium transition-colors", active ? "text-ink" : "text-muted hover:text-ink")}>
              {label}<span aria-hidden="true" className="text-xs">▾</span><span aria-hidden="true" className={cn("absolute inset-x-3 -bottom-[13px] h-0.5 origin-left rounded-full bg-brand transition-transform duration-300", active ? "scale-x-100" : "scale-x-0")} />
            </Link>
            <div className="invisible absolute left-0 top-full z-50 mt-3 w-64 translate-y-1 rounded-xl border border-line bg-surface p-2 opacity-0 shadow-xl transition-all group-hover:visible group-hover:translate-y-0 group-hover:opacity-100 group-focus-within:visible group-focus-within:translate-y-0 group-focus-within:opacity-100">
              <Link href={href} className="block rounded-lg px-3 py-2 text-sm font-semibold text-brand hover:bg-sunken">All AI tools overview</Link>
              <div className="my-1 border-t border-line" />
              {children.map((child) => <Link key={child.href} href={child.href} aria-current={pathname === child.href ? "page" : undefined} className={cn("block rounded-lg px-3 py-2 text-sm transition-colors", pathname === child.href ? "bg-brand-soft font-semibold text-brand" : "text-ink hover:bg-sunken")}>{child.label}</Link>)}
            </div>
          </div>;
        })}
      </nav>
      <div className="flex items-center gap-2">
        {authenticated ? (
          <button type="button" onClick={async () => { await logout(); window.location.assign("/login"); }}
            className="hidden rounded-lg px-3 py-2 text-sm font-medium text-muted transition-colors hover:bg-sunken hover:text-ink sm:inline-flex">
            Sign out
          </button>
        ) : (
          <Link href="/login" className="hidden rounded-lg px-3 py-2 text-sm font-medium text-muted transition-colors hover:bg-sunken hover:text-ink sm:inline-flex">Sign in</Link>
        )}
        <ThemeToggle /><button type="button" onClick={() => setMenuOpen((open) => !open)} aria-expanded={menuOpen} aria-controls="mobile-menu" aria-label={menuOpen ? "Close menu" : "Open menu"} className="grid size-10 place-items-center rounded-lg text-muted transition-colors hover:bg-sunken hover:text-ink md:hidden">{menuOpen ? <CloseIcon /> : <MenuIcon />}</button></div>
    </div>
    <div id="mobile-menu" className={cn("grid border-line transition-[grid-template-rows] duration-300 ease-out md:hidden", menuOpen ? "grid-rows-[1fr] border-t" : "grid-rows-[0fr]")} inert={!menuOpen}>
      <nav aria-label="Mobile" className="overflow-hidden"><ul className="flex flex-col gap-1 px-4 py-3 sm:px-6">
        {NAV_LINKS.map(({ href, label, children }) => <li key={href}>
          <div className="flex items-center gap-1"><Link href={href} onClick={() => setMenuOpen(false)} aria-current={isActive(pathname, href) ? "page" : undefined} className={cn("flex-1 rounded-lg px-3 py-2.5 text-base font-medium transition-colors", isActive(pathname, href) ? "bg-brand-soft text-brand" : "text-ink hover:bg-sunken")}>{label}</Link>
            {children ? <button type="button" aria-expanded={aiExpanded} aria-label="Toggle AI tools submenu" onClick={() => setAiExpanded((value) => !value)} className="grid size-10 place-items-center rounded-lg text-muted hover:bg-sunken">{aiExpanded ? "−" : "+"}</button> : null}</div>
          {children && aiExpanded ? <ul className="ml-4 mt-1 border-l border-line pl-3">{children.map((child) => <li key={child.href}><Link href={child.href} onClick={() => setMenuOpen(false)} aria-current={pathname === child.href ? "page" : undefined} className={cn("block rounded-lg px-3 py-2 text-sm", pathname === child.href ? "font-semibold text-brand" : "text-muted hover:bg-sunken hover:text-ink")}>{child.label}</Link></li>)}</ul> : null}
        </li>)}
        <li className="mt-2 border-t border-line pt-2">
          {authenticated ? <button type="button" onClick={async () => { await logout(); window.location.assign("/login"); }} className="w-full rounded-lg px-3 py-2.5 text-left text-base font-medium text-muted hover:bg-sunken">Sign out</button> : <Link href="/login" onClick={() => setMenuOpen(false)} className="block rounded-lg px-3 py-2.5 text-base font-medium text-muted hover:bg-sunken">Sign in</Link>}
        </li>
      </ul></nav>
    </div>
  </header>;
}
