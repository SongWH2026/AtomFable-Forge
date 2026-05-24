import { apiClient } from "./client";
import type {
  SchemaEventPayload,
  SchemaEventResponse,
  UISchemaDocument,
} from "../schema/types";

export async function fetchUISchema(): Promise<UISchemaDocument> {
  const { data } = await apiClient.get<UISchemaDocument>("/genesis/ui/schema");
  return data;
}

export async function dispatchUIEvent(
  event: SchemaEventPayload,
): Promise<SchemaEventResponse> {
  const { data } = await apiClient.post<SchemaEventResponse>(
    "/genesis/ui/event",
    event,
  );
  return data;
}
