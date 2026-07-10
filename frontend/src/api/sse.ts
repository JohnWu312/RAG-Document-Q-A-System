export interface SseEvent<T = unknown> {
  event: string;
  data: T;
}

export function parseSseEvents(text: string): SseEvent[] {
  return text
    .split(/\r?\n\r?\n/)
    .filter((block) => block.trim().length > 0)
    .map(parseSseBlock);
}

function parseSseBlock(block: string): SseEvent {
  let event = "message";
  const dataLines: string[] = [];

  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("event:")) {
      event = line.slice("event:".length).trim();
    }

    if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trimStart());
    }
  }

  const dataText = dataLines.join("\n");

  return {
    event,
    data: dataText.length > 0 ? JSON.parse(dataText) : null,
  };
}
