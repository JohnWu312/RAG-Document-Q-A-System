"use client";

import { Alert, Button, Empty, Modal, Result, Space, Spin, Typography } from "antd";
import { DocumentTable } from "./document-table";
import { UploadPanel } from "./upload-panel";
import type { DocumentRead, DocumentRebuildAllResponse } from "../types/api";

export function DocumentManagerModal({
  open,
  documents,
  loading,
  submitting,
  deletingId,
  rebuilding,
  rebuildResult,
  embeddingVerified,
  error,
  onClose,
  onUpload,
  onDelete,
  onRebuildAll,
}: {
  open: boolean;
  documents: DocumentRead[];
  loading: boolean;
  submitting: boolean;
  deletingId: string | null;
  rebuilding: boolean;
  rebuildResult: DocumentRebuildAllResponse | null;
  embeddingVerified: boolean;
  error: string | null;
  onClose: () => void;
  onUpload: (file: File) => Promise<void> | void;
  onDelete: (documentId: string) => void;
  onRebuildAll: () => Promise<unknown> | void;
}) {
  const succeededCount = rebuildResult?.succeeded_document_ids.length ?? 0;
  const failedCount = rebuildResult ? Object.keys(rebuildResult.failed_documents).length : 0;

  return (
    <Modal title="文档管理" open={open} onCancel={onClose} footer={null} width={880}>
      <Space orientation="vertical" size="middle" style={{ width: "100%" }}>
        {!embeddingVerified ? (
          <Alert
            showIcon
            type="warning"
            message="上传和重建需要已验证的 Embedding 配置"
            description="端点必须支持 OpenAI-compatible /embeddings。"
          />
        ) : null}
        <UploadPanel submitting={submitting} disabled={!embeddingVerified} onUpload={onUpload} />
        <Alert
          type="info"
          showIcon
          message="索引维护"
          description="使用当前已验证的 Embedding 配置重建全部文档向量。"
          action={<Button loading={rebuilding} disabled={!embeddingVerified} onClick={() => void onRebuildAll()}>重建全部索引</Button>}
        />
        {rebuildResult ? (
          <Result
            status={failedCount > 0 ? "warning" : "success"}
            title={`重建完成：成功 ${succeededCount} 份，失败 ${failedCount} 份`}
            style={{ padding: "8px 0" }}
          />
        ) : null}
        {error ? <Alert type="error" showIcon message={error} /> : null}
        {loading ? <Spin description="正在读取文档"><div style={{ minHeight: 120 }} /></Spin> : null}
        {!loading && documents.length === 0 ? (
          <Empty description="还没有文档。配置并验证 Embedding 后即可上传。" />
        ) : null}
        {documents.length > 0 ? <DocumentTable documents={documents} deletingId={deletingId} onDelete={onDelete} /> : null}
        <Typography.Text type="secondary">支持 .txt、.md、.pdf 和 .docx 文件；扫描版 PDF 需先完成 OCR。</Typography.Text>
      </Space>
    </Modal>
  );
}
