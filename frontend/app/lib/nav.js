/**
 * Navigation links shown in the header. Add a page to the menu by adding an entry here.
 */
export const AI_TOOL_LINKS = [
  { href: "/ai-tools/chat", label: "GenAI Chat" },
  { href: "/ai-tools/summarize", label: "Text Summarizer" },
  { href: "/ai-tools/rag", label: "Ask Your Library (RAG)" },
  { href: "/ai-tools/semantic-search", label: "Semantic Search" },
  { href: "/ai-tools/embeddings", label: "Index Embeddings" },
  { href: "/ai-tools/book-summary", label: "Book Summary" },
  { href: "/ai-tools/book-analysis", label: "Structured Analysis" },
];

export const NAV_LINKS = [
  { href: "/", label: "Assistant" },
  { href: "/books", label: "Books" },
  { href: "/authors", label: "Authors" },
  { href: "/search", label: "Search" },
  { href: "/ai-tools", label: "AI Tools", children: AI_TOOL_LINKS },
  { href: "/operations", label: "Operations" },
  { href: "/mcp", label: "MCP Console" },
];
