"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  BarChart3,
  Calendar,
  CheckCircle2,
  ShieldAlert,
  Users,
} from "lucide-react";
import { ProbabilityDistributionChart } from "@/components/dashboard/ProbabilityDistributionChart";
import { RiskCategoryComparisonChart } from "@/components/dashboard/RiskCategoryComparisonChart";
import { RiskDistributionChart } from "@/components/dashboard/RiskDistributionChart";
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
import { LoadingState } from "@/components/ui/LoadingState";
import { StatCard } from "@/components/ui/StatCard";
import { ApiClientError } from "@/lib/api/client";
import { fetchDashboardSummary } from "@/lib/api/dashboard";
import { fetchUploadMetadata } from "@/lib/api/uploads";
import type {
  DashboardSummaryResponse,
  RecentPredictionItem,
  RiskCategory,
  UploadResponse,
} from "@/types/api";

const RISK_BADGE: Record<RiskCategory, BadgeVariant> = {
  "Low Risk": "success",
  "Medium Risk": "warning",
  "High Risk": "danger",
};

const RECENT_COLUMNS: ColumnDef<RecentPredictionItem>[] = [
  {
    key: "student",
    header: "Student ID",
    render: (row) => (
      <span className="font-mono text-xs font-medium text-slate-900">
        {row.student_reference}
      </span>
    ),
  },
  {
    key: "course",
    header: "School / Course",
    render: (row) => row.course_reference,
  },
  {
    key: "probability",
    header: "Dropout Probability",
    render: (row) => `${(row.predicted_probability * 100).toFixed(1)}%`,
  },
  {
    key: "risk",
    header: "Risk Level",
    render: (row) => (
      <Badge variant={RISK_BADGE[row.risk_category]}>{row.risk_category}</Badge>
    ),
  },
  {
    key: "action",
    header: "Explanation",
    render: (row) => (
      <Link
        href={`/predictions/${row.id}`}
        className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800"
      >
        SHAP Details
        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
      </Link>
    ),
  },
];

