"use client";

import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
} from "react";
import Link from "next/link";
import {
  Clock,
  Download,
  ExternalLink,
  FileSpreadsheet,
  UploadCloud,
} from "lucide-react";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { DataTable, type ColumnDef } from "@/components/ui/DataTable";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { StatCard } from "@/components/ui/StatCard";
import { ApiClientError } from "@/lib/api/client";
import {
  fetchRequiredCsvColumns,
  fetchUploadResults,
  fetchUserUploads,
  uploadCsvWithProgress,
} from "@/lib/api/uploads";
import type {
  RiskCategory,
  RowValidationError,
  UploadPredictionResultItem,
  UploadResponse,
} from "@/types/api";

const RISK_BADGE: Record<RiskCategory, BadgeVariant> = {
  "Low Risk": "success",
  "Medium Risk": "warning",
  "High Risk": "danger",
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

const ERROR_COLUMNS: ColumnDef<RowValidationError>[] = [
  {
    key: "row",
    header: "Row #",
    render: (r) => <span className="font-mono text-xs">{r.row_number}</span>,
  },
  {
    key: "student",
    header: "Student Ref",
    render: (r) => r.student_reference ?? "—",
  },
  {
    key: "course",
    header: "Course Ref",
    render: (r) => r.course_reference ?? "—",
  },
  {
    key: "errors",
    header: "Validation Errors",
    render: (r) => (
      <span className="whitespace-normal text-rose-700">{r.errors.join(" ")}</span>
    ),
  },
];

const RESULT_COLUMNS: ColumnDef<UploadPredictionResultItem>[] = [
  {
    key: "student",
    header: "Student Ref",
    render: (r) => <span className="font-mono text-xs">{r.student_reference}</span>,
  },
  {
    key: "course",
    header: "Course",
    render: (r) => r.course_reference,
  },
  {
    key: "prob",
    header: "Probability",
    render: (r) => `${(r.predicted_probability * 100).toFixed(1)}%`,
  },
  {
    key: "risk",
    header: "Risk Category",
    render: (r) => (
      <Badge variant={RISK_BADGE[r.risk_category]}>{r.risk_category}</Badge>
    ),
  },
  {
    key: "factor",
    header: "Top SHAP Factor",
    render: (r) => {
      const top = r.top_contributing_factors[0];
      if (!top) return "—";
      const sign = top.shap_value >= 0 ? "+" : "";
      return `${top.display_name} (${sign}${top.shap_value.toFixed(3)})`;
    },
  },
  {
    key: "actions",
    header: "Details",
    render: (r) => (
      <Link
        href={`/predictions/${r.id}`}
        className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
      >
        SHAP
        <ExternalLink className="h-3 w-3" aria-hidden="true" />
      </Link>
    ),
  },
];

export default function UploadDatasetPage() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );
  const [uploadHistory, setUploadHistory] = useState<UploadResponse[]>([]);
  const [loadingResults, setLoadingResults] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [predictions, setPredictions] = useState<UploadPredictionResultItem[]>([]);

  useEffect(() => {
    let active = true;
    fetchUserUploads()
      .then((res) => {
        if (active) setUploadHistory(res.items);
      })
      .catch(() => {
        // Ignore initial history load errors in isolated/offline states
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSelectUpload = async (item: UploadResponse) => {
    setError(null);
    setUploadResult(item);
    setPredictions([]);
    const accepted = Number(item.processing_summary?.accepted_rows ?? 0);
    if (accepted <= 0) return;

    setLoadingResults(true);
    try {
      const res = await fetchUploadResults(item.id, 1, 50);
      setPredictions(res.items);
    } catch (err) {
      setError({
        message:
          err instanceof ApiClientError
            ? err.message
            : "Failed to load results for selected CSV.",
        code: err instanceof ApiClientError ? err.errorCode : undefined,
      });
    } finally {
      setLoadingResults(false);
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    setSelectedFile(file);
    setError(null);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0] ?? null;
    if (file) {
      setSelectedFile(file);
      setError(null);
    }
  };

  const handleDownloadTemplate = async () => {
    setError(null);
    try {
      const { required_columns } = await fetchRequiredCsvColumns();
      const csvContent = `${required_columns.join(",")}\n`;
      const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "student_dropout_template.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError({
        message:
          err instanceof ApiClientError
            ? err.message
            : "Sign in first to download the CSV column template.",
        code: err instanceof ApiClientError ? err.errorCode : undefined,
      });
    }
  };

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedFile) return;

    setUploading(true);
    setProgress(0);
    setError(null);
    setUploadResult(null);
    setPredictions([]);

    try {
      const uploaded = await uploadCsvWithProgress(selectedFile, setProgress);
      setUploadResult(uploaded);
      setUploadHistory((prev) => [
        uploaded,
        ...prev.filter((item) => item.id !== uploaded.id),
      ]);

      if (uploaded.processing_summary.accepted_rows > 0) {
        const res = await fetchUploadResults(uploaded.id, 1, 50);
        setPredictions(res.items);
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError({ message: err.message, code: err.errorCode });
      } else {
        setError({ message: "Failed to upload and process CSV file." });
      }
    } finally {
      setUploading(false);
    }
  };

  const summary = uploadResult?.processing_summary;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Upload Student-Course CSV Batch</CardTitle>
            <CardDescription>
              Validate student-course feature records and generate withdrawal risk
              scores with SHAP explanations.
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void handleDownloadTemplate()}
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            CSV Header Template
          </Button>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleUpload(e)} className="space-y-4">
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center transition-colors hover:border-indigo-400 hover:bg-indigo-50/30"
            >
              <UploadCloud
                className="h-9 w-9 text-indigo-600"
                aria-hidden="true"
              />
              <p className="mt-3 text-sm font-medium text-slate-900">
                Click to select a CSV file or drag and drop here
              </p>
              <p className="mt-1 text-xs text-slate-500">
                UTF-8 encoded .csv up to 10 MB
              </p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                onChange={handleFileChange}
                className="sr-only"
                aria-label="Select CSV dataset file"
              />
            </div>

            {selectedFile ? (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm">
                <div className="flex items-center gap-3">
                  <FileSpreadsheet
                    className="h-5 w-5 text-indigo-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-medium text-slate-900">
                      {selectedFile.name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatBytes(selectedFile.size)}
                    </p>
                  </div>
                </div>
                <Button type="submit" isLoading={uploading}>
                  Upload & Run Predictions
                </Button>
              </div>
            ) : null}

            {uploading ? (
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs font-medium text-slate-600">
                  <span>
                    {progress < 100
                      ? "Uploading CSV..."
                      : "Running ML inference & SHAP explanations..."}
                  </span>
                  <span>{progress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full bg-indigo-600 transition-all duration-200"
                    style={{ width: `${progress}%` }}
                  />
                </div>
              </div>
            ) : null}

            {error ? (
              <ErrorAlert
                title="Upload processing failed"
                message={error.message}
                errorCode={error.code}
              />
            ) : null}
          </form>
        </CardContent>
      </Card>

      {uploadHistory.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>My Uploaded Datasets ({uploadHistory.length})</CardTitle>
            <CardDescription>
              Click any uploaded CSV file below to inspect its separate
              predictions and SHAP results.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {uploadHistory.map((item) => {
                const isSelected = uploadResult?.id === item.id;
                const s = item.processing_summary ?? {};
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => void handleSelectUpload(item)}
                    className={`flex flex-col justify-between rounded-xl border p-4 text-left transition-all ${
                      isSelected
                        ? "border-indigo-600 bg-indigo-50/50 ring-2 ring-indigo-600/20"
                        : "border-slate-200 bg-white hover:border-indigo-300 hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2">
                        <FileSpreadsheet
                          className="h-4 w-4 shrink-0 text-indigo-600"
                          aria-hidden="true"
                        />
                        <span className="truncate text-sm font-semibold text-slate-900">
                          {item.original_filename}
                        </span>
                      </div>
                      <Badge
                        variant={
                          item.validation_status === "valid"
                            ? "success"
                            : "danger"
                        }
                      >
                        {item.validation_status}
                      </Badge>
                    </div>
                    <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
                      <span>
                        {Number(s.accepted_rows ?? 0)} rows •{" "}
                        {Number(s.high_risk_count ?? 0)} High
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        {new Date(item.upload_timestamp).toLocaleDateString()}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {uploadResult && summary ? (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">
              Processing Summary
            </h2>
            <Badge
              variant={
                uploadResult.validation_status === "valid" ? "success" : "danger"
              }
            >
              Status: {uploadResult.validation_status}
            </Badge>
          </div>

          {summary.missing_columns.length > 0 ? (
            <ErrorAlert
              title="Missing required CSV columns"
              message={`Add these columns and re-upload: ${summary.missing_columns.join(", ")}`}
              errorCode="MISSING_COLUMNS"
            />
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard title="Total Rows" value={summary.total_rows} />
            <StatCard
              title="Accepted Rows"
              value={summary.accepted_rows}
              subtitle={`${summary.high_risk_count} High / ${summary.medium_risk_count} Med / ${summary.low_risk_count} Low`}
            />
            <StatCard title="Rejected Rows" value={summary.rejected_rows} />
            <StatCard
              title="File"
              value={uploadResult.original_filename}
              subtitle={`Upload ID: ${uploadResult.id}`}
            />
          </div>

          {summary.row_errors.length > 0 ? (
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Rejected Row Validation Errors
              </h3>
              <DataTable
                columns={ERROR_COLUMNS}
                data={summary.row_errors}
                rowKey={(r) => `${r.row_number}-${r.student_reference ?? "none"}`}
              />
            </div>
          ) : null}

          {loadingResults ? (
            <p className="text-sm text-slate-500">
              Loading predictions for {uploadResult.original_filename}...
            </p>
          ) : predictions.length > 0 ? (
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Batch Prediction & SHAP Results — {uploadResult.original_filename}
              </h3>
              <DataTable
                columns={RESULT_COLUMNS}
                data={predictions}
                rowKey={(r) => r.id}
              />
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
