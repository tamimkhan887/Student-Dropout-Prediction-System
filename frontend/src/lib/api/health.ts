import { apiRequest } from "@/lib/api/client";
import type { HealthResponse } from "@/types/api";

export async function fetchHealthStatus(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", { method: "GET" });
}
