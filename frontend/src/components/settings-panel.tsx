"use client";

import { useState } from "react";
import { ProviderConfigForm } from "./provider-config-form";
import type { ProviderConfigRead, ProviderConfigUpdate } from "../types/api";

export function SettingsPanel({
  config,
  onSave,
}: {
  config: ProviderConfigRead | null;
  onSave: (update: ProviderConfigUpdate) => Promise<unknown> | unknown;
}) {
  const [saved, setSaved] = useState(false);

  async function handleSave(update: ProviderConfigUpdate) {
    await onSave(update);
    setSaved(true);
  }

  return (
    <section className="settings-panel">
      {saved ? <div className="feedback feedback-success">配置已保存</div> : null}

      <ProviderConfigForm
        key={config?.provider_type ?? "settings-config"}
        initialConfig={config}
        onSubmit={handleSave}
      />
    </section>
  );
}
