import type { DocumentRead } from "../types/api";

export function DocumentTable({
  documents,
  deletingId,
  onDelete,
}: {
  documents: DocumentRead[];
  deletingId: string | null;
  onDelete: (documentId: string) => void;
}) {
  return (
    <div className="document-list" aria-label="文档列表">
      {documents.map((document) => (
        <article className="document-row" key={document.id}>
          <div>
            <h3>{document.filename}</h3>
            <p>
              {document.format} · {formatBytes(document.size_bytes)} ·{" "}
              {formatDate(document.created_at)}
            </p>
          </div>
          <div className="document-row-meta">
            <span className={`parse-status parse-status-${document.parse_status}`}>
              {formatStatus(document.parse_status)}
            </span>
            <button
              aria-label={`删除 ${document.filename}`}
              className="danger-button"
              disabled={deletingId === document.id}
              onClick={() => onDelete(document.id)}
              type="button"
            >
              {deletingId === document.id ? "删除中" : "删除"}
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString();
}

function formatStatus(status: string): string {
  const labels: Record<string, string> = {
    ready: "可问答",
    pending: "解析中",
    parsing: "解析中",
    failed: "解析失败",
  };

  return labels[status] ?? status;
}
