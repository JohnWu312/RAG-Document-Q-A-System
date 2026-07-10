import { requestForm, requestJson } from "./client";
import type {
  DeleteDocumentResponse,
  DocumentListResponse,
  DocumentRead,
} from "../types/api";

export function listDocuments(): Promise<DocumentListResponse> {
  return requestJson<DocumentListResponse>("/api/documents");
}

export function uploadDocument(file: File): Promise<DocumentRead> {
  const formData = new FormData();
  formData.append("file", file);
  return requestForm<DocumentRead>("/api/documents", formData);
}

export function deleteDocument(
  documentId: string,
): Promise<DeleteDocumentResponse> {
  return requestJson<DeleteDocumentResponse>(`/api/documents/${documentId}`, {
    method: "DELETE",
  });
}
