"use client"

import {
  Alert,
  Badge,
  Button,
  Card,
  Layout,
  Modal,
  Space,
  Spin,
  Typography,
} from "antd"
import { useState } from "react"
import { ChatComposer } from "./chat-composer"
import { ChatThread } from "./chat-thread"
import { DocumentManagerModal } from "./document-manager-modal"
import { ErrorBlock } from "./feedback"
import { QALogDetail } from "./qa-log-detail"
import { SettingsPanel } from "./settings-panel"
import { useChatStream } from "../hooks/use-chat-stream"
import { useDocuments } from "../hooks/use-documents"
import type { EmbeddingState } from "../hooks/use-embedding-config"
import type { ProviderState } from "../hooks/use-provider-config"
import type { EmbeddingConfigUpdate, ProviderConfigUpdate } from "../types/api"

const text = {
  title: "\u6587\u6863\u95ee\u7b54\u7cfb\u7edf",
  documents: "\u6587\u6863\u7ba1\u7406",
  settings: "\u6a21\u578b\u8bbe\u7f6e",
  ready: "\u95ee\u7b54\u6a21\u578b\u5df2\u5c31\u7eea",
  pending: "\u95ee\u7b54\u6a21\u578b\u5f85\u914d\u7f6e",
  loading: "\u6b63\u5728\u8bfb\u53d6\u6a21\u578b\u914d\u7f6e",
} as const

