import type { ReactNode } from "react";
import { DatasetWorkspaceShell } from "@/components/datasets/DatasetWorkspaceShell";

export default function DatasetWorkspaceLayout({
  children,
}: {
  children: ReactNode;
}) {
  return <DatasetWorkspaceShell>{children}</DatasetWorkspaceShell>;
}
