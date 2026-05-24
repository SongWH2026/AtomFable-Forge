import { apiClient } from "./client";
import { fetchUISchema } from "./ui";

export interface LLMConfigPublic {
  provider: string;
  api_key: string;
  model: string;
  base_url: string;
  temperature: number;
  configured: boolean;
}

export interface IdeContextPayload {
  active_file?: string;
  editor_content_preview?: string;
  shell_mode?: string;
}

export interface FactoryRunResponse {
  run_id: string;
  status: string;
  message?: string;
}

export interface RunDiffResponse {
  pre_snapshot_id?: string;
  post_snapshot_id?: string;
  module_diff: string;
  ui_schema_diff: string;
  has_module_change: boolean;
  has_ui_change: boolean;
}

export interface PipelineRun {
  run_id: string;
  user_requirement: string;
  status: string;
  executive_summary?: string;
  module_id?: string;
  schema_version?: number;
  last_error?: string;
  logs?: Array<{
    timestamp: string;
    phase: string;
    message: string;
    detail?: Record<string, unknown>;
  }>;
}

export async function getFactoryConfig(): Promise<LLMConfigPublic> {
  const { data } = await apiClient.get<LLMConfigPublic>("/genesis/factory/config");
  return data;
}

export async function setFactoryConfig(payload: {
  provider: string;
  api_key?: string;
  model?: string;
  base_url?: string;
  temperature?: number;
}): Promise<LLMConfigPublic> {
  const { data } = await apiClient.post<LLMConfigPublic>(
    "/genesis/factory/config",
    payload,
  );
  return data;
}

export async function startFactoryRun(
  requirement: string,
  asyncMode = true,
  ideContext?: IdeContextPayload,
): Promise<FactoryRunResponse | PipelineRun> {
  const { data } = await apiClient.post<FactoryRunResponse | PipelineRun>(
    "/genesis/factory/run",
    {
      requirement,
      async_mode: asyncMode,
      ide_context: ideContext ?? null,
    },
  );
  return data;
}

export async function fetchRunDiff(runId: string): Promise<RunDiffResponse> {
  const { data } = await apiClient.get<RunDiffResponse>(
    `/genesis/factory/runs/${runId}/diff`,
  );
  return data;
}

export async function getFactoryRun(runId: string): Promise<PipelineRun> {
  const { data } = await apiClient.get<PipelineRun>(
    `/genesis/factory/runs/${runId}`,
  );
  return data;
}

export async function getSchemaVersion(): Promise<number> {
  const { data } = await apiClient.get<{ schemaVersion: number }>(
    "/genesis/ui/schema/version",
  );
  return data.schemaVersion;
}

export async function pollRunUntilDone(
  runId: string,
  onTick?: (run: PipelineRun) => void,
  intervalMs = 2000,
  timeoutMs = 300000,
): Promise<PipelineRun> {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    const run = await getFactoryRun(runId);
    onTick?.(run);
    if (run.status === "completed" || run.status === "failed") {
      return run;
    }
    await new Promise((r) => setTimeout(r, intervalMs));
  }
  throw new Error("流水线轮询超时");
}

export async function reloadSchemaIfChanged(
  knownVersion: number,
): Promise<{ changed: boolean; version: number; schema?: Awaited<ReturnType<typeof fetchUISchema>> }> {
  const version = await getSchemaVersion();
  if (version <= knownVersion) {
    return { changed: false, version };
  }
  const schema = await fetchUISchema();
  return { changed: true, version, schema };
}
