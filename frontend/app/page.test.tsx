import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Home from "./page";
import { getProviderConfig, updateProviderConfig } from "../src/api/config";
import { streamQuestion } from "../src/api/chat";
import {
  deleteDocument,
  listDocuments,
  uploadDocument,
} from "../src/api/documents";

vi.mock("../src/api/config", () => ({
  getProviderConfig: vi.fn(),
  updateProviderConfig: vi.fn(),
}));

vi.mock("../src/api/documents", () => ({
  deleteDocument: vi.fn(),
  listDocuments: vi.fn(),
  uploadDocument: vi.fn(),
}));

vi.mock("../src/api/chat", () => ({
  streamQuestion: vi.fn(),
}));

const getProviderConfigMock = vi.mocked(getProviderConfig);
const updateProviderConfigMock = vi.mocked(updateProviderConfig);
const streamQuestionMock = vi.mocked(streamQuestion);
const listDocumentsMock = vi.mocked(listDocuments);
const uploadDocumentMock = vi.mocked(uploadDocument);
const deleteDocumentMock = vi.mocked(deleteDocument);

describe("Home chat workspace", () => {
  beforeEach(() => {
    window.sessionStorage.setItem("provider-config-confirmed", "true");
    getProviderConfigMock.mockResolvedValue({
      provider_type: "fake",
      model: "fake-model",
      base_url: null,
      extra: {},
      api_key_configured: true,
    });
    updateProviderConfigMock.mockResolvedValue({
      provider_type: "fake",
      model: "fake-model",
      base_url: null,
      extra: {},
      api_key_configured: true,
    });
    listDocumentsMock.mockResolvedValue({
      items: [
        {
          id: "doc1",
          filename: "guide.md",
          format: "markdown",
          size_bytes: 2048,
          parse_status: "ready",
          created_at: "2026-07-09T00:00:00Z",
        },
        {
          id: "doc-pending",
          filename: "draft.md",
          format: "markdown",
          size_bytes: 1024,
          parse_status: "parsing",
          created_at: "2026-07-09T01:00:00Z",
        },
      ],
    });
    streamQuestionMock.mockImplementation(async (_request, onEvent) => {
      onEvent({
        event: "done",
        data: { session_id: "session-1", log_id: "log-1" },
      });
    });
    uploadDocumentMock.mockResolvedValue({
      id: "doc2",
      filename: "new.md",
      format: "markdown",
      size_bytes: 32,
      parse_status: "ready",
      created_at: "2026-07-10T00:00:00Z",
    });
    deleteDocumentMock.mockResolvedValue({ status: "deleted" });
  });

  it("opens document modal and uploads a selected document", async () => {
    const user = userEvent.setup();

    render(<Home />);

    await user.click(await screen.findByRole("button", { name: "上传文档" }));

    const dialog = screen.getByRole("dialog", { name: "文档管理" });
    expect(within(dialog).getByText("guide.md")).toBeInTheDocument();

    const file = new File(["hello"], "new.md", { type: "text/markdown" });
    await user.upload(within(dialog).getByLabelText("选择文档"), file);
    await user.click(within(dialog).getByRole("button", { name: "上传文档" }));

    await waitFor(() => {
      expect(uploadDocumentMock).toHaveBeenCalledWith(file);
    });
    expect(listDocumentsMock).toHaveBeenCalledTimes(2);
  });

  it("sends ready document ids with chat questions", async () => {
    const user = userEvent.setup();

    render(<Home />);

    const composer = await screen.findByLabelText("问题");
    await waitFor(() => {
      expect(composer).toBeEnabled();
    });
    await user.type(composer, "这份文档讲了什么?");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() => {
      expect(streamQuestionMock).toHaveBeenCalledWith(
        expect.objectContaining({
          question: "这份文档讲了什么?",
          document_ids: ["doc1"],
        }),
        expect.any(Function),
      );
    });
  });
});
