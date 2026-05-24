import { apiClient } from "./client";
import type { IdeContextPayload } from "./factory";

export interface FileTreeNode {
  id: string;
  name: string;
  type: "file" | "directory";
  path: string;
  children?: FileTreeNode[];
}

export async function listSandboxFiles(): Promise<FileTreeNode[]> {
  const { data } = await apiClient.get<{ tree: FileTreeNode[] }>(
    "/genesis/ide/files",
  );
  return data.tree;
}

export async function readSandboxFile(path: string): Promise<{
  path: string;
  content: string;
  size: number;
}> {
  const { data } = await apiClient.get<{
    path: string;
    content: string;
    size: number;
  }>("/genesis/ide/file", { params: { path } });
  return data;
}

export async function saveSandboxFile(
  path: string,
  content: string,
): Promise<{ path: string; size: number; saved: boolean }> {
  const { data } = await apiClient.post<{
    path: string;
    size: number;
    saved: boolean;
  }>("/genesis/ide/save", { path, content });
  return data;
}

export async function triggerIdeEvolution(
  requirement: string,
  options?: {
    switchToProduct?: boolean;
    asyncMode?: boolean;
    ideContext?: IdeContextPayload;
  },
): Promise<{ run_id?: string; status: string; message?: string }> {
  const { data } = await apiClient.post("/genesis/ide/evolve", {
    requirement,
    switch_to_product: options?.switchToProduct ?? false,
    async_mode: options?.asyncMode ?? true,
    ide_context: options?.ideContext ?? null,
  });
  return data;
}

export function buildIdeContextFromModels(models: Record<string, unknown>): IdeContextPayload {
  const active = String(models.ide_active_file ?? "").trim();
  const raw = models.ide_editor_content;
  const preview =
    typeof raw === "string" ? raw.slice(0, 2500) : raw ? JSON.stringify(raw).slice(0, 2500) : "";
  return {
    active_file: active || undefined,
    editor_content_preview: preview || undefined,
    shell_mode: "ide",
  };
}

export async function switchEngineShell(
  mode: "ide" | "product",
): Promise<{ mode: string; schemaVersion: number; message?: string }> {
  const { data } = await apiClient.post("/genesis/engine/shell", { mode });
  return data;
}

export async function getEngineShell(): Promise<{
  mode: string;
  schemaVersion: number;
}> {
  const { data } = await apiClient.get("/genesis/engine/shell");
  return data;
}
