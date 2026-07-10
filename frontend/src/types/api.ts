export type ProviderType = "fake" | "openai" | "claude" | "ollama" | "local";

export interface ProviderConfigRead {
  provider_type: ProviderType;
  model: string;
  base_url: string | null;
  extra: Record<string, unknown>;
  api_key_configured: boolean;
}

export interface ProviderConfigUpdate {
  provider_type: ProviderType;
  model: string;
  base_url?: string | null;
  api_key?: string | null;
  extra?: Record<string, unknown>;
}

export interface DocumentRead {
  id: string;
  filename: string;
  format: string;
  size_bytes: number;
  parse_status: string;
  created_at: string;
}

export interface DocumentListResponse {
  items: DocumentRead[];
}

export interface Citation {
  document_id: string;
  filename: string;
  chunk_id: string;
  snippet: string;
  score: number | null;
}

export interface ChatRequest {
  question: string;
  session_id?: string | null;
  document_ids?: string[] | null;
}

export interface ChatResponse {
  answer: string;
  session_id: string;
  citations: Citation[];
  log_id: string | null;
}

export interface DeleteDocumentResponse {
  status: string;
}
