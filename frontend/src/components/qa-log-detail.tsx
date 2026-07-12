"use client";

import { Alert, Collapse, Descriptions, Empty, Spin, Typography } from "antd";
import { useState } from "react";
import { getQALogDetail } from "../api/logs";
import type { QALogDetailRead } from "../types/api";

export function QALogDetail({ logId }: { logId: string }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<QALogDetailRead | null>(null);

  async function loadDetail() {
    if (detail || loading) return;
    setLoading(true);
    setError(null);
    try {
      setDetail(await getQALogDetail(logId));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "读取调用详情失败");
    } finally {
      setLoading(false);
    }
  }

  const trace = detail?.trace;
  const latency = trace?.latency_ms ?? detail?.latency_ms;
  return (
    <Collapse
      size="small"
      items={[{
        key: "trace",
        label: "查看本次调用详情",
        children: loading ? <Spin description="正在读取调用详情"><div style={{ minHeight: 80 }} /></Spin> : error ? <Alert type="error" showIcon message={error} /> : detail ? (
          <div className="trace-detail">
            <Descriptions size="small" column={1} bordered items={[
              { key: "log", label: "日志", children: detail.id },
              { key: "model", label: "模型", children: `${trace?.provider.type ?? detail.provider_type ?? "未知 provider"} · ${trace?.provider.model ?? detail.model ?? "未知模型"}` },
              { key: "latency", label: "耗时", children: latency === null ? "未知" : `${latency} ms` },
            ]} />
            {detail.error || trace?.error ? <Alert type="error" showIcon message="错误" description={trace?.error ?? detail.error} style={{ marginTop: 12 }} /> : null}
            <Typography.Title level={5}>检索片段</Typography.Title>
            {trace?.retrieved_chunks.length ? trace.retrieved_chunks.map((chunk) => <Collapse key={chunk.chunk_id} size="small" items={[{ key: chunk.chunk_id, label: `${chunk.filename} · score ${formatScore(chunk.score)}`, children: <Typography.Paragraph code style={{ whiteSpace: "pre-wrap" }}>{chunk.content}</Typography.Paragraph> }]} />) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="本次调用没有检索到相关片段" />}
            <Typography.Title level={5}>实际消息</Typography.Title>
            <Collapse size="small" items={(trace?.messages ?? []).map((message, index) => ({ key: `${message.role}-${index}`, label: message.role, children: <Typography.Paragraph code style={{ whiteSpace: "pre-wrap" }}>{message.content}</Typography.Paragraph> }))} />
            <Typography.Title level={5}>模型输出</Typography.Title>
            <Typography.Paragraph code style={{ whiteSpace: "pre-wrap" }}>{trace?.model_output ?? detail.answer ?? "无输出"}</Typography.Paragraph>
          </div>
        ) : null,
      }]}
      onChange={(keys) => { if (keys.includes("trace")) void loadDetail(); }}
    />
  );
}

function formatScore(score: number | null): string {
  return score === null ? "未知" : score.toFixed(4);
}
