import { requestJson } from "./client";
import type { QALogDetailRead } from "../types/api";

export function getQALogDetail(logId: string): Promise<QALogDetailRead> {
  return requestJson<QALogDetailRead>(`/api/logs/qa/${logId}`);
}
