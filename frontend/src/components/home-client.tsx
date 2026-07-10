"use client";

import { ChatWorkspace } from "./chat-workspace";
import { ProviderSetupGate } from "./provider-setup-gate";
import { useProviderConfig } from "../hooks/use-provider-config";

export function HomeClient() {
  const provider = useProviderConfig();

  return (
    <ProviderSetupGate state={provider.state} onSave={provider.saveConfig}>
      <ChatWorkspace
        provider={provider.state}
        onSaveProvider={provider.saveConfig}
      />
    </ProviderSetupGate>
  );
}
