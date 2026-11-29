"use client";

/**
 * ApiStatus: polls GET /health every 30 s (through the proxy) and shows a green/red
 * 'API online' indicator.
 */

import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";

const POLL_MS = 30_000;

const STATES = {
  checking: { label: "Checking API…", dot: "bg-muted" },
  online: { label: "API online", dot: "bg-success" },
  offline: { label: "API unreachable", dot: "bg-danger" },
};

/** Polls the FastAPI /health route through the Next.js proxy. */
export default function ApiStatus() {
  const [status, setStatus] = useState("checking");

  useEffect(() => {
    let cancelled = false;
    let controller;

    async function check() {
      controller?.abort();
      controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 5000);
      try {
        const response = await fetch("/api/backend/health", {
          cache: "no-store",
          signal: controller.signal,
        });
        if (!cancelled) setStatus(response.ok ? "online" : "offline");
      } catch {
        if (!cancelled) setStatus("offline");
      } finally {
        clearTimeout(timeout);
      }
    }

    check();
    const interval = setInterval(check, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(interval);
      controller?.abort();
    };
  }, []);

  const { label, dot } = STATES[status];

  return (
    <p role="status" className="inline-flex items-center gap-2 text-sm text-muted">
      <span className="relative flex size-2">
        {status === "online" ? (
          <span className={cn("absolute inline-flex size-full animate-ping rounded-full opacity-60", dot)} />
        ) : null}
        <span className={cn("relative inline-flex size-2 rounded-full", dot)} />
      </span>
      {label}
    </p>
  );
}
