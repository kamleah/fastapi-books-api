"use client";

/**
 * Message: one chat bubble. AI answers are rendered as Markdown; includes a copy
 * button and a 'thinking' animation.
 */

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/cn";
import { CheckIcon, CopyIcon } from "@/components/ui/Icons";
import { LogoMark } from "@/components/layout/Logo";

function ThinkingDots() {
  return (
    <span className="inline-flex items-center gap-1 py-1.5" role="status" aria-label="AI assistant is thinking">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="size-1.5 animate-dot rounded-full bg-muted"
          style={{ animationDelay: `${i * 160}ms` }}
        />
      ))}
    </span>
  );
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      /* Clipboard access can be blocked on non-secure origins. */
    }
  }

  return (
    <button
      type="button"
      onClick={copy}
      className="mt-2 inline-flex items-center gap-1.5 rounded-md px-1.5 py-1 text-xs text-muted transition-colors hover:bg-sunken hover:text-ink"
    >
      {copied ? <CheckIcon className="size-3.5" /> : <CopyIcon className="size-3.5" />}
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

export default function Message({ message }) {
  if (message.role === "user") {
    return (
      <article className="flex animate-message justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-brand px-4 py-2.5 text-[0.97rem] leading-relaxed text-brand-ink">
          {message.content}
        </p>
      </article>
    );
  }

  const waiting = (message.streaming || message.pending) && !message.content;

  return (
    <article className="flex animate-message gap-3">
      <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full border border-line bg-surface">
        <LogoMark className="size-4" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="mb-1 text-xs font-medium text-muted">Book Agent</p>
        {waiting ? (
          <ThinkingDots />
        ) : (
          <div className={cn("md", (message.streaming || message.pending) && "after:ml-1 after:inline-block after:h-4 after:w-1.5 after:animate-caret after:rounded-[1px] after:bg-brand after:align-text-bottom after:content-['']")}>
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
          </div>
        )}
        {!message.streaming && message.content ? <CopyButton text={message.content} /> : null}
      </div>
    </article>
  );
}
