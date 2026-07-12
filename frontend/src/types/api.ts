export type ProviderType = "openai" | "claude" | "ollama" | "local";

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

export interface EmbeddingConfigRead {
  model: string;
  base_url: string;
  api_key_configured: boolean;
  verified: boolean;
}

export interface EmbeddingConfigUpdate {
  model: string;
  base_url: string;
  api_key: string;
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

export interface DocumentRebuildAllResponse {
  succeeded_document_ids: string[];
  failed_documents: Record<string, string>;
}

export interface QARetrievedChunk {
  chunk_id: string;
  document_id: string;
  filename: string;
  content: string;
  score: number | null;
}

export interface QATraceMessage {
  role: string;
  content: string;
}

export interface QATrace {
  retrieval_query: string;
  retrieved_chunks: QARetrievedChunk[];
  messages: QATraceMessage[];
  model_output: string | null;
  provider: { type: string | null; model: string | null };
  latency_ms: number;
  error: string | null;
}

export interface QALogDetailRead {
  id: string;
  session_id: string;
  question: string;
  answer: string | null;
  citations: Citation[];
  provider_type: string | null;
  model: string | null;
  latency_ms: number | null;
  created_at: string;
  error: string | null;
  trace: QATrace | null;
}
