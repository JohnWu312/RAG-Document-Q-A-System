import { requestJson } from "./client";
import type {
  EmbeddingConfigRead,
  EmbeddingConfigUpdate,
  ProviderConfigRead,
  ProviderConfigUpdate,
} from "../types/api";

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

export function getEmbeddingConfig(): Promise<EmbeddingConfigRead> {
  return requestJson<EmbeddingConfigRead>("/api/config/embedding");
}

export function updateEmbeddingConfig(
  update: EmbeddingConfigUpdate,
): Promise<EmbeddingConfigRead> {
  return requestJson<EmbeddingConfigRead>("/api/config/embedding", {
    method: "PUT",
    body: JSON.stringify(update),
  });
}
