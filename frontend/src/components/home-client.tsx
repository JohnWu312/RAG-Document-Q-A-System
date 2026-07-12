"use client";

import { ChatWorkspace } from "./chat-workspace";
import { ProviderSetupGate } from "./provider-setup-gate";
import { useEmbeddingConfig } from "../hooks/use-embedding-config";
import { useProviderConfig } from "../hooks/use-provider-config";

export function HomeClient() {
  const provider = useProviderConfig();
  const embedding = useEmbeddingConfig();

  return (
    <ProviderSetupGate state={provider.state}>
      <ChatWorkspace
        provider={provider.state}
        embedding={embedding.state}
        onSaveProvider={provider.saveConfig}
        onSaveEmbedding={embedding.saveConfig}
      />
    </ProviderSetupGate>
  );
}
