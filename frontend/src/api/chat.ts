import { requestJson, requestStream } from "./client";
import { parseSseEvents, type SseEvent } from "./sse";
import type { ChatRequest, ChatResponse } from "../types/api";

export function askQuestion(request: ChatRequest): Promise<ChatResponse> {
  return requestJson<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function streamQuestion(
  request: ChatRequest,
  onEvent: (event: SseEvent) => void,
): Promise<void> {
  const stream = await requestStream("/api/chat/stream", request);
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }

    buffer += decoder.decode(value, { stream: true });
    const lastBoundary = findLastEventBoundary(buffer);

    if (lastBoundary === -1) {
      continue;
    }

    const completeText = buffer.slice(0, lastBoundary);
    buffer = buffer.slice(lastBoundary);

    for (const event of parseSseEvents(completeText)) {
      onEvent(event);
    }
  }

  buffer += decoder.decode();

  if (buffer.trim().length > 0) {
    for (const event of parseSseEvents(buffer)) {
      onEvent(event);
    }
  }
}

function findLastEventBoundary(text: string): number {
  const lf = text.lastIndexOf("\n\n");
  const crlf = text.lastIndexOf("\r\n\r\n");
  const boundary = Math.max(lf, crlf);

  if (boundary === -1) {
    return -1;
  }

  return boundary + (boundary === crlf ? 4 : 2);
}
