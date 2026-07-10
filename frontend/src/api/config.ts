import { requestJson } from "./client";
import type { ProviderConfigRead, ProviderConfigUpdate } from "../types/api";

export function getProviderConfig(): Promise<ProviderConfigRead> {
  return requestJson<ProviderConfigRead>("/api/config/provider");
}

export function updateProviderConfig(
  update: ProviderConfigUpdate,
): Promise<ProviderConfigRead> {
  return requestJson<ProviderConfigRead>("/api/config/provider", {
    method: "PUT",
    body: JSON.stringify(update),
  });
}
