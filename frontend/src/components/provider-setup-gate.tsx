"use client";

import { ReactNode } from "react";
import { LoadingBlock } from "./feedback";
import type { ProviderState } from "../hooks/use-provider-config";

export function ProviderSetupGate({
  state,
  children,
}: {
  state: ProviderState;
  children: ReactNode;
}) {
  if (state.loading) {
    return (
      <main className="setup-screen">
        <LoadingBlock label="正在读取问答模型配置" />
      </main>
    );
  }

  return <>{children}</>;
}
