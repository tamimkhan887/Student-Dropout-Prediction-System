import { apiRequest } from "@/lib/api/client";
import type {
  PredictionDetailResponse,
  PredictionHistoryResponse,
} from "@/types/api";

export interface PredictionHistoryFilters {
  page?: number;
  pageSize?: number;
  studentReference?: string;
  riskCategory?: string;
  courseReference?: string;
  uploadId?: string;
  sortBy?: "timestamp" | "probability";
  sortOrder?: "asc" | "desc";
  startDate?: string;
  endDate?: string;
}

export async function fetchPredictionHistory(
  filters: PredictionHistoryFilters = {}
): Promise<PredictionHistoryResponse> {
  const params = new URLSearchParams();
  params.set("page", String(filters.page ?? 1));
  params.set("page_size", String(filters.pageSize ?? 15));
  if (filters.studentReference) {
    params.set("student_reference", filters.studentReference);
  }
  if (filters.riskCategory) {
    params.set("risk_category", filters.riskCategory);
  }
  if (filters.courseReference) {
    params.set("course_reference", filters.courseReference);
  }
  if (filters.uploadId) {
    params.set("upload_id", filters.uploadId);
  }
  if (filters.sortBy) {
    params.set("sort_by", filters.sortBy);
  }
  if (filters.sortOrder) {
    params.set("sort_order", filters.sortOrder);
  }
  if (filters.startDate) {
    params.set("start_date", filters.startDate);
  }
  if (filters.endDate) {
    params.set("end_date", filters.endDate);
  }

  return apiRequest<PredictionHistoryResponse>(
    `/predictions?${params.toString()}`,
    { method: "GET" }
  );
}

export async function fetchPredictionDetail(
  predictionId: string
): Promise<PredictionDetailResponse> {
  return apiRequest<PredictionDetailResponse>(
    `/predictions/${encodeURIComponent(predictionId)}`,
    { method: "GET" }
  );
}
