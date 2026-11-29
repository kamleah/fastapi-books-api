"use client";

/**
 * Global error boundary: shown when a page crashes, with a 'try again' button.
 */

import Button from "@/components/ui/Button";

export default function GlobalError({ error, reset }) {
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col items-center px-4 py-28 text-center">
      <h1 className="text-3xl font-semibold">Something went wrong</h1>
      <p className="mt-3 break-words text-muted">{error?.message || "An unexpected error occurred."}</p>
      <Button className="mt-8" onClick={reset}>
        Try again
      </Button>
    </div>
  );
}
