"use client";

import { Button, Input, Space, Typography } from "antd";
import { useState } from "react";

export function ChatComposer({
  disabled,
  streaming,
  statusText,
  onSubmit,
}: {
  disabled: boolean;
  streaming: boolean;
  statusText: string;
  onSubmit: (question: string) => Promise<void> | void;
}) {
  const [question, setQuestion] = useState("");

  async function sendQuestion() {
    if (!question.trim() || disabled || streaming) return;
    await onSubmit(question.trim());
    setQuestion("");
  }

  return (
    <div className="chat-composer">
      <Input.TextArea
        aria-label="问题"
        autoSize={{ minRows: 3, maxRows: 6 }}
        disabled={disabled || streaming}
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onPressEnter={(event) => {
          if (event.shiftKey) return;
          event.preventDefault();
          void sendQuestion();
        }}
        placeholder="输入问题，Enter 发送，Shift + Enter 换行"
      />
      <Space style={{ display: "flex", justifyContent: "space-between", marginTop: 12 }} align="center">
        <Typography.Text type="secondary">{statusText}</Typography.Text>
        <Button type="primary" loading={streaming} disabled={disabled || !question.trim()} onClick={() => void sendQuestion()}>
          {streaming ? "生成中" : "发送"}
        </Button>
      </Space>
    </div>
  );
}
