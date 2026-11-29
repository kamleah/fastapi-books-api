/**
 * /ai-tools: index of the AI tool pages.
 */
import Link from "next/link";

export const metadata = { title: "AI Tools" };

const tools = [
  { href: "/ai-tools/chat", title: "GenAI Chat", description: "Ask a prompt and inspect the model response.", tag: "LLM" },
  { href: "/ai-tools/summarize", title: "Text Summarizer", description: "Summarize long articles, notes, and pasted text.", tag: "GenAI" },
  { href: "/ai-tools/rag", title: "Ask Your Library (RAG)", description: "Ask questions grounded in your indexed library data.", tag: "RAG" },
  { href: "/ai-tools/semantic-search", title: "Semantic Search", description: "Find books by intent and meaning, not only keywords.", tag: "Search" },
  { href: "/ai-tools/embeddings", title: "Index Embeddings", description: "Build or refresh the vectors used for semantic search.", tag: "Indexing" },
  { href: "/ai-tools/book-summary", title: "Book Summary", description: "Generate a summary for a selected book record.", tag: "Books" },
  { href: "/ai-tools/book-analysis", title: "Structured Analysis", description: "Request structured insights for a book's metadata.", tag: "Analysis" },
];

export default function AiToolsIndexPage() {
  return <div className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
    <header className="max-w-3xl">
      <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">Generative AI workspace</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">AI tools</h1>
      <p className="mt-4 text-lg leading-relaxed text-muted">Each tool has its own page, input form, loading and error state, and readable output. Select a tool to get started.</p>
    </header>
    <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {tools.map((tool) => <Link key={tool.href} href={tool.href} className="group rounded-2xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-brand/50 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-brand">
        <div className="flex items-center justify-between gap-3"><span className="rounded-full bg-brand-soft px-2.5 py-1 text-xs font-semibold text-brand">{tool.tag}</span><span aria-hidden="true" className="text-xl text-muted transition group-hover:translate-x-1 group-hover:text-brand">→</span></div>
        <h2 className="mt-4 text-xl font-semibold">{tool.title}</h2>
        <p className="mt-2 text-sm leading-relaxed text-muted">{tool.description}</p>
        <p className="mt-5 text-sm font-semibold text-brand">Open tool →</p>
      </Link>)}
    </div>
    <p className="mt-6 text-xs leading-relaxed text-muted">Keep Gemini/GenAI provider keys in the FastAPI backend environment. The frontend calls the backend through the same-origin API proxy.</p>
  </div>;
}
