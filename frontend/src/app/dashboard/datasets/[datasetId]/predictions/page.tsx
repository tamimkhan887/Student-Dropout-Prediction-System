"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Search,
  X,
} from "lucide-react";
import { DecisionSupportNotice } from "@/components/predictions/DecisionSupportNotice";
import { ShapContributionChart } from "@/components/predictions/ShapContributionChart";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable, type ColumnDef } from "@/components/ui/DataTable";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { LoadingState } from "@/components/ui/LoadingState";
import { ApiClientError } from "@/lib/api/client";
import {
  fetchPredictionDetail,
  fetchPredictionHistory,
} from "@/lib/api/predictions";
import type {
  PredictionDetailResponse,
  PredictionHistoryItem,
  PredictionHistoryResponse,
  RiskCategory,
} from "@/types/api";

const RISK_BADGE: Record<RiskCategory, BadgeVariant> = {
  "Low Risk": "success",
  "Medium Risk": "warning",
  "High Risk": "danger",
};

export default function DatasetStudentPredictionsPage() {
  const params = useParams<{ datasetId: string }>();
  const datasetId = params?.datasetId ?? "";

  const [data, setData] = useState<PredictionHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );

  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [studentQuery, setStudentQuery] = useState("");
  const [riskCategory, setRiskCategory] = useState("");
  const [sortOption, setSortOption] = useState<
    "timestamp_desc" | "prob_desc" | "prob_asc"
  >("prob_desc");

  // Modal state for View Details
  const [selectedDetail, setSelectedDetail] =
    useState<PredictionDetailResponse | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);

  const loadPredictions = useCallback(
    async (
      targetPage: number,
      opts?: {
        student?: string;
        risk?: string;
        sort?: "timestamp_desc" | "prob_desc" | "prob_asc";
      }
    ) => {
      if (!datasetId) return;
      const activeSort = opts?.sort ?? sortOption;
      const sortBy = activeSort === "timestamp_desc" ? "timestamp" : "probability";
      const sortOrder = activeSort === "prob_asc" ? "asc" : "desc";

      setLoading(true);
      setError(null);
      try {
        const res = await fetchPredictionHistory({
          page: targetPage,
          pageSize,
          uploadId: datasetId,
          studentReference:
            (opts?.student !== undefined ? opts.student : studentQuery) ||
            undefined,
          riskCategory:
            (opts?.risk !== undefined ? opts.risk : riskCategory) || undefined,
          sortBy,
          sortOrder,
        });
        setData(res);
        setPage(targetPage);
      } catch (err) {
        setError({
          message:
            err instanceof ApiClientError
              ? err.message
              : "Unable to load student predictions.",
          code: err instanceof ApiClientError ? err.errorCode : undefined,
        });
      } finally {
        setLoading(false);
      }
    },
    [datasetId, studentQuery, riskCategory, sortOption]
  );

  useEffect(() => {
    if (!datasetId) return;
    let active = true;
    fetchPredictionHistory({
      page: 1,
      pageSize,
      uploadId: datasetId,
      sortBy: "probability",
      sortOrder: "desc",
    })
      .then((res) => {
        if (!active) return;
        setData(res);
        setPage(1);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError({
          message:
            err instanceof ApiClientError
              ? err.message
              : "Unable to load student predictions.",
          code: err instanceof ApiClientError ? err.errorCode : undefined,
        });
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [datasetId]);

  const handleSearchSubmit = (e: FormEvent) => {
    e.preventDefault();
    void loadPredictions(1);
  };

  const handleOpenDetails = async (predictionId: string) => {
    setModalOpen(true);
    setSelectedDetail(null);
    setLoadingDetail(true);
    try {
      const detail = await fetchPredictionDetail(predictionId);
      setSelectedDetail(detail);
    } catch {
      setSelectedDetail(null);
    } finally {
      setLoadingDetail(false);
    }
  };

  const columns: ColumnDef<PredictionHistoryItem>[] = [
    {
      key: "student",
      header: "Student ID",
      render: (r) => (
        <span className="font-mono text-xs font-semibold text-slate-900">
          {r.student_reference}
        </span>
      ),
    },
    {
      key: "course",
      header: "School / Course",
      render: (r) => r.course_reference,
    },
    {
      key: "prob",
      header: "Dropout Probability",
      render: (r) => (
        <span className="font-medium text-slate-800">
          {(r.predicted_probability * 100).toFixed(1)}%
        </span>
      ),
    },
    {
      key: "risk",
      header: "Risk Level",
      render: (r) => (
        <Badge variant={RISK_BADGE[r.risk_category]}>{r.risk_category}</Badge>
      ),
    },
    {
      key: "status",
      header: "Prediction Status",
      render: () => <Badge variant="neutral">Completed</Badge>,
    },
    {
      key: "action",
      header: "Action",
      render: (r) => (
        <button
          type="button"
          onClick={() => void handleOpenDetails(r.id)}
          className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
        >
          View Details
        </button>
      ),
    },
  ];

  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1;

  return (
    <div className="space-y-6">
      <DecisionSupportNotice />

      <Card>
        <CardHeader>
          <CardTitle>Student Predictions</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            onSubmit={handleSearchSubmit}
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
          >
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="text"
                value={studentQuery}
                onChange={(e) => setStudentQuery(e.target.value)}
                placeholder="Search by Student ID..."
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <select
              value={riskCategory}
              onChange={(e) => {
                const next = e.target.value;
                setRiskCategory(next);
                void loadPredictions(1, { risk: next });
              }}
              aria-label="Filter by risk level"
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
            >
              <option value="">All Risk Levels</option>
              <option value="High Risk">High Risk</option>
              <option value="Medium Risk">Medium Risk</option>
              <option value="Low Risk">Low Risk</option>
            </select>

            <div className="relative flex items-center">
              <ArrowUpDown
                className="pointer-events-none absolute left-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <select
                value={sortOption}
                onChange={(e) => {
                  const next = e.target.value as
                    | "timestamp_desc"
                    | "prob_desc"
                    | "prob_asc";
                  setSortOption(next);
                  void loadPredictions(1, { sort: next });
                }}
                aria-label="Sort by risk score"
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-indigo-600 focus:outline-none"
              >
                <option value="prob_desc">Highest Risk Score First</option>
                <option value="prob_asc">Lowest Risk Score First</option>
                <option value="timestamp_desc">Most Recent First</option>
              </select>
            </div>

            <Button type="submit">Apply Search</Button>
          </form>

          {error ? (
            <ErrorAlert
              title="Failed to load predictions"
              message={error.message}
              errorCode={error.code}
            />
          ) : loading ? (
            <LoadingState message="Loading student predictions..." />
          ) : (
            <>
              <DataTable
                columns={columns}
                data={data?.items ?? []}
                rowKey={(r) => r.id}
                emptyTitle="No student predictions found"
                emptyDescription="Try clearing your search or risk level filter."
              />

              {data && data.total > pageSize ? (
                <div className="flex items-center justify-between pt-2 text-xs text-slate-600">
                  <span>
                    Page {page} of {totalPages} ({data.total} students)
                  </span>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={page <= 1}
                      onClick={() => void loadPredictions(page - 1)}
                    >
                      <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                      Previous
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={page >= totalPages}
                      onClick={() => void loadPredictions(page + 1)}
                    >
                      Next
                      <ChevronRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          )}
        </CardContent>
      </Card>

      {/* Student Detail & SHAP Modal */}
      {modalOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-label="Student Prediction Details"
        >
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between border-b border-slate-100 pb-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  Student Prediction & SHAP Explanation
                </h2>
                <p className="text-xs text-slate-500">
                  Individual dropout risk estimate and contributing factors
                </p>
              </div>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                aria-label="Close modal"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {loadingDetail ? (
              <div className="py-10">
                <LoadingState message="Loading SHAP explanation..." />
              </div>
            ) : selectedDetail ? (
              <div className="mt-5 space-y-5">
                <div className="grid grid-cols-2 gap-4 rounded-xl bg-slate-50 p-4 text-sm sm:grid-cols-4">
                  <div>
                    <p className="text-xs text-slate-500">Student ID</p>
                    <p className="mt-0.5 font-mono font-semibold text-slate-900">
                      {selectedDetail.student_reference}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-slate-500">Dropout Prob.</p>
                    <p className="mt-0.5 font-semibold text-slate-900">
                      {(selectedDetail.predicted_probability * 100).toFixed(1)}%
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-slate-500">Risk Level</p>
                    <div className="mt-1">
                      <Badge variant={RISK_BADGE[selectedDetail.risk_category]}>
                        {selectedDetail.risk_category}
                      </Badge>
                    </div>
                  </div>
                  <div>
                    <p className="text-xs text-slate-500">Model</p>
                    <p className="mt-0.5 font-mono text-xs text-slate-700">
                      {selectedDetail.algorithm} v{selectedDetail.model_version}
                    </p>
                  </div>
                </div>

                {selectedDetail.top_contributing_factors.length > 0 ? (
                  <ShapContributionChart
                    factors={selectedDetail.top_contributing_factors}
                  />
                ) : (
                  <p className="text-sm text-slate-500">
                    No SHAP factor breakdown available for this record.
                  </p>
                )}

                <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-4">
                  <Link
                    href={`/predictions/${selectedDetail.id}`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                  >
                    Open Full Explanation Page
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setModalOpen(false)}
                  >
                    Close
                  </Button>
                </div>
              </div>
            ) : (
              <div className="py-6">
                <ErrorAlert
                  title="Explanation unavailable"
                  message="Unable to load prediction details for this student."
                />
              </div>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
