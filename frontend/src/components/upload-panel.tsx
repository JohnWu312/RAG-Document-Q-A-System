"use client";

import { FormEvent, useState } from "react";

export function UploadPanel({
  submitting,
  onUpload,
}: {
  submitting: boolean;
  onUpload: (file: File) => Promise<void> | void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const inputId = "document-upload-input";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const form = event.currentTarget;

    if (!file) {
      setError("请选择 TXT 或 Markdown 文档");
      return;
    }

    try {
      await onUpload(file);
      setFile(null);
      form.reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : "上传文档失败");
    }
  }

  return (
    <form className="upload-panel" onSubmit={handleSubmit}>
      <div className="upload-steps">
        <span className="upload-step-badge">第 1 步</span>
        <p>先选文件，再点击右侧上传。</p>
      </div>

      <label className="file-picker" htmlFor={inputId}>
        <input
          id={inputId}
          aria-label="选择文档"
          accept=".txt,.md,.markdown,text/plain,text/markdown"
          className="sr-only-input"
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          type="file"
        />
        <span className="file-picker-button">点击这里选择文件</span>
        <strong>{file ? file.name : "尚未选择文件"}</strong>
        <small>{file ? "第 2 步: 点击“上传文档”提交" : "支持 .txt, .md, .markdown"}</small>
      </label>

      {error ? <p className="form-error">{error}</p> : null}

      <div className="upload-actions">
        <button className="primary-button" disabled={submitting} type="submit">
          {submitting ? "上传中" : "上传文档"}
        </button>
        <span>{file ? "文件已选中" : "需要先选文件"}</span>
      </div>
    </form>
  );
}