export function ChatWorkspace({
  provider,
  embedding,
  onSaveProvider,
  onSaveEmbedding,
}: {
  provider: ProviderState
  embedding: EmbeddingState
  onSaveProvider: (update: ProviderConfigUpdate) => Promise<unknown> | unknown
  onSaveEmbedding: (update: EmbeddingConfigUpdate) => Promise<unknown> | unknown
}) {
  const [documentsOpen, setDocumentsOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [embeddingBusy, setEmbeddingBusy] = useState(false)
  const chat = useChatStream()
  const documents = useDocuments()
  const readyDocuments = documents.documents.filter(
    (document) => document.parse_status === "ready",
  )
  const readyDocumentIds = readyDocuments.map((document) => document.id)
  const hasReadyDocuments = readyDocumentIds.length > 0
  const retrievalEnabled = hasReadyDocuments && embedding.verified

  let composerStatus = provider.readinessReason
  if (provider.ready && hasReadyDocuments && !embedding.verified) {
    composerStatus =
      "\u6587\u6863\u5df2\u5b58\u5728\uff0c\u4f46\u5f53\u524d\u672a\u542f\u7528\u68c0\u7d22\uff1b\u8bf7\u9a8c\u8bc1 Embedding \u540e\u542f\u7528\u6587\u6863\u68c0\u7d22\u3002\u666e\u901a\u804a\u5929\u4ecd\u53ef\u4f7f\u7528\u3002"
  } else if (provider.ready && retrievalEnabled) {
    composerStatus = `\u95ee\u7b54\u6a21\u578b\u5df2\u5c31\u7eea\uff0c\u5c06\u4f18\u5148\u68c0\u7d22 ${readyDocuments.length} \u4efd\u53ef\u7528\u6587\u6863\u3002`
  } else if (provider.ready) {
    composerStatus =
      "\u5f53\u524d\u6ca1\u6709\u53ef\u7528\u6587\u6863\uff0c\u4ecd\u53ef\u76f4\u63a5\u63d0\u95ee\uff0c\u7531\u6a21\u578b\u6839\u636e\u5bf9\u8bdd\u56de\u7b54\u3002"
  }
  const documentStatusText = retrievalEnabled
    ? `${readyDocuments.length} \u4efd\u6587\u6863\u53ef\u68c0\u7d22`
    : hasReadyDocuments
      ? `${readyDocuments.length} \u4efd\u6587\u6863\u5df2\u5b58\u5728\uff0c\u68c0\u7d22\u5f85\u542f\u7528`
      : "\u5f53\u524d\u65e0\u53ef\u7528\u6587\u6863"

  async function handleEmbeddingSave(update: EmbeddingConfigUpdate) {
    await onSaveEmbedding(update)
    await documents.load()
  }

  return (
    <Layout className="chat-shell" style={{ minHeight: 0 }}>
      <Layout.Header className="chat-header">
        <div className="brand-block">
          <Typography.Title level={3} style={{ margin: 0 }}>
            {text.title}
          </Typography.Title>
          <Typography.Text type="secondary">
            Document Q&amp;A System
          </Typography.Text>
        </div>
        <Space wrap className="chat-header-meta">
          <Badge
            status={retrievalEnabled ? "success" : "default"}
            text={documentStatusText}
          />
          <Button type="primary" onClick={() => setDocumentsOpen(true)}>
            {text.documents}
          </Button>
          <Button onClick={() => setSettingsOpen(true)}>{text.settings}</Button>
        </Space>
      </Layout.Header>
      <Layout.Content
        className="chat-layout"
        style={{ height: "100%", minHeight: 0 }}
      >
        <Card
          className="conversation-main"
          style={{ height: "100%", minHeight: 0 }}
          styles={{
            body: {
              display: "grid",
              gap: 12,
              gridTemplateRows: "auto minmax(0, 1fr) auto",
              height: "100%",
              minHeight: 0,
              overflow: "hidden",
            },
          }}
        >
          <div className="conversation-bar">
            <Typography.Text strong>Chat</Typography.Text>
            <Badge
              status={provider.ready ? "success" : "warning"}
              text={provider.ready ? text.ready : text.pending}
            />
          </div>
          <ChatThread
            messages={chat.state.messages}
            streaming={chat.state.streaming}
            afterMessages={
              <>
                {chat.state.error ? (
                  <ErrorBlock message={chat.state.error} />
                ) : null}
                {chat.state.logId ? (
                  <QALogDetail
                    key={chat.state.logId}
                    logId={chat.state.logId}
                  />
                ) : null}
              </>
            }
          />
          <ChatComposer
            disabled={!provider.ready}
            streaming={chat.state.streaming}
            statusText={composerStatus}
            onSubmit={(question) =>
              chat.send(question, embedding.verified ? readyDocumentIds : [])
            }
          />
        </Card>
      </Layout.Content>
      <DocumentManagerModal
        open={documentsOpen}
        documents={documents.documents}
        loading={documents.loading}
        submitting={documents.submitting}
        deletingId={documents.deletingId}
        rebuilding={documents.rebuilding}
        rebuildResult={documents.rebuildResult}
        embeddingVerified={embedding.verified}
        error={documents.error}
        onClose={() => setDocumentsOpen(false)}
        onUpload={documents.upload}
        onDelete={documents.remove}
        onRebuildAll={documents.rebuildAll}
      />
      <Modal
        title={text.settings}
        open={settingsOpen}
        onCancel={() => {
          if (!embeddingBusy) setSettingsOpen(false)
        }}
        footer={null}
        width={680}
        styles={{ body: { maxHeight: "72dvh", overflowY: "auto" } }}
        closable={!embeddingBusy}
        mask={{ closable: !embeddingBusy }}
        keyboard={!embeddingBusy}
        destroyOnHidden={!embeddingBusy}
      >
        {provider.loading || embedding.loading ? (
          <Spin description={text.loading}>
            <div style={{ minHeight: 160 }} />
          </Spin>
        ) : null}
        {provider.error ? (
          <Alert type="error" showIcon title={provider.error} />
        ) : null}
        {embedding.error ? (
          <Alert type="error" showIcon title={embedding.error} />
        ) : null}
        {!provider.loading && !embedding.loading ? (
          <SettingsPanel
            providerConfig={provider.config}
            embeddingConfig={embedding.config}
            onSaveProvider={onSaveProvider}
            onSaveEmbedding={handleEmbeddingSave}
            onEmbeddingBusyChange={setEmbeddingBusy}
          />
        ) : null}
      </Modal>
    </Layout>
  )
}
