"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { MAX_MESSAGE_LENGTH } from "@/lib/chat";

/**
 * Streams NDJSON from /api/chat/stream.
 * Each line is {"text": "..."} and the stream ends with {"done": true}.
 */
// NOTE: the home-page chat uses useBookAgentChat instead. This simpler hook talks to
// /llm/chat/stream (plain Gemini, no login or memory) and is kept as a small streaming
// example.
export function useChatStream() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const abortRef = useRef(null);
  const nextId = useRef(0);

  useEffect(() => () => abortRef.current?.abort(), []);

  const patchLastAssistant = useCallback((patch) => {
    setMessages((current) => {
      const index = current.length - 1;
      if (index < 0 || current[index].role !== "assistant") return current;
      const next = [...current];
      next[index] = { ...next[index], ...patch(next[index]) };
      return next;
    });
  }, []);

  const send = useCallback(
    async (rawText) => {
      const message = rawText.trim();
      if (!message || loading || message.length > MAX_MESSAGE_LENGTH) return;

      setError("");
      setLoading(true);
      setMessages((current) => [
        ...current,
        { id: ++nextId.current, role: "user", content: message },
        { id: ++nextId.current, role: "assistant", content: "", streaming: true },
      ]);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const response = await fetch("/api/chat/stream", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/x-ndjson" },
          body: JSON.stringify({ message }),
          signal: controller.signal,
        });

        if (!response.ok) {
          let details = "";
          try {
            const payload = await response.json();
            details = payload.error || payload.detail || payload.details || "";
          } catch {
            details = await response.text().catch(() => "");
          }
          throw new Error(`Request failed (${response.status})${details ? `: ${details}` : ""}`);
        }
        if (!response.body) throw new Error("The server did not return a readable response stream.");

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let receivedDone = false;

        const handleLine = (line) => {
          if (!line.trim()) return;
          let item;
          try {
            item = JSON.parse(line);
          } catch {
            throw new Error("Received an invalid JSON line from the backend.");
          }
          if (item.error) throw new Error(item.error);
          if (typeof item.text === "string" && item.text.length > 0) {
            patchLastAssistant((last) => ({ content: last.content + item.text }));
          }
          if (item.done === true) receivedDone = true;
        };

        try {
          // Read the response body chunk by chunk until the server closes it.
          while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            // Network chunks and NDJSON lines do not necessarily align.
            buffer += decoder.decode(value, { stream: true });
            // Keep the last, possibly incomplete, line in the buffer and process only
            // complete lines.
            const lines = buffer.split("\n");
            buffer = lines.pop() ?? "";
            for (const line of lines) handleLine(line);
          }
          buffer += decoder.decode();
          if (buffer.trim()) handleLine(buffer);
        } finally {
          reader.releaseLock();
        }

        if (!receivedDone) throw new Error("The stream ended before the completion signal arrived.");
        patchLastAssistant(() => ({ streaming: false }));
      } catch (caught) {
        if (caught?.name !== "AbortError") {
          setError(caught instanceof Error ? caught.message : "An unexpected error occurred.");
          patchLastAssistant(() => ({ streaming: false }));
        }
      } finally {
        setLoading(false);
        abortRef.current = null;
      }
    },
    [loading, patchLastAssistant],
  );

  const stop = useCallback(() => {
    abortRef.current?.abort();
    setLoading(false);
    patchLastAssistant(() => ({ streaming: false }));
  }, [patchLastAssistant]);

  const clear = useCallback(() => {
    abortRef.current?.abort();
    setMessages([]);
    setError("");
    setLoading(false);
  }, []);

  const dismissError = useCallback(() => setError(""), []);

  return { messages, loading, error, send, stop, clear, dismissError };
}
