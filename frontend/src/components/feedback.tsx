import { Alert, Empty, Spin } from "antd";

export function LoadingBlock({ label = "正在加载" }: { label?: string }) {
  return <Spin description={label}><div style={{ minHeight: 80 }} /></Spin>;
}

export function ErrorBlock({ message }: { message: string }) {
  return <Alert type="error" showIcon message={message} />;
}

export function EmptyState({ title, description }: { title: string; description?: string }) {
  return <Empty description={description ? `${title}：${description}` : title} />;
}
