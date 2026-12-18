"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Award, CheckCircle2, Info } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AuthenticatedFigure } from "@/components/models/AuthenticatedFigure";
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
import { LoadingState } from "@/components/ui/LoadingState";
import { StatCard } from "@/components/ui/StatCard";
import { ApiClientError } from "@/lib/api/client";
import { fetchModelEvaluation } from "@/lib/api/models";
import type {
  DetailedEvaluationMetrics,
  ModelEvaluationSummaryResponse,
} from "@/types/api";

const DISPLAY_NAMES: Record<string, string> = {
  logistic_regression: "Logistic Regression",
  random_forest: "Random Forest",
  xgboost: "XGBoost",
};

export default function ModelPerformancePage() {
  const [report, setReport] = useState<ModelEvaluationSummaryResponse | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );
  const [thresholdMode, setThresholdMode] = useState<"tuned" | "default">(
    "tuned"
  );

  useEffect(() => {
    let active = true;
    fetchModelEvaluation()
      .then((res) => {
        if (active) {
          setReport(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError({
            message:
              err instanceof ApiClientError
                ? err.message
                : "Unable to load model evaluation report.",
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
    return <LoadingState message="Loading saved model evaluation artifacts..." />;
  }

  if (error || !report) {
    return (
      <ErrorAlert
        title="Model evaluation report unavailable"
        message={error?.message ?? "No evaluation artifacts found."}
        errorCode={error?.code}
      />
    );
  }

  const modelKeys = ["logistic_regression", "random_forest", "xgboost"].filter(
    (k) => k in report.models
  );

  const getMetrics = (key: string): DetailedEvaluationMetrics => {
    const entry = report.models[key];
    return thresholdMode === "tuned"
      ? entry.test_metrics_at_tuned_threshold
      : entry.test_metrics_at_default_0_50;
  };

  const comparisonChartData = modelKeys.map((key) => {
    const m = getMetrics(key);
    return {
      model: DISPLAY_NAMES[key] ?? key,
      "ROC-AUC": Number((m.roc_auc * 100).toFixed(2)),
      "PR-AUC": Number((m.pr_auc * 100).toFixed(2)),
      "Recall (Withdrawn)": Number((m.recall * 100).toFixed(2)),
      "F1-Score": Number((m.f1_score * 100).toFixed(2)),
      Accuracy: Number((m.accuracy * 100).toFixed(2)),
    };
  });

  const ds = report.dataset_info;
  const withdrawnPct = ((ds.test_withdrawn_count / ds.test_set_size) * 100).toFixed(
    1
  );

  return (
    <div className="space-y-6">
      {/* Distinction Banner */}
      <div
        role="note"
        className="flex items-start gap-3 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-sm text-indigo-950"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-700" aria-hidden="true" />
        <p>
          <strong>Offline Held-Out Test Evaluation:</strong> Metrics below are
          computed once on the held-out Student Dropout test partition (
          {ds.test_set_size.toLocaleString()} enrollments) and are distinct from
          live operational prediction statistics shown on the Dashboard.
        </p>
      </div>

      {/* Summary KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Selected Final Model"
          value={DISPLAY_NAMES[report.selected_final_model] ?? report.selected_final_model}
          subtitle={`Model Version v${report.model_version}`}
          icon={<Award className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          title="Validation Threshold"
          value={report.selected_operating_threshold.toFixed(2)}
          subtitle="Selected on validation set (F1.5)"
          icon={<CheckCircle2 className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          title="Held-Out Test Set"
          value={ds.test_set_size.toLocaleString()}
          subtitle={`${ds.test_withdrawn_count.toLocaleString()} Withdrawn (${withdrawnPct}%)`}
        />
        <StatCard
          title="Prediction Cutoff"
          value={`Day ${ds.cutoff_day}`}
          subtitle={
            ds.train_rows && ds.val_rows
              ? `Train: ${ds.train_rows.toLocaleString()} / Val: ${ds.val_rows.toLocaleString()}`
              : "Student-grouped split"
          }
        />
      </div>

      {/* Threshold Toggle + Comparison Table */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Held-Out Test Set Model Comparison</CardTitle>
            <CardDescription>
              Compare Logistic Regression, Random Forest, and XGBoost with emphasis
              on withdrawal-class recall.
            </CardDescription>
          </div>
          <div className="flex gap-2" role="group" aria-label="Threshold mode">
            <Button
              size="sm"
              variant={thresholdMode === "tuned" ? "primary" : "outline"}
              onClick={() => setThresholdMode("tuned")}
            >
              Validation-Tuned Thresholds
            </Button>
            <Button
              size="sm"
              variant={thresholdMode === "default" ? "primary" : "outline"}
              onClick={() => setThresholdMode("default")}
            >
              Default 0.50 Threshold
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-slate-600">
                    Algorithm
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-slate-600">
                    Threshold
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-slate-600">
                    ROC-AUC
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-slate-600">
                    PR-AUC
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-indigo-700">
                    Recall (Withdrawn)
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-slate-600">
                    Precision
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-slate-600">
                    F1-Score
                  </th>
                  <th className="px-4 py-3 text-xs font-semibold uppercase text-slate-600">
                    Accuracy
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {modelKeys.map((key) => {
                  const m = getMetrics(key);
                  const isSelected = key === report.selected_final_model;
                  return (
                    <tr key={key} className={isSelected ? "bg-indigo-50/40" : ""}>
                      <td className="px-4 py-3 font-medium text-slate-900">
                        {DISPLAY_NAMES[key] ?? key}{" "}
                        {isSelected ? <Badge variant="info">Selected</Badge> : null}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">
                        {m.threshold.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 font-mono">
                        {m.roc_auc.toFixed(4)}
                      </td>
                      <td className="px-4 py-3 font-mono">
                        {m.pr_auc.toFixed(4)}
                      </td>
                      <td className="px-4 py-3 font-mono font-semibold text-indigo-700">
                        {(m.recall * 100).toFixed(2)}%
                      </td>
                      <td className="px-4 py-3 font-mono">
                        {(m.precision * 100).toFixed(2)}%
                      </td>
                      <td className="px-4 py-3 font-mono">
                        {m.f1_score.toFixed(4)}
                      </td>
                      <td className="px-4 py-3 font-mono">
                        {(m.accuracy * 100).toFixed(2)}%
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Interactive Metrics Chart */}
      <Card>
        <CardHeader>
          <CardTitle>Metric Comparison (%)</CardTitle>
          <CardDescription>
            Visual comparison across ROC-AUC, PR-AUC, Withdrawal Recall, F1-Score,
            and Accuracy.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="model" tick={{ fontSize: 12 }} />
                <YAxis domain={[50, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="ROC-AUC" fill="#4338ca" />
                <Bar dataKey="PR-AUC" fill="#0ea5e9" />
                <Bar dataKey="Recall (Withdrawn)" fill="#10b981" />
                <Bar dataKey="F1-Score" fill="#f59e0b" />
                <Bar dataKey="Accuracy" fill="#64748b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      {/* Confusion Matrices */}
      <div className="grid gap-4 md:grid-cols-3">
        {modelKeys.map((key) => {
          const m = getMetrics(key);
          const cm = m.confusion_matrix;
          return (
            <Card key={key}>
              <CardHeader>
                <CardTitle>{DISPLAY_NAMES[key] ?? key}</CardTitle>
                <CardDescription>
                  Confusion Matrix (Threshold {m.threshold.toFixed(2)})
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 gap-2 text-center text-xs">
                  <div className="rounded-lg bg-emerald-50 p-3">
                    <p className="text-slate-500">True Negative (TN)</p>
                    <p className="mt-1 text-lg font-semibold text-emerald-800">
                      {cm.tn.toLocaleString()}
                    </p>
                  </div>
                  <div className="rounded-lg bg-amber-50 p-3">
                    <p className="text-slate-500">False Positive (FP)</p>
                    <p className="mt-1 text-lg font-semibold text-amber-800">
                      {cm.fp.toLocaleString()}
                    </p>
                  </div>
                  <div className="rounded-lg bg-rose-50 p-3">
                    <p className="text-slate-500">False Negative (FN)</p>
                    <p className="mt-1 text-lg font-semibold text-rose-800">
                      {cm.fn.toLocaleString()}
                    </p>
                  </div>
                  <div className="rounded-lg bg-indigo-50 p-3">
                    <p className="text-slate-500">True Positive (TP)</p>
                    <p className="mt-1 text-lg font-semibold text-indigo-800">
                      {cm.tp.toLocaleString()}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Saved ROC & Precision-Recall Curves */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>ROC Curves (Held-Out Test Set)</CardTitle>
            <CardDescription>
              True Positive Rate (Withdrawal Recall) vs. False Positive Rate.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <AuthenticatedFigure
              figureName="roc_curves_comparison.png"
              alt="ROC Curve Comparison for Logistic Regression, Random Forest, and XGBoost"
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Precision-Recall Curves (Held-Out Test Set)</CardTitle>
            <CardDescription>
              Trade-off between precision and withdrawal recall under class imbalance.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <AuthenticatedFigure
              figureName="pr_curves_comparison.png"
              alt="Precision-Recall Curve Comparison for Logistic Regression, Random Forest, and XGBoost"
            />
          </CardContent>
        </Card>
      </div>

      {/* Why Accuracy Alone Is Insufficient + Limitations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Why Accuracy Alone Is Insufficient</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-slate-600">
            <p>
              Withdrawn students represent {withdrawnPct}% of the held-out test set.
              A naive classifier predicting &ldquo;Non-Withdrawn&rdquo; for every
              student would still achieve nearly 70% accuracy while missing 100% of
              at-risk students.
            </p>
            <p>
              At the default 0.50 threshold, Random Forest achieves higher raw
              accuracy than XGBoost but misses more withdrawing students. Tuning the
              operating threshold on validation data prioritizes{" "}
              <strong>withdrawal-class recall</strong> so advisors catch at-risk
              students early.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <AlertTriangle
                className="h-4 w-4 text-amber-600"
                aria-hidden="true"
              />
              <CardTitle>Limitations & Responsible Use</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-slate-600">
            <ul className="list-disc space-y-1 pl-5">
              <li>
                Trained on historical OULAD cohorts (2013–2014); periodic
                re-calibration is recommended for new academic cohorts.
              </li>
              <li>
                Early-warning cutoff (Day {ds.cutoff_day}) cannot observe VLE or
                assessment activity occurring after Day {ds.cutoff_day}.
              </li>
              <li>
                Predictions are decision-support estimates requiring human advisor
                review, never automated academic decisions.
              </li>
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
