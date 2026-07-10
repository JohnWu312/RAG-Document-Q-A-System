"use client";

import { FormEvent, KeyboardEvent, useState } from "react";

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

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!question.trim()) {
      return;
    }

    await onSubmit(question);
    setQuestion("");
  }

  async function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }

    event.preventDefault();

    if (!question.trim() || disabled || streaming) {
      return;
    }

    await onSubmit(question);
    setQuestion("");
  }

  return (
    <form className="chat-composer" onSubmit={handleSubmit}>
      <label className="composer-field">
        <textarea
          aria-label="问题"
          disabled={disabled || streaming}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="输入问题"
          rows={3}
          value={question}
        />
      </label>

      <div className="composer-footer">
        <span>{statusText}</span>
        <button
          className="send-button"
          disabled={disabled || streaming || !question.trim()}
          type="submit"
        >
          {streaming ? "生成中" : "发送"}
        </button>
      </div>
    </form>
  );
}
