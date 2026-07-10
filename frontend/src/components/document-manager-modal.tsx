"use client";

import { DocumentTable } from "./document-table";
import { EmptyState, ErrorBlock, LoadingBlock } from "./feedback";
import { Modal } from "./modal";
import { UploadPanel } from "./upload-panel";
import type { DocumentRead } from "../types/api";

export function DocumentManagerModal({
  open,
  documents,
  loading,
  submitting,
  deletingId,
  error,
  onClose,
  onUpload,
  onDelete,
}: {
  open: boolean;
  documents: DocumentRead[];
  loading: boolean;
  submitting: boolean;
  deletingId: string | null;
  error: string | null;
  onClose: () => void;
  onUpload: (file: File) => Promise<void> | void;
  onDelete: (documentId: string) => void;
}) {
  return (
    <Modal
      title="文档管理"
      description="上传 TXT 或 Markdown 文档，解析完成后即可在对话中引用。"
      open={open}
      onClose={onClose}
    >
      <div className="stack">
        <UploadPanel submitting={submitting} onUpload={onUpload} />

        {error ? <ErrorBlock message={error} /> : null}
        {loading ? <LoadingBlock label="正在读取文档" /> : null}

        {!loading && documents.length === 0 ? (
          <EmptyState
            title="还没有文档"
            description="先上传一份文档，再回到聊天框提问。"
          />
        ) : null}

        {documents.length > 0 ? (
          <DocumentTable
            documents={documents}
            deletingId={deletingId}
            onDelete={onDelete}
          />
        ) : null}
      </div>
    </Modal>
  );
}
