"use client";

import { Button, Popconfirm, Space, Table, Tag, Typography } from "antd";
import type { TableColumnsType } from "antd";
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
  const columns: TableColumnsType<DocumentRead> = [
    {
      title: "文件",
      dataIndex: "filename",
      render: (filename: string, document) => (
        <Space orientation="vertical" size={0}>
          <Typography.Text strong>{filename}</Typography.Text>
          <Typography.Text type="secondary">{document.format} · {formatBytes(document.size_bytes)}</Typography.Text>
        </Space>
      ),
    },
    { title: "上传时间", dataIndex: "created_at", render: formatDate, responsive: ["md"] },
    {
      title: "状态",
      dataIndex: "parse_status",
      render: (status: string) => <Tag color={status === "ready" ? "success" : status === "failed" ? "error" : "processing"}>{formatStatus(status)}</Tag>,
    },
    {
      title: "操作",
      key: "actions",
      render: (_, document) => (
        <Popconfirm title="删除此文档？" description="对应的向量索引也会被删除。" okText="删除" cancelText="取消" okButtonProps={{ danger: true }} onConfirm={() => onDelete(document.id)}>
          <Button danger size="small" loading={deletingId === document.id}>删除</Button>
        </Popconfirm>
      ),
    },
  ];
  return <Table rowKey="id" columns={columns} dataSource={documents} pagination={false} size="middle" scroll={{ x: 640 }} />;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function formatStatus(status: string): string {
  return { ready: "可问答", pending: "解析中", parsing: "解析中", failed: "解析失败" }[status] ?? status;
}
