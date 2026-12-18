import { ApiClientError, apiRequest, getApiBaseUrl } from "@/lib/api/client";
import type {
  ApiErrorResponse,
  UploadListResponse,
  UploadResponse,
  UploadResultsResponse,
} from "@/types/api";

export function uploadCsvWithProgress(
  file: File,
  onProgress: (percent: number) => void
): Promise<UploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${getApiBaseUrl()}/api/v1/uploads`);
    xhr.withCredentials = true;

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        const pct = Math.round((event.loaded / event.total) * 100);
        onProgress(pct);
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as UploadResponse);
        } catch {
          reject(
            new ApiClientError("Invalid JSON response from upload endpoint.", xhr.status)
          );
        }
        return;
      }

      let parsed: Partial<ApiErrorResponse> | null = null;
      try {
        parsed = JSON.parse(xhr.responseText) as Partial<ApiErrorResponse>;
      } catch {
        parsed = null;
      }
      reject(
        new ApiClientError(
          parsed?.message || `Upload failed with status ${xhr.status}.`,
          xhr.status,
          parsed?.error_code || `HTTP_${xhr.status}`,
          parsed?.details
        )
      );
    };

    xhr.onerror = () => {
      reject(
        new ApiClientError(
          "Network error occurred while uploading CSV file.",
          0,
          "NETWORK_ERROR"
        )
      );
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

export async function fetchUploadMetadata(
  uploadId: string
): Promise<UploadResponse> {
  return apiRequest<UploadResponse>(
    `/uploads/${encodeURIComponent(uploadId)}`,
    { method: "GET" }
  );
}

export async function fetchUploadResults(
  uploadId: string,
  page: number = 1,
  pageSize: number = 20
): Promise<UploadResultsResponse> {
  return apiRequest<UploadResultsResponse>(
    `/uploads/${encodeURIComponent(uploadId)}/results?page=${page}&page_size=${pageSize}`,
    { method: "GET" }
  );
}

export async function fetchUserUploads(
  limit: number = 50
): Promise<UploadListResponse> {
  return apiRequest<UploadListResponse>(`/uploads?limit=${limit}`, {
    method: "GET",
  });
}

export async function fetchRequiredCsvColumns(): Promise<{
  required_columns: string[];
}> {
  return apiRequest<{ required_columns: string[] }>("/uploads/template/columns", {
    method: "GET",
  });
}
