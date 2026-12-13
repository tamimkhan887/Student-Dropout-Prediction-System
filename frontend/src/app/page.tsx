"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Activity, ArrowRight, Server, ShieldCheck, Upload } from "lucide-react";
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
import { ApiClientError, getApiBaseUrl } from "@/lib/api/client";
import { fetchHealthStatus } from "@/lib/api/health";
import type { HealthResponse } from "@/types/api";

export default function DashboardPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealthStatus();
      setHealth(data);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError({ message: err.message, code: err.errorCode });
      } else {
        setError({ message: "Failed to check backend health." });
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchHealthStatus()
      .then((data) => {
        if (active) {
          setHealth(data);
          setError(null);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          if (err instanceof ApiClientError) {
            setError({ message: err.message, code: err.errorCode });
          } else {
            setError({ message: "Failed to check backend health." });
          }
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Backend Status"
          value={loading ? "Checking..." : health ? "Healthy" : "Offline"}
          subtitle={health ? `Environment: ${health.environment}` : getApiBaseUrl()}
          icon={<Server className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          title="API Version"
          value={health ? `v${health.version}` : "—"}
          subtitle="FastAPI /api/v1"
          icon={<Activity className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          title="Selected Model"
          value="XGBoost"
          subtitle="Cutoff Day 60 (Threshold 0.36)"
          icon={<ShieldCheck className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          title="Explainability"
          value="SHAP"
          subtitle="TreeExplainer local & global"
          icon={<Upload className="h-5 w-5" aria-hidden="true" />}
        />
      </div>

      {error ? (
        <ErrorAlert
          title="Backend connection unavailable"
          message={error.message}
          errorCode={error.code}
          onRetry={() => void loadStatus()}
        />
      ) : null}

      {loading ? (
        <LoadingState message="Verifying FastAPI service status..." />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Academic Decision-Support Workflow</CardTitle>
              <CardDescription>
                Early-warning student withdrawal risk scoring and SHAP explanations.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm leading-relaxed text-slate-600">
                Use this platform to evaluate student-course withdrawal risk at the
                60-day early-warning cutoff and inspect the behavioral and
                assessment factors contributing to each prediction.
              </p>
              <div className="flex flex-wrap gap-3">
                <Link href="/predictions">
                  <Button variant="primary">
                    Student Predictions
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </Link>
                <Link href="/upload">
                  <Button variant="outline">Upload CSV Batch</Button>
                </Link>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Service Diagnostics</CardTitle>
              <CardDescription>
                Live telemetry from FastAPI <code className="font-mono">/api/v1/health</code>
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                <span className="text-slate-500">Service Name</span>
                <span className="font-medium text-slate-900">
                  {health?.service ?? "Unavailable"}
                </span>
              </div>
              <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                <span className="text-slate-500">Status</span>
                <Badge variant={health?.status === "healthy" ? "success" : "danger"}>
                  {health?.status ?? "unreachable"}
                </Badge>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">API Base URL</span>
                <span className="font-mono text-xs text-slate-700">
                  {getApiBaseUrl()}
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
