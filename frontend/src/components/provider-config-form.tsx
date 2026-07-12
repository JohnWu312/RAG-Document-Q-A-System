"use client";

import { Badge, Button, Form, Input, Select, Space } from "antd";
import { useMemo, useState } from "react";
import type { ProviderConfigRead, ProviderConfigUpdate, ProviderType } from "../types/api";

const providerOptions = [
  { value: "openai", label: "OpenAI" },
  { value: "claude", label: "Claude" },
  { value: "ollama", label: "Ollama" },
  { value: "local", label: "本地兼容服务" },
] satisfies { value: ProviderType; label: string }[];

const defaultConfig: ProviderConfigRead = {
  provider_type: "openai",
  model: "gpt-5.4-mini",
  base_url: null,
  extra: {},
  api_key_configured: false,
};

export function ProviderConfigForm({
  initialConfig,
  onSubmit,
  disabled = false,
}: {
  initialConfig?: ProviderConfigRead | null;
  onSubmit: (update: ProviderConfigUpdate) => Promise<unknown> | unknown;
  disabled?: boolean;
}) {
  const config = initialConfig ?? defaultConfig;
  const [form] = Form.useForm<ProviderConfigUpdate>();
  const [submitting, setSubmitting] = useState(false);
  const providerType = Form.useWatch("provider_type", form) ?? config.provider_type;
  const cloudProvider = providerType === "openai" || providerType === "claude";
  const localProvider = providerType === "ollama" || providerType === "local";
  const apiKeyLabel = useMemo(() => `${providerType === "claude" ? "Claude" : "问答"} API Key`, [providerType]);

  async function handleFinish(values: ProviderConfigUpdate) {
    setSubmitting(true);
    try {
      await onSubmit({
        ...values,
        model: values.model.trim(),
        base_url: values.base_url?.trim() || null,
        api_key: values.api_key?.trim() || null,
        extra: {},
      });
      form.setFieldValue("api_key", "");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Form<ProviderConfigUpdate>
      form={form}
      layout="vertical"
      initialValues={{ provider_type: config.provider_type, model: config.model, base_url: config.base_url ?? "", api_key: "" }}
      onFinish={handleFinish}
      disabled={disabled || submitting}
    >
      <Space style={{ marginBottom: 16 }}>
        <Badge
          status={!cloudProvider || config.api_key_configured ? "success" : "warning"}
          text={cloudProvider ? (config.api_key_configured ? "API Key 已配置" : "API Key 未配置") : "无需 API Key"}
        />
      </Space>
      <Form.Item label="模型厂商" name="provider_type" rules={[{ required: true }]}>
        <Select options={providerOptions} />
      </Form.Item>
      <Form.Item label="问答模型名称" name="model" rules={[{ required: true, whitespace: true, message: "请填写模型名称" }]}>
        <Input placeholder="gpt-5.4-mini" />
      </Form.Item>
      <Form.Item label="问答 Base URL" name="base_url" rules={localProvider ? [{ required: true, whitespace: true, message: "本地服务需要 Base URL" }] : []}>
        <Input placeholder="http://127.0.0.1:11434" />
      </Form.Item>
      {cloudProvider ? (
        <Form.Item label={apiKeyLabel} name="api_key" rules={[{ required: true, whitespace: true, message: "请填写 API Key" }]}>
          <Input.Password autoComplete="new-password" />
        </Form.Item>
      ) : null}
      <Button type="primary" htmlType="submit" loading={submitting} block>
        保存问答模型
      </Button>
    </Form>
  );
}
