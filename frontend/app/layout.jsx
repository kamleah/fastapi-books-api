/**
 * Root layout: wraps EVERY page (Next.js App Router).
 *
 *   <html>
 *     Providers: Toast (notifications) -> Auth (who is logged in) -> Chat (AI chat state)
 *       Header + <main>{page}</main> + Footer
 *
 * `children` is the page for the current URL (e.g. app/books/page.jsx). Because the
 * providers live here, their state survives navigation between pages.
 */
import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/instrument-sans";
import "./globals.css";

import Header from "@/components/layout/Header";
import Footer from "@/components/layout/Footer";
import { ToastProvider } from "@/components/ui/Toast";
import { ChatProvider } from "@/components/chat/ChatProvider";
import { AuthProvider } from "@/components/auth/AuthProvider";

// `metadata` sets the <title> and description for SEO. The `template` adds the site name after each page title.
export const metadata = {
  title: {
    default: "Books AI Assistant",
    template: "%s · Books AI Assistant",
  },
  description: "Chat with Gemini about books and authors, and manage your catalogue.",
};

export const viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f2f4f7" },
    { media: "(prefers-color-scheme: dark)", color: "#0d1423" },
  ],
};

// Runs before first paint so the saved (or system) theme never flashes.
// A tiny script that runs BEFORE the first paint to apply the saved light/dark theme,
// so the page never flashes the wrong colours.
const themeScript = `(function(){try{var t=localStorage.getItem("theme");var d=t?t==="dark":window.matchMedia("(prefers-color-scheme: dark)").matches;document.documentElement.classList.toggle("dark",d)}catch(e){}})();`;

// Server Component (no "use client"): rendered on the server, so it can export `metadata`.
export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="flex min-h-dvh flex-col">
        <a
          href="#main"
          className="sr-only z-50 rounded-lg bg-brand px-4 py-2 text-brand-ink focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
        >
          Skip to content
        </a>
        {/* Context providers: any component below can call useToast(), useAuth() or useChat(). */}
        <ToastProvider>
          <AuthProvider>
          <ChatProvider>
            <Header />
            <main id="main" className="flex-1">
              {children}
            </main>
            <Footer />
          </ChatProvider>
          </AuthProvider>
        </ToastProvider>
      </body>
    </html>
  );
}
