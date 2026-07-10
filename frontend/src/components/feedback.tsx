export function LoadingBlock({ label = "正在加载" }: { label?: string }) {
  return <div className="feedback feedback-muted">{label}</div>;
}

export function ErrorBlock({ message }: { message: string }) {
  return <div className="feedback feedback-error">{message}</div>;
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description?: string;
}) {
  return (
    <div className="empty-state">
      <h2>{title}</h2>
      {description ? <p>{description}</p> : null}
    </div>
  );
}
