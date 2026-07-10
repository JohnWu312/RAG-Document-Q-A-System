"use client"

import { useState } from "react"
import { ChatComposer } from "./chat-composer"
import { ChatThread } from "./chat-thread"
import { DocumentManagerModal } from "./document-manager-modal"
import { ErrorBlock, LoadingBlock } from "./feedback"
import { Modal } from "./modal"
import { SettingsPanel } from "./settings-panel"
import { useChatStream } from "../hooks/use-chat-stream"
import { useDocuments } from "../hooks/use-documents"
import type { ProviderState } from "../hooks/use-provider-config"
import type { ProviderConfigUpdate } from "../types/api"

export function ChatWorkspace({
  provider,
  onSaveProvider,
}: {
  provider: ProviderState
  onSaveProvider: (update: ProviderConfigUpdate) => Promise<unknown> | unknown
}) {
  const [documentsOpen, setDocumentsOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const chat = useChatStream()
  const documents = useDocuments()

  const readyDocuments = documents.documents.filter(
    (document) => document.parse_status === "ready",
  )
  const readyDocumentIds = readyDocuments.map((document) => document.id)
  const hasReadyDocuments = readyDocumentIds.length > 0
  const composerDisabled = provider.setupRequired || !hasReadyDocuments
  const composerStatus = provider.setupRequired
    ? "请先完成模型配置"
    : !hasReadyDocuments
      ? "请先上传并等待文档解析完成"
      : "基于已解析文档生成回答"
  const documentStatusText = hasReadyDocuments
    ? `${readyDocuments.length} 份文档可问答`
    : "尚无文档"

  return (
    <main className="chat-shell">
      <header className="chat-header">
        <div className="brand-block">
          <div>
            <p className="eyebrow">Document Q&A System</p>
            <h1>文档问答系统</h1>
          </div>
        </div>

        <div className="chat-header-meta">
          <span className="quiet-pill">{documentStatusText}</span>
          <button
            className="tool-button tool-button-primary"
            onClick={() => setDocumentsOpen(true)}
            type="button"
          >
            上传文档
          </button>
          <button
            className="tool-button"
            onClick={() => setSettingsOpen(true)}
            type="button"
          >
            模型设置
          </button>
        </div>
      </header>

      <section className="chat-layout" aria-label="文档问答">
        <section className="conversation-main" aria-label="聊天区">
          <div className="conversation-bar">
            <div>
              <p className="panel-label">Chat</p>
              {/* <h2>围绕文档提问</h2> */}
            </div>
            <span className="quiet-pill">
              {provider.setupRequired ? "待配置模型" : "模型已就绪"}
            </span>
          </div>

          <ChatThread
            messages={chat.state.messages}
            streaming={chat.state.streaming}
          />
          {chat.state.error ? <ErrorBlock message={chat.state.error} /> : null}
          <ChatComposer
            disabled={composerDisabled}
            streaming={chat.state.streaming}
            statusText={composerStatus}
            onSubmit={(question) => chat.send(question, readyDocumentIds)}
          />
        </section>
      </section>

      <DocumentManagerModal
        open={documentsOpen}
        documents={documents.documents}
        loading={documents.loading}
        submitting={documents.submitting}
        deletingId={documents.deletingId}
        error={documents.error}
        onClose={() => setDocumentsOpen(false)}
        onUpload={documents.upload}
        onDelete={documents.remove}
      />

      <Modal
        title="模型设置"
        description="配置模型厂商、模型名称和 API key。API key 只提交给后端。"
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
      >
        {provider.loading ? <LoadingBlock label="正在读取模型配置" /> : null}
        {provider.error ? <ErrorBlock message={provider.error} /> : null}
        <SettingsPanel config={provider.config} onSave={onSaveProvider} />
      </Modal>
    </main>
  )
}
