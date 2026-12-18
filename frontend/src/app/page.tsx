"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  Filter,
  Lock,
  ShieldAlert,
} from "lucide-react";
import { AcademicPerformanceChart } from "@/components/dashboard/AcademicPerformanceChart";
import { ProbabilityDistributionChart } from "@/components/dashboard/ProbabilityDistributionChart";
import { RiskCategoryComparisonChart } from "@/components/dashboard/RiskCategoryComparisonChart";
import { RiskDistributionChart } from "@/components/dashboard/RiskDistributionChart";
import { StudentEngagementChart } from "@/components/dashboard/StudentEngagementChart";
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
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { LoadingState } from "@/components/ui/LoadingState";
import { StatCard } from "@/components/ui/StatCard";
import { signIn } from "@/lib/auth-client";
import { ApiClientError } from "@/lib/api/client";
import {
  fetchDashboardSummary,
  type DashboardFilters,
} from "@/lib/api/dashboard";
import type {
  DashboardSummaryResponse,
  RecentPredictionItem,
  RiskCategory,
} from "@/types/api";

const RISK_BADGE_VARIANT: Record<RiskCategory, BadgeVariant> = {
  "Low Risk": "success",
  "Medium Risk": "warning",
  "High Risk": "danger",
};

const RECENT_COLUMNS: ColumnDef<RecentPredictionItem>[] = [
  {
    key: "student",
    header: "Student Ref",
    render: (row) => (
      <span className="font-mono text-xs font-medium text-slate-900">
        {row.student_reference}
      </span>
    ),
  },
  {
    key: "course",
    header: "Course",
    render: (row) => (
      <span className="font-medium text-slate-800">{row.course_reference}</span>
    ),
  },
  {
    key: "probability",
    header: "Withdrawal Prob.",
    render: (row) => `${(row.predicted_probability * 100).toFixed(1)}%`,
  },
  {
    key: "risk",
    header: "Risk Category",
    render: (row) => (
      <Badge variant={RISK_BADGE_VARIANT[row.risk_category]}>
        {row.risk_category}
      </Badge>
    ),
  },
  {
    key: "model",
    header: "Model",
    render: (row) => (
      <span className="font-mono text-xs text-slate-500">
        v{row.model_version}
      </span>
    ),
  },
  {
    key: "timestamp",
    header: "Timestamp",
    render: (row) =>
      new Date(row.prediction_timestamp).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      }),
  },
];

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{
    message: string;
    code?: string;
    status?: number;
  } | null>(null);

  const [courseFilter, setCourseFilter] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  // Inline sign-in state when backend returns 401 Unauthorized
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  const loadDashboard = useCallback(async (filters: DashboardFilters) => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchDashboardSummary(filters);
      setSummary(data);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError({
          message: err.message,
          code: err.errorCode,
          status: err.status,
        });
      } else {
        setError({ message: "Unable to load dashboard analytics." });
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchDashboardSummary({})
      .then((data) => {
        if (active) {
          setSummary(data);
          setError(null);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          if (err instanceof ApiClientError) {
            setError({
              message: err.message,
              code: err.errorCode,
              status: err.status,
            });
          } else {
            setError({ message: "Unable to load dashboard analytics." });
          }
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleApplyFilters = (e: FormEvent) => {
    e.preventDefault();
    void loadDashboard({
      courseReference: courseFilter || undefined,
      startDate: startDate || undefined,
      endDate: endDate || undefined,
    });
  };

  const handleResetFilters = () => {
    setCourseFilter("");
    setStartDate("");
    setEndDate("");
    void loadDashboard({});
  };

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setLoginLoading(true);
    setLoginError(null);
    try {
      const { error: authError } = await signIn.email({
        email: loginEmail.trim(),
        password: loginPassword,
      });
      if (authError) {
        setLoginError(authError.message ?? "Authentication failed. Check your credentials.");
        return;
      }
      setLoginPassword("");
      await loadDashboard({
        courseReference: courseFilter || undefined,
        startDate: startDate || undefined,
        endDate: endDate || undefined,
      });
    } catch (err) {
      setLoginError(
        err instanceof Error
          ? err.message
          : "Authentication failed. Check your credentials."
      );
    } finally {
      setLoginLoading(false);
    }
  };

  if (loading) {
    return <LoadingState message="Loading dashboard analytics from database..." />;
  }

  if (error?.status === 401) {
    return (
      <Card className="mx-auto max-w-md">
        <CardHeader>
          <div className="flex items-center gap-2 text-indigo-700">
            <Lock className="h-5 w-5" aria-hidden="true" />
            <CardTitle>Staff Sign-In Required</CardTitle>
          </div>
          <CardDescription>
            Sign in with your Academic Staff or Admin account to view student
            withdrawal risk analytics.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleLogin(e)} className="space-y-4">
            {loginError ? <ErrorAlert message={loginError} /> : null}
            <div>
              <label
                htmlFor="dash-email"
                className="block text-sm font-medium text-slate-700"
              >
                University Email
              </label>
              <input
                id="dash-email"
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="staff@university.edu"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
            <div>
              <label
                htmlFor="dash-password"
                className="block text-sm font-medium text-slate-700"
              >
                Password
              </label>
              <input
                id="dash-password"
                type="password"
                required
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
            <Button type="submit" isLoading={loginLoading} className="w-full">
              Sign In to Dashboard
            </Button>
          </form>
          <p className="mt-4 text-center text-xs text-slate-500">
            Need a staff account?{" "}
            <Link
              href="/register"
              className="font-semibold text-indigo-600 hover:text-indigo-700"
            >
              Register here
            </Link>
          </p>
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <ErrorAlert
        title="Failed to load dashboard"
        message={error.message}
        errorCode={error.code}
        onRetry={() =>
          void loadDashboard({
            courseReference: courseFilter || undefined,
            startDate: startDate || undefined,
            endDate: endDate || undefined,
          })
        }
      />
    );
  }

  if (!summary) {
    return (
      <EmptyState
        title="No dashboard data available"
        description="Unable to retrieve summary statistics from the backend."
      />
    );
  }

  return (
    <div className="space-y-6">
      {/* Filters Bar */}
      <Card>
        <CardContent className="py-4">
          <form
            onSubmit={handleApplyFilters}
            className="flex flex-wrap items-end gap-4"
          >
            <div className="min-w-45 flex-1">
              <label
                htmlFor="course-filter"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                Course Presentation
              </label>
              <select
                id="course-filter"
                value={courseFilter}
                onChange={(e) => setCourseFilter(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-600 focus:outline-none"
              >
                <option value="">All Courses</option>
                {summary.available_courses.map((course) => (
                  <option key={course} value={course}>
                    {course}
                  </option>
                ))}
              </select>
            </div>

            <div className="min-w-40">
              <label
                htmlFor="start-date"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                From Date
              </label>
              <input
                id="start-date"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <div className="min-w-40">
              <label
                htmlFor="end-date"
                className="block text-xs font-medium uppercase tracking-wider text-slate-500"
              >
                To Date
              </label>
              <input
                id="end-date"
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-indigo-600 focus:outline-none"
              />
            </div>

            <div className="flex gap-2">
              <Button type="submit" variant="primary" size="md">
                <Filter className="h-4 w-4" aria-hidden="true" />
                Apply
              </Button>
              <Button
                type="button"
                variant="outline"
                size="md"
                onClick={handleResetFilters}
              >
                Reset
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Primary KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Records Analyzed"
          value={summary.total_analyzed.toLocaleString()}
          subtitle={
            summary.avg_withdrawal_probability !== null
              ? `Avg Risk: ${(summary.avg_withdrawal_probability * 100).toFixed(1)}%`
              : "No records in selection"
          }
          icon={<BarChart3 className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          title="High Risk"
          value={summary.high_risk_count.toLocaleString()}
          subtitle="Probability >= 70% (Priority intervention)"
          icon={<ShieldAlert className="h-5 w-5 text-rose-600" aria-hidden="true" />}
        />
        <StatCard
          title="Medium Risk"
          value={summary.medium_risk_count.toLocaleString()}
          subtitle="Probability 46%–70% (Advisor outreach)"
          icon={<AlertCircle className="h-5 w-5 text-amber-600" aria-hidden="true" />}
        />
        <StatCard
          title="Low Risk"
          value={summary.low_risk_count.toLocaleString()}
          subtitle="Probability < 46% (Below cutoff)"
          icon={<CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />}
        />
      </div>

      {/* Engagement & Assessment Summaries */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Academic Engagement Summary</CardTitle>
            <CardDescription>
              Aggregated from persisted student-course VLE metrics (
              {summary.engagement_summary.records_with_metrics ?? 0} records).
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-xs text-slate-500">Avg Total VLE Clicks</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">
                {summary.engagement_summary.avg_total_clicks !== null
                  ? Number(summary.engagement_summary.avg_total_clicks).toFixed(1)
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Avg Active Days</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">
                {summary.engagement_summary.avg_active_days !== null
                  ? Number(summary.engagement_summary.avg_active_days).toFixed(1)
                  : "—"}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Assessment Performance Summary</CardTitle>
            <CardDescription>
              Aggregated from persisted assessment metrics (
              {summary.assessment_summary.records_with_metrics ?? 0} records).
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-xs text-slate-500">Avg Assessment Score</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">
                {summary.assessment_summary.avg_mean_score !== null
                  ? Number(summary.assessment_summary.avg_mean_score).toFixed(1)
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Avg Completion Rate</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">
                {summary.assessment_summary.avg_completion_rate !== null
                  ? `${(Number(summary.assessment_summary.avg_completion_rate) * 100).toFixed(1)}%`
                  : "—"}
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts Grid */}
      <div className="grid gap-6 lg:grid-cols-2">
        <RiskDistributionChart data={summary.risk_distribution} />
        <ProbabilityDistributionChart data={summary.probability_histogram} />
        <AcademicPerformanceChart data={summary.tier_metrics} />
        <StudentEngagementChart data={summary.tier_metrics} />
      </div>

      <RiskCategoryComparisonChart data={summary.course_comparison} />

      {/* Recent Prediction Activity */}
      <div className="space-y-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Recent Prediction Activity
          </h2>
          <p className="text-sm text-slate-500">
            Most recent student-course withdrawal risk assessments stored in MongoDB.
          </p>
        </div>
        <DataTable
          columns={RECENT_COLUMNS}
          data={summary.recent_predictions}
          rowKey={(row) => row.id}
          emptyTitle="No predictions recorded yet"
          emptyDescription="Run individual or batch predictions to populate recent activity."
        />
      </div>
    </div>
  );
}
