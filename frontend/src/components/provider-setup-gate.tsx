"use client";

import { ReactNode } from "react";
import { ErrorBlock, LoadingBlock } from "./feedback";
import { ProviderConfigForm } from "./provider-config-form";
import type { ProviderState } from "../hooks/use-provider-config";
import type { ProviderConfigUpdate } from "../types/api";

export function ProviderSetupGate({
  state,
  onSave,
  children,
}: {
  state: ProviderState;
  onSave: (update: ProviderConfigUpdate) => Promise<unknown> | unknown;
  children: ReactNode;
}) {
  if (state.loading) {
    return <LoadingBlock label="正在读取模型配置" />;
  }

  if (!state.setupRequired) {
    return <>{children}</>;
  }

  return (
    <main className="setup-screen">
      <section className="setup-panel" aria-labelledby="provider-setup-title">
        <div className="section-heading">
          <h1 id="provider-setup-title">模型配置</h1>
          <p>配置当前问答流程使用的模型厂商、模型名称和必要凭据。</p>
        </div>

        {state.error ? <ErrorBlock message={state.error} /> : null}

        <ProviderConfigForm
          key={state.config?.provider_type ?? "new-config"}
          initialConfig={state.config}
          onSubmit={onSave}
        />
      </section>
    </main>
  );
}
