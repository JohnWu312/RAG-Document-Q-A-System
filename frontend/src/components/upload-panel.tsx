"use client";

import { Alert, Button, Card, Upload } from "antd";
import type { UploadProps } from "antd";
import { useState } from "react";

export function UploadPanel({
  submitting,
  disabled,
  onUpload,
}: {
  submitting: boolean;
  disabled: boolean;
  onUpload: (file: File) => Promise<void> | void;
}) {
  const [error, setError] = useState<string | null>(null);

  const uploadProps: UploadProps = {
    accept: ".txt,.md,.markdown,.pdf,.docx,text/plain,text/markdown,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    maxCount: 1,
    disabled: disabled || submitting,
    beforeUpload: async (file) => {
      setError(null);
      try {
        await onUpload(file);
      } catch (uploadError) {
        setError(uploadError instanceof Error ? uploadError.message : "上传文档失败");
      }
      return false;
    },
    showUploadList: false,
  };

  return (
    <Card size="small" title="文档入库">
      <Upload {...uploadProps}>
        <Button type="primary" loading={submitting} disabled={disabled}>选择并上传文档</Button>
      </Upload>
      {disabled ? <Alert style={{ marginTop: 12 }} type="warning" showIcon message="请先配置并验证 Embedding" /> : null}
      {error ? <Alert style={{ marginTop: 12 }} type="error" showIcon message={error} /> : null}
    </Card>
  );
}
