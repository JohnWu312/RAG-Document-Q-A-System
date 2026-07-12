"use client";

import { useCallback, useEffect, useState } from "react";
import {
  deleteDocument,
  listDocuments,
  rebuildAllDocuments,
  uploadDocument,
} from "../api/documents";
import type { DocumentRead, DocumentRebuildAllResponse } from "../types/api";

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [rebuilding, setRebuilding] = useState(false);
  const [rebuildResult, setRebuildResult] =
    useState<DocumentRebuildAllResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await listDocuments();
      setDocuments(response.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取文档列表失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    void listDocuments()
      .then((response) => {
        if (active) {
          setDocuments(response.items);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof Error ? err.message : "读取文档列表失败");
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

  const upload = useCallback(
    async (file: File) => {
      setSubmitting(true);
      setError(null);

      try {
        await uploadDocument(file);
        await load();
      } catch (err) {
        const message = err instanceof Error ? err.message : "上传文档失败";
        setError(message);
        throw new Error(message);
      } finally {
        setSubmitting(false);
      }
    },
    [load],
  );

  const remove = useCallback(async (documentId: string) => {
    setDeletingId(documentId);
    setError(null);

    try {
      await deleteDocument(documentId);
      setDocuments((current) =>
        current.filter((document) => document.id !== documentId),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "删除文档失败");
    } finally {
      setDeletingId(null);
    }
  }, []);

  const rebuildAll = useCallback(async () => {
    setRebuilding(true);
    setRebuildResult(null);
    setError(null);

    try {
      const result = await rebuildAllDocuments();
      setRebuildResult(result);
      return result;
    } catch (err) {
      const message = err instanceof Error ? err.message : "重建文档索引失败";
      setError(message);
    } finally {
      setRebuilding(false);
    }
  }, []);

  return {
    documents,
    loading,
    submitting,
    deletingId,
    rebuilding,
    rebuildResult,
    error,
    load,
    upload,
    remove,
    rebuildAll,
  };
}
