"use client";

import { useCallback, useEffect, useState } from "react";
import { getProviderConfig, updateProviderConfig } from "../api/config";
import type {
  ProviderConfigRead,
  ProviderConfigUpdate,
  ProviderType,
} from "../types/api";

const supportedProviderTypes = new Set<ProviderType>([
  "openai",
  "claude",
  "ollama",
  "local",
]);

export interface ProviderState {
  config: ProviderConfigRead | null;
  loading: boolean;
  error: string | null;
  ready: boolean;
  readinessReason: string;
  setupRequired: boolean;
}

export function useProviderConfig() {
  const [config, setConfig] = useState<ProviderConfigRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      setConfig(await getProviderConfig());
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取问答模型配置失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    void getProviderConfig()
      .then((initialConfig) => {
        if (active) {
          setConfig(initialConfig);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof Error ? err.message : "读取问答模型配置失败");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  const readiness = getProviderReadiness(config);

  const saveConfig = useCallback(async (update: ProviderConfigUpdate) => {
    setError(null);
    const saved = await updateProviderConfig(update);
    setConfig(saved);
    return saved;
  }, []);

  return {
    state: {
      config,
      loading,
      error,
      ready: readiness.ready,
      readinessReason: readiness.reason,
      setupRequired: !readiness.ready,
    } satisfies ProviderState,
    load,
    saveConfig,
  };
}

function getProviderReadiness(config: ProviderConfigRead | null): {
  ready: boolean;
  reason: string;
} {
  if (!config) {
    return { ready: false, reason: "尚未读取到可用的问答模型配置。" };
  }

  if (!supportedProviderTypes.has(config.provider_type)) {
    return {
      ready: false,
      reason: "当前问答模型厂商不受支持，请前往模型设置重新选择。",
    };
  }

  if (!config.model.trim()) {
    return { ready: false, reason: "问答模型名称不能为空，请前往模型设置完成配置。" };
  }

  if (
    (config.provider_type === "openai" || config.provider_type === "claude") &&
    !config.api_key_configured
  ) {
    const providerName = config.provider_type === "openai" ? "OpenAI" : "Claude";
    return {
      ready: false,
      reason: `当前 ${providerName} 问答模型尚未配置 API Key，请前往模型设置完成配置。`,
    };
  }

  if (
    (config.provider_type === "ollama" || config.provider_type === "local") &&
    !config.base_url?.trim()
  ) {
    return {
      ready: false,
      reason: "Ollama / 本地问答模型需要填写模型名称和 Base URL。",
    };
  }

  return { ready: true, reason: "问答模型已就绪。" };
}
