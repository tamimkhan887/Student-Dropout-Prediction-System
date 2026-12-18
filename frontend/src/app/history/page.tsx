"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowRight, ChevronLeft, ChevronRight, Filter } from "lucide-react";
import { DecisionSupportNotice } from "@/components/predictions/DecisionSupportNotice";
import { DatasetSelectorBar } from "@/components/uploads/DatasetSelectorBar";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { DataTable, type ColumnDef } from "@/components/ui/DataTable";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { ApiClientError } from "@/lib/api/client";
import { fetchPredictionHistory } from "@/lib/api/predictions";
import type {
  PredictionHistoryItem,
  PredictionHistoryResponse,
  RiskCategory,
} from "@/types/api";

const RISK_BADGE: Record<RiskCategory, BadgeVariant> = {
  "Low Risk": "success",
  "Medium Risk": "warning",
  "High Risk": "danger",
};

const HISTORY_COLUMNS: ColumnDef<PredictionHistoryItem>[] = [
  {
    key: "student",
    header: "Student Ref",
    render: (r) => (
      <span className="font-mono text-xs font-medium text-slate-900">
        {r.student_reference}
      </span>
    ),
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
    key: "model",
    header: "Model",
    render: (r) => <span className="font-mono text-xs">v{r.model_version}</span>,
  },
  {
    key: "timestamp",
    header: "Timestamp",
    render: (r) =>
      new Date(r.prediction_timestamp).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      }),
  },
  {
    key: "details",
    header: "Details",
    render: (r) => (
      <Link
        href={`/predictions/${r.id}`}
        className="inline-flex items-center gap-1 text-xs font-medium text-indigo-700 hover:text-indigo-900"
      >
        View
        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
      </Link>
    ),
  },
];

export default function PredictionHistoryPage() {
  const [data, setData] = useState<PredictionHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );

  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [studentReference, setStudentReference] = useState("");
  const [riskCategory, setRiskCategory] = useState("");
  const [courseReference, setCourseReference] = useState("");
  const [uploadId, setUploadId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const loadHistory = useCallback(
    async (targetPage: number, overrideUploadId?: string) => {
      const activeUploadId =
        overrideUploadId !== undefined ? overrideUploadId : uploadId;
      setLoading(true);
      setError(null);
      try {
        const res = await fetchPredictionHistory({
          page: targetPage,
          pageSize,
          studentReference: studentReference || undefined,
          riskCategory: riskCategory || undefined,
          courseReference: courseReference || undefined,
          uploadId: activeUploadId || undefined,
          startDate: startDate || undefined,
          endDate: endDate || undefined,
        });
        setData(res);
        setPage(targetPage);
      } catch (err) {
        setError({
          message:
            err instanceof ApiClientError
              ? err.message
              : "Failed to load prediction history.",
          code: err instanceof ApiClientError ? err.errorCode : undefined,
        });
      } finally {
        setLoading(false);
      }
    },
    [studentReference, riskCategory, courseReference, uploadId, startDate, endDate]
  );

  useEffect(() => {
    let active = true;
    fetchPredictionHistory({ page: 1, pageSize })
      .then((res) => {
        if (active) {
          setData(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError({
            message:
              err instanceof ApiClientError
                ? err.message
                : "Failed to load prediction history.",
            code: err instanceof ApiClientError ? err.errorCode : undefined,
          });
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleFilterSubmit = (e: FormEvent) => {
    e.preventDefault();
    void loadHistory(1);
  };

  const handleReset = () => {
    setStudentReference("");
    setRiskCategory("");
    setCourseReference("");
    setUploadId("");
    setStartDate("");
    setEndDate("");
    setLoading(true);
    setError(null);
    fetchPredictionHistory({ page: 1, pageSize })
      .then((res) => {
        setData(res);
        setPage(1);
      })
      .catch((err) => {
        setError({
          message:
            err instanceof ApiClientError
              ? err.message
              : "Failed to load prediction history.",
          code: err instanceof ApiClientError ? err.errorCode : undefined,
        });
      })
      .finally(() => setLoading(false));
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1;

  return (
    <div className="space-y-6">
      <DecisionSupportNotice />
      <DatasetSelectorBar
        selectedUploadId={uploadId}
        onSelectUpload={(nextId) => {
          setUploadId(nextId);
          void loadHistory(1, nextId);
        }}
      />

      <Card>
        <CardContent className="py-4">
          <form
            onSubmit={handleFilterSubmit}
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6"
          >
            <div>
              <label
                htmlFor="hist-student"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                Student Ref
              </label>
              <input
                id="hist-student"
                type="text"
                value={studentReference}
                onChange={(e) => setStudentReference(e.target.value)}
                placeholder="e.g. 5001"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="hist-risk"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                Risk Category
              </label>
              <select
                id="hist-risk"
                value={riskCategory}
                onChange={(e) => setRiskCategory(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
              >
                <option value="">All Tiers</option>
                <option value="High Risk">High Risk</option>
                <option value="Medium Risk">Medium Risk</option>
                <option value="Low Risk">Low Risk</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="hist-course"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                Course
              </label>
              <select
                id="hist-course"
                value={courseReference}
                onChange={(e) => setCourseReference(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
              >
                <option value="">All Courses</option>
                {(data?.available_courses ?? []).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="hist-start"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                From Date
              </label>
              <input
                id="hist-start"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="hist-end"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                To Date
              </label>
              <input
                id="hist-end"
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <div className="flex items-end gap-2">
              <Button type="submit" className="flex-1">
                <Filter className="h-4 w-4" aria-hidden="true" />
                Filter
              </Button>
              <Button type="button" variant="outline" onClick={handleReset}>
                Reset
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {error ? (
        <ErrorAlert
          title="Unable to load prediction history"
          message={error.message}
          errorCode={error.code}
          onRetry={() => void loadHistory(page)}
        />
      ) : (
        <>
          <DataTable
            columns={HISTORY_COLUMNS}
            data={data?.items ?? []}
            rowKey={(r) => r.id}
            isLoading={loading}
            emptyTitle="No matching prediction records"
            emptyDescription="Adjust your search or filters, or upload a new CSV batch."
          />

          {data && data.total > 0 ? (
            <div className="flex items-center justify-between text-sm text-slate-600">
              <p>
                Showing page <strong>{page}</strong> of{" "}
                <strong>{totalPages}</strong> ({data.total} total records)
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page <= 1 || loading}
                  onClick={() => void loadHistory(page - 1)}
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page >= totalPages || loading}
                  onClick={() => void loadHistory(page + 1)}
                >
                  Next
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
