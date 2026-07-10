"use client";

import { FormEvent, useMemo, useState } from "react";
import type {
  ProviderConfigRead,
  ProviderConfigUpdate,
  ProviderType,
} from "../types/api";

const providerOptions: { value: ProviderType; label: string }[] = [
  { value: "fake", label: "Fake" },
  { value: "openai", label: "OpenAI" },
  { value: "claude", label: "Claude" },
  { value: "ollama", label: "Ollama" },
  { value: "local", label: "Local" },
];

const defaultConfig: ProviderConfigRead = {
  provider_type: "fake",
  model: "fake-model",
  base_url: null,
  extra: {},
  api_key_configured: false,
};

export function ProviderConfigForm({
  initialConfig,
  onSubmit,
}: {
  initialConfig?: ProviderConfigRead | null;
  onSubmit: (update: ProviderConfigUpdate) => Promise<unknown> | unknown;
}) {
  const config = initialConfig ?? defaultConfig;
  const [providerType, setProviderType] = useState<ProviderType>(
    config.provider_type,
  );
  const [model, setModel] = useState(config.model);
  const [baseUrl, setBaseUrl] = useState(config.base_url ?? "");
  const [apiKey, setApiKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const apiKeyRequired = useMemo(
    () =>
      (providerType === "openai" || providerType === "claude") &&
      (!config.api_key_configured || providerType !== config.provider_type),
    [providerType, config.api_key_configured, config.provider_type],
  );

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!model.trim()) {
      setError("模型名称不能为空");
      return;
    }

    if (apiKeyRequired && !apiKey.trim()) {
      setError("OpenAI 和 Claude 需要 API key");
      return;
    }

    const update: ProviderConfigUpdate = {
      provider_type: providerType,
      model: model.trim(),
      base_url: baseUrl.trim() ? baseUrl.trim() : null,
      api_key: apiKey.trim() ? apiKey.trim() : null,
      extra: {},
    };

    setSubmitting(true);

    try {
      await onSubmit(update);
      setApiKey("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存模型配置失败");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <div className="form-grid">
        <label>
          <span>模型厂商</span>
          <select
            value={providerType}
            onChange={(event) => setProviderType(event.target.value as ProviderType)}
          >
            {providerOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>模型名称</span>
          <input
            value={model}
            onChange={(event) => setModel(event.target.value)}
            placeholder="gpt-4o-mini"
          />
        </label>

        <label>
          <span>Base URL</span>
          <input
            value={baseUrl}
            onChange={(event) => setBaseUrl(event.target.value)}
            placeholder="http://127.0.0.1:11434"
          />
        </label>

        <label>
          <span>API key</span>
          <input
            aria-label="API key"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder={config.api_key_configured ? "已配置, 留空则不更新" : "仅提交给后端"}
            type="password"
          />
        </label>
      </div>

      {error ? <p className="form-error">{error}</p> : null}

      <div className="form-actions">
        <button className="primary-button" disabled={submitting} type="submit">
          {submitting ? "保存中" : "保存配置"}
        </button>
      </div>
    </form>
  );
}
