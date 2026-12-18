import { apiRequest } from "@/lib/api/client";
import type { DashboardSummaryResponse } from "@/types/api";

export interface DashboardFilters {
  courseReference?: string;
  uploadId?: string;
  startDate?: string;
  endDate?: string;
}

export async function fetchDashboardSummary(
  filters: DashboardFilters = {}
): Promise<DashboardSummaryResponse> {
  const params = new URLSearchParams();
  if (filters.courseReference) {
    params.set("course_reference", filters.courseReference);
  }
  if (filters.uploadId) {
    params.set("upload_id", filters.uploadId);
  }
  if (filters.startDate) {
    params.set("start_date", filters.startDate);
  }
  if (filters.endDate) {
    params.set("end_date", filters.endDate);
  }

  const query = params.toString();
  return apiRequest<DashboardSummaryResponse>(
    `/dashboard/summary${query ? `?${query}` : ""}`,
    { method: "GET" }
  );
}
