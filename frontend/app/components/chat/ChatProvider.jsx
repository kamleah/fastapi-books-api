"use client";

/**
 * ChatProvider: creates the chat state ONCE (in layout.jsx) so it survives page
 * navigation. Read it with useChat().
 */

import { createContext, useContext } from "react";
import { useBookAgentChat } from "@/hooks/useBookAgentChat";

const ChatContext = createContext(null);

export function ChatProvider({ children }) {
  const chat = useBookAgentChat();
  return <ChatContext.Provider value={chat}>{children}</ChatContext.Provider>;
}

export function useChat() {
  const context = useContext(ChatContext);
  if (!context) throw new Error("useChat must be used inside <ChatProvider>.");
  return context;
}
