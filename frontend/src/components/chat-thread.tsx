"use client";

import { Avatar, Card, Empty, Flex, Space, Typography } from "antd";
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";
import type { ChatMessage } from "../hooks/use-chat-stream";

export function ChatThread({
  messages,
  streaming,
  afterMessages,
}: {
  messages: ChatMessage[];
  streaming: boolean;
  afterMessages?: ReactNode;
}) {
  const bottomRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  if (messages.length === 0) {
    return <Empty className="chat-empty-state" description={<Space orientation="vertical"><Typography.Title level={4}>直接开始提问</Typography.Title><Typography.Text type="secondary">有可用文档时会优先检索；没有文档时仍可进行普通多轮问答。</Typography.Text></Space>} />;
  }

  return (
    <Flex vertical gap={12} className="chat-thread" aria-live="polite">
      {messages.map((message) => {
        const isUser = message.role === "user";
        const content = message.content || (streaming && !isUser ? "\u6b63\u5728\u68c0\u7d22\u5e76\u751f\u6210..." : "...");

        return (
          <Flex key={message.id} justify={isUser ? "end" : "start"}>
            <Card
              size="small"
              className={`message-body chat-message-${message.role}`}
              style={{
                width: "fit-content",
                maxWidth: "76%",
                background: isUser ? "#ffffff" : "#f3f8ff",
                borderColor: isUser ? "#d9e2ec" : "#cfe2ff",
                color: "#172033",
              }}
              styles={{ body: { padding: 12 } }}
            >
              <Space align="start">
                <Avatar style={{ backgroundColor: isUser ? "#64748b" : "#2563eb" }}>
                  {isUser ? "\u6211" : "AI"}
                </Avatar>
                <Space orientation="vertical" size={2}>
                  <Typography.Text strong>{isUser ? "\u4f60" : "AI \u52a9\u624b"}</Typography.Text>
                  <Typography.Paragraph style={{ margin: 0, color: "inherit", whiteSpace: "pre-wrap" }}>
                    {content}
                  </Typography.Paragraph>
                </Space>
              </Space>
            </Card>
          </Flex>
        );
      })}
      {afterMessages}
      <div ref={bottomRef} />
    </Flex>
  );
}
