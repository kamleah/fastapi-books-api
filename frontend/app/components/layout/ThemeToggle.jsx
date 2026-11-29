"use client";

/**
 * ThemeToggle: switches light/dark by toggling the `dark` class on <html> and saving
 * the choice in localStorage.
 */

import { useSyncExternalStore } from "react";
import { MoonIcon, SunIcon } from "@/components/ui/Icons";

function subscribe(callback) {
  const observer = new MutationObserver(callback);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => observer.disconnect();
}

const getSnapshot = () => document.documentElement.classList.contains("dark");
const getServerSnapshot = () => false;

export default function ThemeToggle() {
  // The initial class is applied by an inline script in layout.jsx (no flash).
  const isDark = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);

  function toggle() {
    const next = !isDark;
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("theme", next ? "dark" : "light");
    } catch {
      /* Storage can be unavailable (private mode); the toggle still works. */
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
      className="grid size-10 place-items-center rounded-lg text-muted transition-colors hover:bg-sunken hover:text-ink active:scale-95"
    >
      {isDark ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}
