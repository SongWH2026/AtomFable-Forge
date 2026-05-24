import axios from "axios";

/** Fixed port for the embedded FastAPI sidecar (must match Rust spawn). */
export const PYTHON_API_PORT = 18765;
export const PYTHON_API_BASE = `http://127.0.0.1:${PYTHON_API_PORT}`;

export const apiClient = axios.create({
  baseURL: PYTHON_API_BASE,
  timeout: 10_000,
  headers: { "Content-Type": "application/json" },
});

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}
