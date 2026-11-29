"use client";

/**
 * useBookAgentChat: all state and actions for the Book Agent chat (home page).
 *
 *   * conversations   - the sidebar list from GET /api/v1/conversations
 *   * messages        - the open conversation
 *   * send            - POSTs to /api/agents/book/chat/stream and appends the answer as it streams in (SSE)
 *
 * Needs a logged-in user (JWT cookie). The Next.js route adds the token server-side.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { request } from "@/lib/api";
import { MAX_MESSAGE_LENGTH } from "@/lib/chat";
import { useAuth } from "@/components/auth/AuthProvider";

const PAGE_SIZE = 50;

function normalizeConversationList(payload) {
  const items = Array.isArray(payload)
    ? payload
    : Array.isArray(payload?.items)
      ? payload.items
      : [];
  return [...items].sort(
    (a, b) => new Date(b.updated_at || b.created_at || 0) - new Date(a.updated_at || a.created_at || 0),
  );
}

export function useBookAgentChat() {
  const { authenticated, loading: authLoading } = useAuth();
  const [conversations, setConversations] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loadingConversations, setLoadingConversations] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  // A counter that lets us ignore responses from outdated requests (for example when
  // the user clicks another conversation quickly).
  const requestVersion = useRef(0);
  const activeStreamRef = useRef(null);

  // Open a conversation: abort any running stream, then load its saved messages.
  const selectConversation = useCallback(async (id) => {
    if (!id) return;
    activeStreamRef.current?.abort();
    activeStreamRef.current = null;
    setSending(false);
    const version = ++requestVersion.current;
    setConversationId(id);
    setMessages([]);
    setError("");
    setLoadingHistory(true);
    try {
      const payload = await request(`/api/v1/conversations/${id}/messages`);
      if (version !== requestVersion.current) return;
      setMessages(Array.isArray(payload?.messages) ? payload.messages : []);
    } catch (caught) {
      if (version === requestVersion.current) {
        setError(caught.message || "Could not load this conversation.");
      }
    } finally {
      if (version === requestVersion.current) setLoadingHistory(false);
    }
  }, []);

  // Load recent conversations after the authenticated session is known.
  useEffect(() => {
    if (authLoading) return;
    if (!authenticated) {
      requestVersion.current += 1;
      activeStreamRef.current?.abort();
      activeStreamRef.current = null;
      setSending(false);
      setConversations([]);
      setConversationId(null);
      setMessages([]);
      setError("");
      setLoadingConversations(false);
      setLoadingHistory(false);
      return;
    }

    let cancelled = false;
    const loadVersion = ++requestVersion.current;
    (async () => {
      setLoadingConversations(true);
      try {
        const payload = await request(
          `/api/v1/conversations?page=1&page_size=${PAGE_SIZE}`,
        );
        if (cancelled || loadVersion !== requestVersion.current) return;
        const items = normalizeConversationList(payload);
        setConversations(items);
        if (items.length > 0) {
          const latest = items[0];
          setConversationId(latest.id);
          setLoadingHistory(true);
          const history = await request(
            `/api/v1/conversations/${latest.id}/messages`,
          );
          if (!cancelled && loadVersion === requestVersion.current) {
            setMessages(Array.isArray(history?.messages) ? history.messages : []);
          }
        }
      } catch (caught) {
        if (!cancelled && loadVersion === requestVersion.current) {
          setError(caught.message || "Could not load conversations.");
        }
      } finally {
        if (!cancelled && loadVersion === requestVersion.current) {
          setLoadingConversations(false);
          setLoadingHistory(false);
        }
      }
    })();

    return () => {
      cancelled = true;
      requestVersion.current += 1;
      activeStreamRef.current?.abort();
      activeStreamRef.current = null;
    };
  }, [authenticated, authLoading]);

  const startNewConversation = useCallback(() => {
    activeStreamRef.current?.abort();
    activeStreamRef.current = null;
    setSending(false);
    requestVersion.current += 1;
    setConversationId(null);
    setMessages([]);
    setError("");
    setLoadingHistory(false);
    setLoadingConversations(false);
  }, []);

  const send = useCallback(async (rawText) => {
    const message = rawText.trim();
    if (!message || message.length > MAX_MESSAGE_LENGTH || sending || !authenticated) return;

    setError("");
    setSending(true);
    const sendVersion = requestVersion.current;
    const controller = new AbortController();
    activeStreamRef.current = controller;
    const localUserId = `local-user-${Date.now()}`;
    const localAssistantId = `local-assistant-${Date.now()}`;
    setMessages((current) => [
      ...current,
      { id: localUserId, role: "user", content: message },
      { id: localAssistantId, role: "assistant", content: "", streaming: true },
    ]);

    try {
      const payload = {
        message,
        ...(conversationId ? { conversation_id: conversationId } : {}),
      };
      const response = await fetch("/api/agents/book/chat/stream", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        credentials: "same-origin",
        cache: "no-store",
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      if (!response.ok) {
        const contentType = response.headers.get("content-type") || "";
        let details = {};
        if (contentType.includes("application/json")) {
          details = await response.json().catch(() => ({}));
        } else {
          details = { detail: await response.text().catch(() => "") };
        }
        throw new Error(
          details.detail || details.error || `Book Agent request failed (${response.status}).`,
        );
      }

      if (!response.headers.get("content-type")?.includes("text/event-stream")) {
        throw new Error("The server did not return an SSE stream. Please check the frontend API proxy.");
      }
      if (!response.body) throw new Error("The Book Agent returned an empty stream.");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let nextConversationId = conversationId;
      let completed = false;

      const handleEvent = (block) => {
        if (!block.trim()) return;
        let eventName = "message";
        const dataLines = [];
        for (const line of block.split(/\r\n|\n|\r/)) {
          if (!line || line.startsWith(":")) continue;
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          else if (line.startsWith("data:")) dataLines.push(line.slice(5).replace(/^ /, ""));
        }
        if (!dataLines.length) return;

        let data;
        try {
          data = JSON.parse(dataLines.join("\n"));
        } catch {
          throw new Error("The Book Agent sent an invalid streaming event.");
        }

        if (eventName === "conversation") {
          if (typeof data.conversation_id !== "string" || !data.conversation_id) {
            throw new Error("The Book Agent did not provide a conversation ID.");
          }
          nextConversationId = data.conversation_id;
          if (sendVersion === requestVersion.current) setConversationId(nextConversationId);
        } else if (eventName === "token") {
          if (typeof data.content === "string" && data.content) {
            if (sendVersion === requestVersion.current) {
              setMessages((current) => current.map((item) => (
                item.id === localAssistantId
                  ? { ...item, content: item.content + data.content, streaming: true }
                  : item
              )));
            }
          }
        } else if (eventName === "done") {
          if (data.success !== true) throw new Error("The Book Agent could not complete the request.");
          completed = true;
        } else if (eventName === "error") {
          throw new Error(data.message || "The Book Agent could not process your request.");
        }
      };

      let streamEnded = false;
      try {
        while (true) {
          const { value, done } = await reader.read();
          if (done) {
            streamEnded = true;
            break;
          }
          buffer += decoder.decode(value, { stream: true });
          let boundary;
          const separator = /\r\n\r\n|\n\n|\r\r/;
          while ((boundary = separator.exec(buffer)) !== null) {
            const block = buffer.slice(0, boundary.index);
            buffer = buffer.slice(boundary.index + boundary[0].length);
            handleEvent(block);
          }
        }
        buffer += decoder.decode();
        if (buffer.trim()) handleEvent(buffer);
      } finally {
        if (!streamEnded) await reader.cancel().catch(() => {});
        reader.releaseLock();
      }
      if (!completed) throw new Error("The Book Agent stream ended before completion. Please try again.");
      if (!nextConversationId) throw new Error("The Book Agent did not establish a conversation.");

      if (sendVersion === requestVersion.current) {
        setMessages((current) => current.map((item) => (
          item.id === localAssistantId
            ? { ...item, streaming: false, pending: false }
            : item
        )));
      }

      // Refresh the sidebar separately; a refresh failure must not discard a
      // successful streamed answer.
      try {
        const listPayload = await request(
          `/api/v1/conversations?page=1&page_size=${PAGE_SIZE}`,
        );
        if (sendVersion === requestVersion.current) {
          setConversations(normalizeConversationList(listPayload));
        }
      } catch {
        // The next navigation can reload the conversation list.
      }
    } catch (caught) {
      if (sendVersion === requestVersion.current && caught?.name !== "AbortError") {
        setMessages((current) => current
          .filter((item) => item.id !== localAssistantId || Boolean(item.content))
          .map((item) => item.id === localAssistantId
            ? { ...item, streaming: false, pending: false }
            : item));
        setError(caught.message || "The Book Agent could not answer your message.");
      }
    } finally {
      if (activeStreamRef.current === controller) {
        activeStreamRef.current = null;
        setSending(false);
      }
    }
  }, [authenticated, conversationId, sending]);

  const renameConversation = useCallback(async (id, title) => {
    const cleanTitle = title.trim();
    if (!cleanTitle) throw new Error("Conversation title cannot be empty.");
    const updated = await request(`/api/v1/conversations/${id}`, {
      method: "PATCH",
      body: { title: cleanTitle },
    });
    setConversations((current) => current.map((item) => item.id === id ? { ...item, ...updated } : item));
  }, []);

  const archiveConversation = useCallback(async (id) => {
    await request(`/api/v1/conversations/${id}`, {
      method: "PATCH",
      body: { is_archived: true },
    });
    setConversations((current) => current.filter((item) => item.id !== id));
    if (conversationId === id) startNewConversation();
  }, [conversationId, startNewConversation]);

  const deleteConversation = useCallback(async (id) => {
    await request(`/api/v1/conversations/${id}`, { method: "DELETE" });
    setConversations((current) => current.filter((item) => item.id !== id));
    if (conversationId === id) startNewConversation();
  }, [conversationId, startNewConversation]);

  const dismissError = useCallback(() => setError(""), []);

  return {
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
  };
}