export default function DatasetDashboardDetailPage() {
  const params = useParams<{ datasetId: string }>();
  const datasetId = params?.datasetId ?? "";

  const [dataset, setDataset] = useState<UploadResponse | null>(null);
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );

  useEffect(() => {
    if (!datasetId) return;
    let active = true;
    Promise.all([
      fetchUploadMetadata(datasetId),
      fetchDashboardSummary({ uploadId: datasetId }),
    ])
      .then(([meta, dash]) => {
        if (!active) return;
        setDataset(meta);
        setSummary(dash);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError({
          message:
            err instanceof ApiClientError
              ? err.message
              : "Failed to load dataset dashboard.",
          code: err instanceof ApiClientError ? err.errorCode : undefined,
        });
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [datasetId]);

  if (loading) {
    return <LoadingState message="Loading dataset analytics..." />;
  }

  if (error || !dataset || !summary) {
    return (
      <ErrorAlert
        title="Unable to load dataset dashboard"
        message={error?.message ?? "Dataset not found or inaccessible."}
        errorCode={error?.code}
      />
    );
  }

  const baseHref = `/dashboard/datasets/${encodeURIComponent(datasetId)}`;
  const acceptedRows = Number(
    dataset.processing_summary?.accepted_rows ?? summary.total_analyzed
  );
  const rejectedRows = Number(dataset.processing_summary?.rejected_rows ?? 0);

  return (
    <div className="space-y-6">
      {/* Top Dataset Overview Header */}
      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-4 py-5">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl font-bold tracking-tight text-slate-900">
                {dataset.original_filename}
              </h1>
              <Badge
                variant={
                  dataset.validation_status === "valid" ? "success" : "danger"
                }
              >
                {dataset.validation_status === "valid"
                  ? "Processed"
                  : "Invalid"}
              </Badge>
            </div>
            <p className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1">
                <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                Uploaded{" "}
                {new Date(dataset.upload_timestamp).toLocaleString(undefined, {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </span>
              <span>•</span>
              <span>{acceptedRows.toLocaleString()} Valid Students</span>
              <span>•</span>
              <span>33 Input Features</span>
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link href={`${baseHref}/predictions`}>
              <Button size="sm">
                <Users className="h-4 w-4" aria-hidden="true" />
                View Predictions
              </Button>
            </Link>
            <Link href={`${baseHref}/performance`}>
              <Button variant="outline" size="sm">
                <Activity className="h-4 w-4" aria-hidden="true" />
                Model Performance
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>

      {/* 4 Analytics KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total Students"
          value={summary.total_analyzed.toLocaleString()}
          subtitle={
            summary.avg_withdrawal_probability !== null
              ? `Avg Risk: ${(summary.avg_withdrawal_probability * 100).toFixed(1)}%`
              : "No records"
          }
          icon={<BarChart3 className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          title="High Dropout Risk"
          value={summary.high_risk_count.toLocaleString()}
          subtitle="Probability >= 65%"
          icon={<ShieldAlert className="h-5 w-5 text-rose-600" aria-hidden="true" />}
        />
        <StatCard
          title="Medium Dropout Risk"
          value={summary.medium_risk_count.toLocaleString()}
          subtitle="Probability 36%–65%"
          icon={<AlertCircle className="h-5 w-5 text-amber-600" aria-hidden="true" />}
        />
        <StatCard
          title="Low Dropout Risk"
          value={summary.low_risk_count.toLocaleString()}
          subtitle="Probability < 36%"
          icon={<CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <RiskDistributionChart data={summary.risk_distribution} />
        <ProbabilityDistributionChart data={summary.probability_histogram} />
      </div>

      <RiskCategoryComparisonChart data={summary.course_comparison} />

      {/* Dataset Info & Summaries */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Dataset & Feature Overview</CardTitle>
            <CardDescription>
              Summary of schema validation and engineered model features.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-xs text-slate-500">Accepted / Rejected Rows</p>
              <p className="mt-1 font-semibold text-slate-900">
                {acceptedRows} / {rejectedRows}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Avg Assessment Score</p>
              <p className="mt-1 font-semibold text-slate-900">
                {summary.assessment_summary.avg_mean_score !== null
                  ? Number(summary.assessment_summary.avg_mean_score).toFixed(1)
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Avg Study Time Metric</p>
              <p className="mt-1 font-semibold text-slate-900">
                {summary.engagement_summary.avg_total_clicks !== null
                  ? Number(summary.engagement_summary.avg_total_clicks).toFixed(1)
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Avg Absences Metric</p>
              <p className="mt-1 font-semibold text-slate-900">
                {summary.engagement_summary.avg_active_days !== null
                  ? Number(summary.engagement_summary.avg_active_days).toFixed(1)
                  : "—"}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
            <CardDescription>
              Explore individual students or evaluate the underlying ML model.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <Link
              href={`${baseHref}/predictions`}
              className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3 text-sm font-medium text-slate-800 hover:border-indigo-300 hover:bg-indigo-50/40"
            >
              <span>Inspect all student predictions & SHAP factors</span>
              <ArrowRight className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            </Link>
            <Link
              href={`${baseHref}/performance`}
              className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3 text-sm font-medium text-slate-800 hover:border-indigo-300 hover:bg-indigo-50/40"
            >
              <span>Review Scikit-learn vs XGBoost evaluation</span>
              <ArrowRight className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Recent Predictions */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Recent Student Predictions
            </h2>
            <p className="text-xs text-slate-500">
              Latest scored students from {dataset.original_filename}
            </p>
          </div>
          <Link
            href={`${baseHref}/predictions`}
            className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
          >
            View all students →
          </Link>
        </div>
        <DataTable
          columns={RECENT_COLUMNS}
          data={summary.recent_predictions}
          rowKey={(row) => row.id}
          emptyTitle="No predictions available"
          emptyDescription="No valid student rows were scored in this dataset."
        />
      </div>
    </div>
  );
}
