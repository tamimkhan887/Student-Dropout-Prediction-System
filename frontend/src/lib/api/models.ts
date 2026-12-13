import { apiRequest } from "@/lib/api/client";
import type { ModelEvaluationSummaryResponse } from "@/types/api";

export async function fetchModelEvaluation(): Promise<ModelEvaluationSummaryResponse> {
  return apiRequest<ModelEvaluationSummaryResponse>("/models/evaluation", {
    method: "GET",
  });
}
