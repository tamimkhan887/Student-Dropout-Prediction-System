"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, TrendingDown, TrendingUp } from "lucide-react";
import { DecisionSupportNotice } from "@/components/predictions/DecisionSupportNotice";
import { ShapContributionChart } from "@/components/predictions/ShapContributionChart";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { LoadingState } from "@/components/ui/LoadingState";
import { StatCard } from "@/components/ui/StatCard";
import { ApiClientError } from "@/lib/api/client";
import { fetchPredictionDetail } from "@/lib/api/predictions";
import type {
  ContributingFactor,
  PredictionDetailResponse,
  RiskCategory,
} from "@/types/api";

const RISK_BADGE: Record<RiskCategory, BadgeVariant> = {
  "Low Risk": "success",
  "Medium Risk": "warning",
  "High Risk": "danger",
};

function FactorList({
  title,
  subtitle,
  factors,
  positive,
}: {
  title: string;
  subtitle: string;
  factors: ContributingFactor[];
  positive: boolean;
}) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          {positive ? (
            <TrendingUp className="h-4 w-4 text-rose-600" aria-hidden="true" />
          ) : (
            <TrendingDown
              className="h-4 w-4 text-emerald-600"
              aria-hidden="true"
            />
          )}
          <CardTitle>{title}</CardTitle>
        </div>
        <CardDescription>{subtitle}</CardDescription>
      </CardHeader>
      <CardContent>
        {factors.length === 0 ? (
          <p className="text-sm text-slate-500">
            No {positive ? "positive" : "negative"} contributors among top factors.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {factors.map((f) => (
              <li
                key={f.feature}
                className="flex items-center justify-between gap-4 py-2.5 text-sm"
              >
                <div className="min-w-0">
                  <p className="font-medium text-slate-900">{f.display_name}</p>
                  <p className="text-xs text-slate-500">
                    Observed value:{" "}
                    <span className="font-mono text-slate-700">
                      {f.value === null || f.value === undefined
                        ? "Missing"
                        : String(f.value)}
                    </span>
                  </p>
                </div>
                <Badge variant={positive ? "danger" : "success"}>
                  {f.shap_value >= 0 ? "+" : ""}
                  {f.shap_value.toFixed(4)}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function PredictionDetailContent() {
  const params = useParams<{ id: string }>();
  const predictionId = params?.id ?? "";

  const [detail, setDetail] = useState<PredictionDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{
    message: string;
    code?: string;
    status?: number;
  } | null>(null);

  useEffect(() => {
    if (!predictionId) return;
    let active = true;
    fetchPredictionDetail(predictionId)
      .then((res) => {
        if (active) {
          setDetail(res);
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
            setError({ message: "Unable to load prediction details." });
          }
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [predictionId]);

  if (loading) {
    return <LoadingState message="Loading prediction and SHAP explanation..." />;
  }

  if (error?.status === 404) {
    return (
      <EmptyState
        title="Prediction Record Unavailable"
        description="The requested prediction record could not be found or is no longer available."
        action={
          <Link href="/history">
            <Button variant="outline">Back to Prediction History</Button>
          </Link>
        }
      />
    );
  }

  if (error || !detail) {
    return (
      <ErrorAlert
        title="Unable to load prediction explanation"
        message={error?.message ?? "Record unavailable."}
        errorCode={error?.code}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/history"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Prediction History
        </Link>
        <Badge variant={RISK_BADGE[detail.risk_category]}>
          {detail.risk_category}
        </Badge>
      </div>

      <DecisionSupportNotice />

      {/* Core Prediction Metadata */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Student Reference"
          value={detail.student_reference}
          subtitle={`Course: ${detail.course_reference}`}
        />
        <StatCard
          title="Withdrawal Probability"
          value={`${(detail.predicted_probability * 100).toFixed(1)}%`}
          subtitle={`Operating threshold: ${(detail.operating_threshold * 100).toFixed(0)}%`}
        />
        <StatCard
          title="Risk Category"
          value={detail.risk_category}
          subtitle={`Model: ${detail.algorithm.toUpperCase()} v${detail.model_version}`}
        />
        <StatCard
          title="Prediction Timestamp"
          value={new Date(detail.prediction_timestamp).toLocaleDateString()}
          subtitle={new Date(detail.prediction_timestamp).toLocaleTimeString()}
        />
      </div>

      {/* SHAP Diverging Chart */}
      <ShapContributionChart factors={detail.top_contributing_factors} />

      {/* Positive vs Negative Contributors */}
      <div className="grid gap-6 lg:grid-cols-2">
        <FactorList
          title="Top Positive Risk Contributors"
          subtitle="Features pushing the model prediction toward higher withdrawal risk."
          factors={detail.positive_risk_factors}
          positive={true}
        />
        <FactorList
          title="Top Negative Risk Contributors"
          subtitle="Features pushing the model prediction toward lower withdrawal risk."
          factors={detail.negative_risk_factors}
          positive={false}
        />
      </div>

      {/* SHAP Interpretation Guide */}
      <Card>
        <CardHeader>
          <CardTitle>How to Interpret SHAP Values</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-slate-600">
          <p>
            SHAP (SHapley Additive exPlanations) values quantify how much each
            observed student-course feature shifted this specific prediction away
            from the model&apos;s baseline expectation (in log-odds units).
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li>
              <strong>Positive values (+):</strong> Associated with higher
              predicted withdrawal risk for this record.
            </li>
            <li>
              <strong>Negative values (−):</strong> Associated with lower
              predicted withdrawal risk for this record.
            </li>
            <li>
              <strong>Not causal proof:</strong> SHAP values reflect statistical
              associations learned by the model, not causal guarantees.
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}

export default function PredictionDetailPage() {
  return (
    <Suspense fallback={<LoadingState message="Loading prediction details..." />}>
      <PredictionDetailContent />
    </Suspense>
  );
}
