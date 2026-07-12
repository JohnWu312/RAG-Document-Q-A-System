"use client"

import { Alert, Card, Spin, Tabs, Typography } from "antd"
import { useState } from "react"
import { EmbeddingConfigForm } from "./embedding-config-form"
import { ProviderConfigForm } from "./provider-config-form"
import type {
  EmbeddingConfigRead,
  EmbeddingConfigUpdate,
  ProviderConfigRead,
  ProviderConfigUpdate,
} from "../types/api"

const copy = {
  provider: "\u95ee\u7b54\u6a21\u578b",
  embedding: "Embedding \u6a21\u578b",
  providerDescription:
    "\u51b3\u5b9a\u804a\u5929\u56de\u7b54\u7531\u54ea\u4e2a\u6a21\u578b\u751f\u6210\u3002\u6ca1\u6709\u6587\u6863\u65f6\u4ecd\u53ef\u8fdb\u884c\u666e\u901a\u95ee\u7b54\u3002",
  embeddingDescription:
    "\u8d1f\u8d23\u6587\u6863\u5411\u91cf\u5316\u3001\u4e0a\u4f20\u548c\u7d22\u5f15\u91cd\u5efa\uff0c\u4e0e\u95ee\u7b54\u6a21\u578b\u72ec\u7acb\u914d\u7f6e\u3002",
  building:
    "\u6b63\u5728\u6784\u5efa\u9ed8\u8ba4\u6587\u6863\u7684\u5411\u91cf\u7d22\u5f15\uff0c\u8bf7\u52ff\u5173\u95ed\u6b64\u7a97\u53e3\u3002",
  busyTitle: "\u521d\u59cb\u5316\u6b63\u5728\u8fdb\u884c",
  busyDescription:
    "\u7d22\u5f15\u6784\u5efa\u5b8c\u6210\u524d\uff0c\u8bbe\u7f6e\u7a97\u53e3\u4e0d\u80fd\u5173\u95ed\u6216\u7ee7\u7eed\u64cd\u4f5c\u3002",
  providerSaved: "\u95ee\u7b54\u6a21\u578b\u914d\u7f6e\u5df2\u4fdd\u5b58",
  embeddingSaved:
    "Embedding \u914d\u7f6e\u5df2\u4fdd\u5b58\u5e76\u5b8c\u6210\u521d\u59cb\u5316",
} as const

export function SettingsPanel({
  providerConfig,
  embeddingConfig,
  onSaveProvider,
  onSaveEmbedding,
  onEmbeddingBusyChange,
}: {
  providerConfig: ProviderConfigRead | null
  embeddingConfig: EmbeddingConfigRead | null
  onSaveProvider: (update: ProviderConfigUpdate) => Promise<unknown> | unknown
  onSaveEmbedding: (update: EmbeddingConfigUpdate) => Promise<unknown> | unknown
  onEmbeddingBusyChange: (busy: boolean) => void
}) {
  const [savedSection, setSavedSection] = useState<
    "provider" | "embedding" | null
  >(null)
  const [embeddingBusy, setEmbeddingBusy] = useState(false)

  function handleEmbeddingBusyChange(busy: boolean) {
    setEmbeddingBusy(busy)
    onEmbeddingBusyChange(busy)
  }

  async function handleProviderSave(update: ProviderConfigUpdate) {
    await onSaveProvider(update)
    setSavedSection("provider")
  }

  async function handleEmbeddingSave(update: EmbeddingConfigUpdate) {
    await onSaveEmbedding(update)
    setSavedSection("embedding")
  }

  return (
    <Spin spinning={embeddingBusy} description={copy.building}>
      <div className="settings-panel" aria-busy={embeddingBusy}>
        {embeddingBusy ? (
          <Alert
            showIcon
            type="warning"
            message={copy.busyTitle}
            description={copy.busyDescription}
          />
        ) : null}
        <Tabs
          defaultActiveKey="provider"
          items={[
            {
              key: "provider",
              label: copy.provider,
              disabled: embeddingBusy,
              children: (
                <Card size="small">
                  <Typography.Paragraph type="secondary">
                    {copy.providerDescription}
                  </Typography.Paragraph>
                  {savedSection === "provider" ? (
                    <Alert
                      type="success"
                      showIcon
                      title={copy.providerSaved}
                      style={{ marginBottom: 16 }}
                    />
                  ) : null}
                  <ProviderConfigForm
                    key={`${providerConfig?.provider_type ?? "provider"}-${providerConfig?.model ?? "new"}`}
                    initialConfig={providerConfig}
                    onSubmit={handleProviderSave}
                    disabled={embeddingBusy}
                  />
                </Card>
              ),
            },
            {
              key: "embedding",
              label: copy.embedding,
              disabled: embeddingBusy,
              children: (
                <Card size="small">
                  <Typography.Paragraph type="secondary">
                    {copy.embeddingDescription}
                  </Typography.Paragraph>
                  {savedSection === "embedding" ? (
                    <Alert
                      type="success"
                      showIcon
                      message={copy.embeddingSaved}
                      style={{ marginBottom: 16 }}
                    />
                  ) : null}
                  <EmbeddingConfigForm
                    key={`${embeddingConfig?.model ?? "embedding"}-${embeddingConfig?.base_url ?? "new"}-${embeddingConfig?.api_key_configured ?? false}-${embeddingConfig?.verified ?? false}`}
                    initialConfig={embeddingConfig}
                    onSubmit={handleEmbeddingSave}
                    onBusyChange={handleEmbeddingBusyChange}
                  />
                </Card>
              ),
            },
          ]}
        />
      </div>
    </Spin>
  )
}
