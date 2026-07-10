"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { getProviderConfig, updateProviderConfig } from "../api/config";
import type { ProviderConfigRead, ProviderConfigUpdate } from "../types/api";

export interface ProviderState {
  config: ProviderConfigRead | null;
  loading: boolean;
  error: string | null;
  confirmedThisSession: boolean;
  setupRequired: boolean;
}

export function useProviderConfig() {
  const [config, setConfig] = useState<ProviderConfigRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirmedThisSession, setConfirmedThisSession] = useState(
    () =>
      typeof window !== "undefined" &&
      window.sessionStorage.getItem("provider-config-confirmed") === "true",
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      setConfig(await getProviderConfig());
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取模型配置失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    async function loadInitial() {
      try {
        const initialConfig = await getProviderConfig();

        if (active) {
          setConfig(initialConfig);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "读取模型配置失败");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadInitial();

    return () => {
      active = false;
    };
  }, []);

  const setupRequired = useMemo(() => {
    if (!config) {
      return true;
    }

    const keyRequired =
      (config.provider_type === "openai" || config.provider_type === "claude") &&
      !config.api_key_configured;

    return !confirmedThisSession || keyRequired;
  }, [config, confirmedThisSession]);

  const saveConfig = useCallback(async (update: ProviderConfigUpdate) => {
    setError(null);
    const saved = await updateProviderConfig(update);
    setConfig(saved);
    window.sessionStorage.setItem("provider-config-confirmed", "true");
    setConfirmedThisSession(true);
    return saved;
  }, []);

  return {
    state: {
      config,
      loading,
      error,
      confirmedThisSession,
      setupRequired,
    } satisfies ProviderState,
    load,
    saveConfig,
  };
}
