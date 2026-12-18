"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Calendar,
  Columns3,
  FileSpreadsheet,
  FolderOpen,
  Plus,
  UploadCloud,
  Users,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { LoadingState } from "@/components/ui/LoadingState";
import { ApiClientError } from "@/lib/api/client";
import { fetchUserUploads } from "@/lib/api/uploads";
import type { UploadResponse } from "@/types/api";

const MODEL_FEATURE_COUNT = 33;

export default function HomeDatasetLibraryPage() {
  const router = useRouter();
  const [uploads, setUploads] = useState<UploadResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );

  useEffect(() => {
    let active = true;
    fetchUserUploads(100)
      .then((res) => {
        if (active) {
          setUploads(res.items);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError({
            message:
              err instanceof ApiClientError
                ? err.message
                : "Unable to load your dataset library.",
            code: err instanceof ApiClientError ? err.errorCode : undefined,
          });
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <LoadingState message="Loading your dataset library..." />;
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Dataset Library
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage your uploaded student cohorts and open individual dataset
            analytics, predictions, and SHAP explanations.
          </p>
        </div>
        <Link href="/upload">
          <Button className="rounded-xl shadow-xs">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Upload Dataset
          </Button>
        </Link>
      </div>

      {error ? (
        <ErrorAlert
          title="Failed to load datasets"
          message={error.message}
          errorCode={error.code}
        />
      ) : null}

      {uploads.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center shadow-xs sm:p-14">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
            <FolderOpen className="h-8 w-8" aria-hidden="true" />
          </div>
          <h2 className="mt-5 text-xl font-semibold text-slate-900">
            No datasets yet
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-slate-500">
            Upload your first student dataset to start predicting student
            dropout risks.
          </p>
          <div className="mt-6 flex justify-center">
            <Link href="/upload">
              <Button size="lg" className="rounded-xl">
                <UploadCloud className="h-4 w-4" aria-hidden="true" />
                Upload Dataset
              </Button>
            </Link>
          </div>

          <button
            type="button"
            onClick={() => router.push("/upload")}
            className="mx-auto mt-8 flex w-full max-w-lg cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50/70 px-6 py-8 text-center transition-colors hover:border-indigo-400 hover:bg-indigo-50/30"
          >
            <UploadCloud
              className="h-7 w-7 text-slate-400"
              aria-hidden="true"
            />
            <p className="mt-2 text-xs font-medium text-slate-600">
              Click here to open the CSV Upload & Preview workflow
            </p>
          </button>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {uploads.map((item) => {
            const s = item.processing_summary ?? {};
            const studentCount = Number(
              s.accepted_rows ?? s.total_rows ?? 0
            ).toLocaleString();
            const isProcessed = item.validation_status === "valid";

            return (
              <div
                key={item.id}
                className="group flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs transition-all hover:border-indigo-400 hover:shadow-md"
              >
                <div className="space-y-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex min-w-0 items-center gap-3">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 transition-colors group-hover:bg-indigo-600 group-hover:text-white">
                        <FileSpreadsheet
                          className="h-5 w-5"
                          aria-hidden="true"
                        />
                      </div>
                      <div className="min-w-0">
                        <h2 className="truncate text-base font-semibold text-slate-900">
                          {item.original_filename}
                        </h2>
                        <span className="inline-block text-[11px] font-medium uppercase tracking-wider text-slate-400">
                          CSV File
                        </span>
                      </div>
                    </div>
                    <Badge variant={isProcessed ? "success" : "danger"}>
                      {isProcessed ? "Processed" : "Invalid"}
                    </Badge>
                  </div>

                  <dl className="grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-3.5 text-xs">
                    <div className="flex items-center gap-2 text-slate-600">
                      <Users
                        className="h-3.5 w-3.5 shrink-0 text-slate-400"
                        aria-hidden="true"
                      />
                      <span>{studentCount} Students</span>
                    </div>
                    <div className="flex items-center gap-2 text-slate-600">
                      <Columns3
                        className="h-3.5 w-3.5 shrink-0 text-slate-400"
                        aria-hidden="true"
                      />
                      <span>{MODEL_FEATURE_COUNT} Features</span>
                    </div>
                    <div className="col-span-2 flex items-center gap-2 text-slate-500">
                      <Calendar
                        className="h-3.5 w-3.5 shrink-0 text-slate-400"
                        aria-hidden="true"
                      />
                      <span>
                        Uploaded:{" "}
                        {new Date(item.upload_timestamp).toLocaleDateString(
                          undefined,
                          { dateStyle: "medium" }
                        )}
                      </span>
                    </div>
                  </dl>
                </div>

                <div className="mt-5 pt-1">
                  <Link
                    href={`/dashboard/datasets/${encodeURIComponent(item.id)}`}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                  >
                    Open Dataset
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
