"use client";

/**
 * ChatPanel: the chat UI on the home page (conversation sidebar, message list, input).
 * State comes from useChat().
 */

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { MAX_MESSAGE_LENGTH } from "@/lib/chat";
import { useChat } from "./ChatProvider";
import { useAuth } from "@/components/auth/AuthProvider";
import Message from "./Message";
import Button from "@/components/ui/Button";
import { AlertIcon, CloseIcon, SendIcon } from "@/components/ui/Icons";
import { cn } from "@/lib/cn";

const SUGGESTIONS = [
  "Show me the first five books in the catalogue.",
  "Find books about Python and software engineering.",
  "Which books are the most expensive in the catalogue?",
  "Find books by a particular author.",
];

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(date);
}

export default function ChatPanel() {
  const {
    conversations,
    conversationId,
    messages,
    loadingConversations,
    loadingHistory,
    sending,
    error,
    send,
    selectConversation,
    startNewConversation,
    renameConversation,
    archiveConversation,
    deleteConversation,
    dismissError,
  } = useChat();
  const { authenticated, loading: authLoading } = useAuth();
  const [input, setInput] = useState("");
  const [actionError, setActionError] = useState("");
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);
  const scrollRef = useRef(null);
  const textareaRef = useRef(null);
  const stickToBottom = useRef(true);

  useEffect(() => {
    const el = scrollRef.current;
    if (el && stickToBottom.current) {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    }
  }, [messages]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  function onScroll() {
    const el = scrollRef.current;
    if (el) stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  }

  function submit(text = input) {
    if (!text.trim() || sending || !authenticated) return;
    stickToBottom.current = true;
    setInput("");
    send(text);
  }

  function onKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  async function handleRename(conversation) {
    const nextTitle = window.prompt("Enter a new conversation title:", conversation.title);
    if (nextTitle === null || !nextTitle.trim() || nextTitle.trim() === conversation.title) return;
    setActionError("");
    try {
      await renameConversation(conversation.id, nextTitle);
    } catch (caught) {
      setActionError(caught.message || "Could not rename conversation.");
    }
  }

  async function handleArchive(conversation) {
    if (!window.confirm(`Archive "${conversation.title}"?`)) return;
    setActionError("");
    try {
      await archiveConversation(conversation.id);
    } catch (caught) {
      setActionError(caught.message || "Could not archive conversation.");
    }
  }

  async function handleDelete(conversation) {
    if (!window.confirm(`Permanently delete "${conversation.title}" and its chat history? This cannot be undone.`)) return;
    setActionError("");
    try {
      await deleteConversation(conversation.id);
    } catch (caught) {
      setActionError(caught.message || "Could not delete conversation.");
    }
  }

  const nearLimit = input.length > MAX_MESSAGE_LENGTH * 0.8;
  const activeTitle = conversations.find((item) => item.id === conversationId)?.title;

  return (
    <section
      aria-label="Book Agent chat"
      className="grid min-h-[620px] overflow-hidden rounded-2xl border border-line bg-surface shadow-sm lg:grid-cols-[260px_minmax(0,1fr)]"
    >
      <aside className="border-b border-line bg-paper/60 lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between gap-3 px-4 py-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">Library</p>
            <h2 className="mt-1 font-display text-lg font-semibold">Conversations</h2>
          </div>
          <Button size="sm" onClick={() => { startNewConversation(); setMobileHistoryOpen(false); }}>
            + New
          </Button>
        </div>

        <div className="px-3 pb-3 lg:hidden">
          <button
            type="button"
            onClick={() => setMobileHistoryOpen((open) => !open)}
            className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-left text-sm text-muted"
            aria-expanded={mobileHistoryOpen}
          >
            {mobileHistoryOpen ? "Hide conversation history" : "Show conversation history"}
          </button>
        </div>

        <div className={cn("max-h-56 space-y-1 overflow-y-auto px-2 pb-3 lg:block lg:max-h-[540px]", mobileHistoryOpen ? "block" : "hidden")}>
          {loadingConversations ? (
            <p className="px-3 py-4 text-sm text-muted">Loading conversations…</p>
          ) : conversations.length === 0 ? (
            <p className="px-3 py-4 text-sm leading-relaxed text-muted">
              Your conversations will appear here after your first message.
            </p>
          ) : conversations.map((conversation) => (
            <div
              key={conversation.id}
              className={cn(
                "group rounded-xl border px-3 py-2.5 transition-colors",
                conversation.id === conversationId
                  ? "border-brand/40 bg-brand-soft"
                  : "border-transparent hover:border-line hover:bg-surface",
              )}
            >
              <button
                type="button"
                onClick={() => {
                  selectConversation(conversation.id);
                  setMobileHistoryOpen(false);
                }}
                className="w-full min-w-0 text-left"
              >
                <span className="block truncate text-sm font-medium text-ink">
                  {conversation.title || "Untitled conversation"}
                </span>
                <span className="mt-1 block text-xs text-muted">
                  {formatDate(conversation.updated_at)}
                </span>
              </button>
              <div className="mt-2 flex flex-wrap gap-1 opacity-100 lg:opacity-0 lg:transition-opacity lg:group-hover:opacity-100 lg:group-focus-within:opacity-100">
                <button type="button" onClick={() => handleRename(conversation)} className="rounded-md px-2 py-1 text-xs text-muted hover:bg-sunken hover:text-ink" aria-label={`Rename ${conversation.title}`}>Rename</button>
                <button type="button" onClick={() => handleArchive(conversation)} className="rounded-md px-2 py-1 text-xs text-muted hover:bg-sunken hover:text-ink" aria-label={`Archive ${conversation.title}`}>Archive</button>
                <button type="button" onClick={() => handleDelete(conversation)} className="rounded-md px-2 py-1 text-xs text-danger hover:bg-danger-soft" aria-label={`Delete ${conversation.title}`}>Delete</button>
              </div>
            </div>
          ))}
        </div>
      </aside>

      <div className="flex min-h-[620px] min-w-0 flex-col">
        <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-6">
          <div className="min-w-0">
            <p className="text-sm font-semibold">Book Agent</p>
            <p className="truncate text-xs text-muted">{activeTitle || (conversationId ? "Conversation" : "New conversation")}</p>
          </div>
          <span className="shrink-0 rounded-full bg-brand-soft px-2.5 py-1 text-xs font-medium text-brand">
            Read-only catalogue
          </span>
        </div>

        {!authLoading && !authenticated ? (
          <div className="flex flex-1 flex-col items-center justify-center px-6 py-12 text-center">
            <h3 className="font-display text-xl font-semibold">Sign in to use your Book Agent</h3>
            <p className="mt-2 max-w-md text-sm leading-relaxed text-muted">
              Sign in to create conversations, search your catalogue, and access your saved chat history.
            </p>
            <Link href="/login?next=%2F" className="mt-5 inline-flex h-10 items-center rounded-lg bg-brand px-4 text-sm font-medium text-brand-ink hover:bg-brand-hover">
              Sign in
            </Link>
          </div>
        ) : (
          <>
            <div
              ref={scrollRef}
              onScroll={onScroll}
              className="flex-1 space-y-6 overflow-y-auto px-4 py-6 sm:px-6"
              aria-live="polite"
              aria-relevant="additions"
            >
              {loadingHistory ? (
                <p className="py-8 text-center text-sm text-muted">Loading conversation history…</p>
              ) : messages.length === 0 ? (
                <div className="mx-auto flex h-full max-w-xl flex-col items-center justify-center gap-5 text-center">
                  <div>
                    <p className="font-display text-xl font-semibold">What would you like to know about your books?</p>
                    <p className="mt-1 text-sm text-muted">Ask a question or choose a suggested prompt.</p>
                  </div>
                  <ul className="grid w-full gap-2 sm:grid-cols-2">
                    {SUGGESTIONS.map((suggestion) => (
                      <li key={suggestion}>
                        <button
                          type="button"
                          onClick={() => submit(suggestion)}
                          disabled={!authenticated || sending}
                          className="h-full w-full rounded-xl border border-line px-4 py-3 text-left text-sm text-ink transition-colors hover:border-brand hover:bg-brand-soft disabled:opacity-50"
                        >
                          {suggestion}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                messages.map((message) => <Message key={message.id} message={message} />)
              )}
              {sending ? (
                <p className="pl-11 text-xs text-muted" role="status">Book Agent is responding…</p>
              ) : null}
            </div>

            {(error || actionError) ? (
              <div role="alert" className="mx-4 mb-3 flex items-start gap-3 rounded-xl border border-danger/30 bg-danger-soft p-3 text-sm text-danger sm:mx-6">
                <AlertIcon className="mt-0.5 size-4 shrink-0" />
                <p className="flex-1 break-words">{error || actionError}</p>
                <button type="button" onClick={() => { dismissError(); setActionError(""); }} aria-label="Dismiss error" className="opacity-70 hover:opacity-100">
                  <CloseIcon className="size-4" />
                </button>
              </div>
            ) : null}

            <form
              onSubmit={(event) => {
                event.preventDefault();
                submit();
              }}
              className="border-t border-line p-3 sm:p-4"
            >
              <div className="flex items-end gap-2 rounded-xl border border-line bg-paper p-2 transition-colors focus-within:border-brand">
                <textarea
                  ref={textareaRef}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={onKeyDown}
                  rows={1}
                  maxLength={MAX_MESSAGE_LENGTH}
                  placeholder="Ask about a book, author, ISBN, or price…"
                  aria-label="Your message"
                  disabled={!authenticated || sending}
                  className="max-h-40 min-w-0 flex-1 resize-none bg-transparent px-2 py-1.5 text-[0.97rem] outline-none placeholder:text-muted focus-visible:outline-none disabled:opacity-60"
                />
                <Button type="submit" size="iconMd" disabled={!input.trim() || sending || !authenticated} aria-label="Send message">
                  <SendIcon className="size-4" />
                </Button>
              </div>
              <p className={cn("mt-2 px-1 text-xs text-muted", nearLimit && "text-ochre")}>
                {nearLimit
                  ? `${input.length.toLocaleString()} / ${MAX_MESSAGE_LENGTH.toLocaleString()} characters`
                  : "Enter to send · Shift+Enter for a new line"}
              </p>
            </form>
          </>
        )}
      </div>
    </section>
  );
}
