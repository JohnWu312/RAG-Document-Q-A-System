"use client";

import { useCallback, useEffect, useState } from "react";
import {
  deleteDocument,
  listDocuments,
  uploadDocument,
} from "../api/documents";
import type { DocumentRead } from "../types/api";

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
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

    async function loadInitial() {
      try {
        const response = await listDocuments();

        if (active) {
          setDocuments(response.items);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "读取文档列表失败");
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

  return {
    documents,
    loading,
    submitting,
    deletingId,
    error,
    load,
    upload,
    remove,
  };
}
