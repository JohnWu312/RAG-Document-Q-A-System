"use client";

import { useEffect, useRef } from "react";
import type { ChatMessage } from "../hooks/use-chat-stream";

export function ChatThread({
  messages,
  streaming,
}: {
  messages: ChatMessage[];
  streaming: boolean;
}) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  if (messages.length === 0) {
    return (
      <div className="chat-empty-state">
        <p className="eyebrow">Start</p>
        <h2>上传文档后直接提问</h2>
        <p>聊天区会保留多轮上下文，并始终围绕已解析的文档回答。</p>
      </div>
    );
  }

  return (
    <div className="chat-thread">
      {messages.map((message) => (
        <article
          className={`chat-message chat-message-${message.role}`}
          key={message.id}
        >
          <div className="message-body">
            <div className="message-role">
              {message.role === "user" ? "你" : "AI 助手"}
            </div>
            <p>
              {message.content ||
                (streaming && message.role === "assistant" ? "正在检索并生成..." : "...")}
            </p>
          </div>
        </article>
      ))}
      <div ref={bottomRef} />
    </div>
  );
}
