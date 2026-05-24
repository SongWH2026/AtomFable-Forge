/** UI Schema 协议类型定义 — 由 Python 后端驱动前端拓扑 */

export type SemanticComponentType =
  | "SystemContainer"
  | "ActionButton"
  | "DataList"
  | "MonacoBox"
  | "FileTree"
  | "EvolutionConsole"
  | "LogStream"
  | "DiffView";

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export type SchemaEventName = "click" | "input" | "change" | "select" | "submit";

export interface EventBinding {
  action: string;
  endpoint?: string;
  method?: HttpMethod;
  payload?: Record<string, unknown>;
}

export interface UISchemaNode {
  id: string;
  type: SemanticComponentType;
  props?: Record<string, unknown>;
  children?: UISchemaNode[];
  events?: Partial<Record<SchemaEventName, EventBinding>>;
  modelKey?: string;
}

export interface UISchemaDocument {
  version: string;
  title?: string;
  models?: Record<string, unknown>;
  root: UISchemaNode;
  schemaVersion?: number;
  shellMode?: "ide" | "product";
}

export interface SchemaEventPayload {
  nodeId: string;
  type: SemanticComponentType;
  event: SchemaEventName;
  action: string;
  endpoint?: string;
  method?: HttpMethod;
  timestamp: string;
  payload?: Record<string, unknown>;
  modelKey?: string;
  modelValue?: unknown;
}

export interface SchemaEventResponse {
  ok: boolean;
  action: string;
  message?: string;
  data?: Record<string, unknown>;
}
