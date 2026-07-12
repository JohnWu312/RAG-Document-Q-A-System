"use client";

import { Alert, Badge, Button, Form, Input, message, Space, Typography } from "antd";
import { useState } from "react";
import type { EmbeddingConfigRead, EmbeddingConfigUpdate } from "../types/api";

const defaultConfig: EmbeddingConfigRead = {
  model: "embedding-3",
  base_url: "https://open.bigmodel.cn/api/paas/v4/",
  api_key_configured: false,
  verified: false,
};

export function EmbeddingConfigForm({
  initialConfig,
  onSubmit,
  onBusyChange,
}: {
  initialConfig?: EmbeddingConfigRead | null;
  onSubmit: (update: EmbeddingConfigUpdate) => Promise<unknown> | unknown;
  onBusyChange?: (busy: boolean) => void;
}) {
  const config = initialConfig ?? defaultConfig;
  const [form] = Form.useForm<EmbeddingConfigUpdate>();
  const [submitting, setSubmitting] = useState(false);
  const [messageApi, contextHolder] = message.useMessage();

  async function handleFinish(values: EmbeddingConfigUpdate) {
    const messageKey = "embedding-initialization";
    setSubmitting(true);
    onBusyChange?.(true);
    messageApi.open({
      key: messageKey,
      type: "loading",
      content: "正在初始化默认文档的向量索引，请勿关闭设置窗口...",
      duration: 0,
    });

    try {
      await onSubmit({
        model: values.model.trim(),
        base_url: values.base_url.trim(),
        api_key: values.api_key.trim(),
      });
      form.setFieldValue("api_key", "");
      messageApi.success({
        key: messageKey,
        content: "默认文档向量索引初始化完成。",
        duration: 3,
      });
    } catch (error) {
      const errorMessage =
        error instanceof Error ? error.message : "默认文档向量索引初始化失败";
      messageApi.error({ key: messageKey, content: errorMessage, duration: 4 });
    } finally {
      setSubmitting(false);
      onBusyChange?.(false);
    }
  }

  return (
    <>
      {contextHolder}
      <Space orientation="vertical" size="middle" style={{ width: "100%" }}>
        <Space wrap>
          <Badge status={config.verified ? "success" : "warning"} text={config.verified ? "已验证" : "未验证"} />
          <Typography.Text type="secondary">
            {config.api_key_configured ? "API Key 已配置" : "API Key 未配置"}
          </Typography.Text>
        </Space>
        <Alert
          showIcon
          type="info"
          title="保存后会立即构建默认文档索引"
          description={<>接口需支持 OpenAI-compatible <Typography.Text code>/embeddings</Typography.Text>。</>}
        />
        <Form<EmbeddingConfigUpdate>
          form={form}
          layout="vertical"
          initialValues={{ model: config.model, base_url: config.base_url, api_key: "" }}
          onFinish={handleFinish}
          disabled={submitting}
        >
          <Form.Item label="Embedding 模型名称" name="model" rules={[{ required: true, whitespace: true, message: "请填写模型名称" }]}>
            <Input placeholder="embedding-3" />
          </Form.Item>
          <Form.Item label="Embedding Base URL" name="base_url" rules={[{ required: true, whitespace: true, message: "请填写 Base URL" }]}>
            <Input placeholder="https://open.bigmodel.cn/api/paas/v4/" />
          </Form.Item>
          <Form.Item label="Embedding API Key" name="api_key" rules={[{ required: true, whitespace: true, message: "请填写 API Key" }]}>
            <Input.Password autoComplete="new-password" />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={submitting} block>
            {submitting ? "正在初始化索引..." : "保存并初始化索引"}
          </Button>
        </Form>
      </Space>
    </>
  );
}
