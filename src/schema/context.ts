import type { InjectionKey } from "vue";
import type { Reactive } from "vue";
import type { SchemaEventPayload, SchemaEventResponse } from "./types";

export interface SchemaContext {
  models: Reactive<Record<string, unknown>>;
  getModel: <T>(key: string, fallback: T) => T;
  setModel: (key: string, value: unknown) => void;
  emit: (event: SchemaEventPayload) => Promise<SchemaEventResponse>;
}

export const SCHEMA_CONTEXT_KEY: InjectionKey<SchemaContext> =
  Symbol("genesis-schema-context");

export function createSchemaContext(
  models: Reactive<Record<string, unknown>>,
  emitFn: (event: SchemaEventPayload) => Promise<SchemaEventResponse>,
): SchemaContext {
  return {
    models,
    getModel<T>(key: string, fallback: T): T {
      if (key in models) {
        return models[key] as T;
      }
      return fallback;
    },
    setModel(key: string, value: unknown): void {
      models[key] = value;
    },
    emit: emitFn,
  };
}
