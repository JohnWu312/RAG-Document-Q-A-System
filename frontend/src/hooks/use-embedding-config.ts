"use client";

import { useCallback, useEffect, useState } from "react";
import { getEmbeddingConfig, updateEmbeddingConfig } from "../api/config";
import type { EmbeddingConfigRead, EmbeddingConfigUpdate } from "../types/api";

export interface EmbeddingState {
  config: EmbeddingConfigRead | null;
  loading: boolean;
  error: string | null;
  verified: boolean;
}

export function useEmbeddingConfig() {
  const [config, setConfig] = useState<EmbeddingConfigRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      setConfig(await getEmbeddingConfig());
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取 Embedding 配置失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    void getEmbeddingConfig()
      .then((initialConfig) => {
        if (active) {
          setConfig(initialConfig);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof Error ? err.message : "读取 Embedding 配置失败");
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

  const saveConfig = useCallback(async (update: EmbeddingConfigUpdate) => {
    setError(null);
    const saved = await updateEmbeddingConfig(update);
    setConfig(saved);
    return saved;
  }, []);

  return {
    state: {
      config,
      loading,
      error,
      verified: config?.verified === true,
    } satisfies EmbeddingState,
    load,
    saveConfig,
  };
}
