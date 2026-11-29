"use client";

/**
 * /login page: posts the form to /api/auth/login, then does a full page navigation so
 * the new cookie is picked up.
 */

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import Button, { Spinner } from "@/components/ui/Button";
import { Field, inputClasses } from "@/components/ui/Field";
import { useAuth } from "@/components/auth/AuthProvider";
import { login } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { refresh } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");

    try {
      // Login is sent to the same-origin Next.js route.
      // The route calls FastAPI and sets an HTTP-only JWT cookie.
      await login({ email, password });

      // Read the newly-created cookie through the session endpoint.
      const session = await refresh();
      if (!session?.authenticated) {
        throw new Error("Login succeeded, but the browser session cookie was not established. Check cookie settings.");
      }

      const next = searchParams.get("next");
      const destination = next?.startsWith("/") && !next.startsWith("//")
        ? next
        : "/mcp";

      // Full navigation ensures the destination sees the newly set cookie.
      window.location.assign(destination);
    } catch (caught) {
      setError(caught.message || "Unable to sign in. Check your credentials and try again.");
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto grid min-h-[70vh] w-full max-w-6xl place-items-center px-4 py-12 sm:px-6">
      <section className="w-full max-w-md rounded-2xl border border-line bg-surface p-6 shadow-sm sm:p-8">
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">
          Books AI · MCP access
        </p>
        <h1 className="mt-3 text-3xl font-semibold">Sign in</h1>
        <p className="mt-2 text-sm leading-relaxed text-muted">
          Use your FastAPI account to access the authenticated MCP console.
        </p>

        <form onSubmit={submit} className="mt-7 grid gap-4">
          <Field label="Email" htmlFor="email">
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className={inputClasses}
            />
          </Field>

          <Field label="Password" htmlFor="password">
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className={inputClasses}
            />
          </Field>

          {error ? (
            <p role="alert" className="rounded-lg bg-danger-soft p-3 text-sm text-danger">
              {error}
            </p>
          ) : null}

          <Button type="submit" loading={busy} className="mt-1 w-full" disabled={busy}>
            {busy ? "Signing in…" : "Sign in securely"}
          </Button>
        </form>

        <p className="mt-5 text-xs leading-relaxed text-muted">
          Your JWT is stored in an HTTP-only cookie and is not exposed to browser JavaScript.
        </p>
        <Link href="/" className="mt-5 inline-block text-sm font-semibold text-brand hover:underline">
          ← Back to Books AI
        </Link>
      </section>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-md px-4 py-16 text-sm text-muted"><Spinner /> Loading sign-in…</div>}>
      <LoginForm />
    </Suspense>
  );
}
