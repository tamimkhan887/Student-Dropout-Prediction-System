"use client";

import {
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
} from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Table2,
  UploadCloud,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { StatCard } from "@/components/ui/StatCard";
import { ApiClientError } from "@/lib/api/client";
import {
  fetchRequiredCsvColumns,
  uploadCsvWithProgress,
} from "@/lib/api/uploads";
import type { UploadResponse } from "@/types/api";

const MAX_FILE_BYTES = 10 * 1024 * 1024;

interface CsvPreview {
  headers: string[];
  rows: string[][];
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function parseCsvPreview(text: string): CsvPreview | null {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (lines.length === 0) return null;
  const splitRow = (line: string) =>
    line.split(",").map((cell) => cell.trim().replace(/^"|"$/g, ""));
  const headers = splitRow(lines[0]);
  const rows = lines.slice(1, 6).map(splitRow);
  return { headers, rows };
}

export function CsvUploadWorkflow() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<CsvPreview | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);

  const inspectSelectedFile = async (file: File | null) => {
    setError(null);
    setUploadResult(null);
    setPreview(null);

    if (!file) {
      setSelectedFile(null);
      return;
    }

    if (!file.name.toLowerCase().endsWith(".csv")) {
      setSelectedFile(null);
      setError({
        message: "Only UTF-8 encoded .csv files are supported.",
        code: "INVALID_FILE_TYPE",
      });
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setSelectedFile(null);
      setError({
        message: "CSV file exceeds the 10 MB size limit.",
        code: "FILE_TOO_LARGE",
      });
      return;
    }

    setSelectedFile(file);
    try {
      const sampleText = await file.slice(0, 65536).text();
      setPreview(parseCsvPreview(sampleText));
    } catch {
      setPreview(null);
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    void inspectSelectedFile(e.target.files?.[0] ?? null);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    void inspectSelectedFile(e.dataTransfer.files?.[0] ?? null);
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
            : "Unable to download CSV column template.",
        code: err instanceof ApiClientError ? err.errorCode : undefined,
      });
    }
  };

  const handleConfirmUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedFile) return;

    setUploading(true);
    setProgress(0);
    setError(null);
    setUploadResult(null);

    try {
      const uploaded = await uploadCsvWithProgress(selectedFile, setProgress);
      setUploadResult(uploaded);
    } catch (err) {
      setError({
        message:
          err instanceof ApiClientError
            ? err.message
            : "Failed to upload and process CSV file.",
        code: err instanceof ApiClientError ? err.errorCode : undefined,
      });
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
            <CardTitle>Upload New Student Dataset</CardTitle>
            <CardDescription>
              Select a CSV file, preview columns and sample rows, and run
              batch dropout risk predictions.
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
          <form
            onSubmit={(e) => void handleConfirmUpload(e)}
            className="space-y-5"
          >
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
                Drag and drop your CSV file here, or click to browse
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
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm">
                <div className="flex items-center gap-3">
                  <FileSpreadsheet
                    className="h-5 w-5 text-indigo-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-semibold text-slate-900">
                      {selectedFile.name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatBytes(selectedFile.size)}
                      {preview
                        ? ` • ${preview.headers.length} columns detected`
                        : ""}
                    </p>
                  </div>
                </div>
                <Button type="submit" isLoading={uploading}>
                  Confirm & Upload Dataset
                </Button>
              </div>
            ) : null}

            {preview && preview.headers.length > 0 ? (
              <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <div className="flex items-center justify-between">
                  <h3 className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-600">
                    <Table2 className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                    Dataset Preview (First {preview.rows.length} Sample Rows)
                  </h3>
                  <Badge variant="neutral">
                    {preview.headers.length} Columns
                  </Badge>
                </div>

                <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                  <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                    <thead className="bg-slate-50">
                      <tr>
                        {preview.headers.slice(0, 8).map((col) => (
                          <th
                            key={col}
                            className="whitespace-nowrap px-3 py-2 font-semibold text-slate-700"
                          >
                            {col}
                          </th>
                        ))}
                        {preview.headers.length > 8 ? (
                          <th className="px-3 py-2 font-medium text-slate-400">
                            +{preview.headers.length - 8} more
                          </th>
                        ) : null}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {preview.rows.map((row, idx) => (
                        <tr key={idx}>
                          {preview.headers.slice(0, 8).map((col, cIdx) => (
                            <td
                              key={`${idx}-${col}`}
                              className="whitespace-nowrap px-3 py-2 text-slate-600"
                            >
                              {row[cIdx] ?? "—"}
                            </td>
                          ))}
                          {preview.headers.length > 8 ? (
                            <td className="px-3 py-2 text-slate-400">…</td>
                          ) : null}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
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

      {uploadResult && summary ? (
        <Card className="border-emerald-200 bg-emerald-50/40">
          <CardContent className="space-y-4 py-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <CheckCircle2
                  className="h-5 w-5 text-emerald-600"
                  aria-hidden="true"
                />
                <div>
                  <p className="text-sm font-semibold text-slate-900">
                    {uploadResult.original_filename} processed
                  </p>
                  <p className="text-xs text-slate-600">
                    Status: {uploadResult.validation_status}
                  </p>
                </div>
              </div>
              {Number(summary.accepted_rows ?? 0) > 0 ? (
                <Link
                  href={`/dashboard/datasets/${encodeURIComponent(uploadResult.id)}`}
                >
                  <Button size="sm">
                    Open Dataset Dashboard
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </Link>
              ) : null}
            </div>

            {Array.isArray(summary.missing_columns) &&
            summary.missing_columns.length > 0 ? (
              <ErrorAlert
                title="Missing required CSV columns"
                message={`Add these columns and re-upload: ${summary.missing_columns.join(", ")}`}
                errorCode="MISSING_COLUMNS"
              />
            ) : (
              <div className="grid gap-3 sm:grid-cols-3">
                <StatCard title="Total Rows" value={Number(summary.total_rows ?? 0)} />
                <StatCard
                  title="Accepted Students"
                  value={Number(summary.accepted_rows ?? 0)}
                />
                <StatCard
                  title="Rejected Rows"
                  value={Number(summary.rejected_rows ?? 0)}
                />
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
