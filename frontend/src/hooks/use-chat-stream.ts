"use client";

import { useCallback, useReducer } from "react";
import { streamQuestion } from "../api/chat";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
}

export interface ChatState {
  messages: ChatMessage[];
  streaming: boolean;
  error: string | null;
  sessionId: string | null;
  logId: string | null;
}

export type ChatAction =
  | { type: "start"; question: string }
  | { type: "delta"; content: string }
  | { type: "done"; sessionId: string; logId: string | null }
  | { type: "error"; message: string; logId: string | null };

export const initialChatState: ChatState = {
  messages: [],
  streaming: false,
  error: null,
  sessionId: null,
  logId: null,
};

export function chatReducer(
  state: ChatState,
  action: ChatAction,
): ChatState {
  switch (action.type) {
    case "start":
      return {
        ...state,
        messages: [
          ...state.messages,
          createMessage("user", action.question),
          createMessage("assistant", ""),
        ],
        streaming: true,
        error: null,
        logId: null,
      };
    case "delta":
      return {
        ...state,
        messages: appendToLatestAssistant(state.messages, action.content),
      };
    case "done":
      return {
        ...state,
        streaming: false,
        sessionId: action.sessionId,
        logId: action.logId,
      };
    case "error":
      return {
        ...state,
        streaming: false,
        error: action.message,
        logId: action.logId,
      };
  }
}

export function useChatStream() {
  const [state, dispatch] = useReducer(chatReducer, initialChatState);

  const send = useCallback(
    async (question: string, documentIds: string[] = []) => {
      const trimmed = question.trim();

      if (!trimmed || state.streaming) {
        return;
      }

      dispatch({ type: "start", question: trimmed });

      try {
        await streamQuestion(
          {
            question: trimmed,
            session_id: state.sessionId,
            document_ids: documentIds.length > 0 ? documentIds : null,
          },
          (event) => {
            if (event.event === "delta" && isRecord(event.data)) {
              dispatch({
                type: "delta",
                content: String(event.data.content ?? ""),
              });
            }

            if (event.event === "done" && isRecord(event.data)) {
              dispatch({
                type: "done",
                sessionId: String(event.data.session_id ?? ""),
                logId:
                  typeof event.data.log_id === "string"
                    ? event.data.log_id
                    : null,
              });
            }

            if (event.event === "error" && isRecord(event.data)) {
              dispatch({
                type: "error",
                message: String(event.data.message ?? "流式问答失败"),
                logId:
                  typeof event.data.log_id === "string"
                    ? event.data.log_id
                    : null,
              });
            }
          },
        );
      } catch (err) {
        dispatch({
          type: "error",
          message: err instanceof Error ? err.message : "流式问答失败",
          logId: null,
        });
      }
    },
    [state.sessionId, state.streaming],
  );

  return { state, send };
}

function createMessage(role: ChatMessage["role"], content: string): ChatMessage {
  return {
    id: `${role}-${Date.now()}-${Math.random().toString(36).slice(2)}`,
    role,
    content,
  };
}

function appendToLatestAssistant(
  messages: ChatMessage[],
  content: string,
): ChatMessage[] {
  const index = messages.findLastIndex((message) => message.role === "assistant");

  if (index === -1) {
    return messages;
  }

  return messages.map((message, messageIndex) =>
    messageIndex === index
      ? { ...message, content: `${message.content}${content}` }
      : message,
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
