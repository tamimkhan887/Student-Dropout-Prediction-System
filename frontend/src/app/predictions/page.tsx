"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowRight, Search } from "lucide-react";
import { DecisionSupportNotice } from "@/components/predictions/DecisionSupportNotice";
import { DatasetSelectorBar } from "@/components/uploads/DatasetSelectorBar";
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
import { ApiClientError } from "@/lib/api/client";
import { fetchPredictionHistory } from "@/lib/api/predictions";
import type { PredictionHistoryItem, RiskCategory } from "@/types/api";

const RISK_BADGE: Record<RiskCategory, BadgeVariant> = {
  "Low Risk": "success",
  "Medium Risk": "warning",
  "High Risk": "danger",
};

const COLUMNS: ColumnDef<PredictionHistoryItem>[] = [
  {
    key: "student",
    header: "Student Reference",
    render: (r) => (
      <span className="font-mono text-xs font-medium text-slate-900">
        {r.student_reference}
      </span>
    ),
  },
  {
    key: "course",
    header: "Course Reference",
    render: (r) => r.course_reference,
  },
  {
    key: "prob",
    header: "Withdrawal Probability",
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
    header: "Model Version",
    render: (r) => <span className="font-mono text-xs">v{r.model_version}</span>,
  },
  {
    key: "timestamp",
    header: "Prediction Timestamp",
    render: (r) =>
      new Date(r.prediction_timestamp).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      }),
  },
  {
    key: "action",
    header: "Explanation",
    render: (r) => (
      <Link
        href={`/predictions/${r.id}`}
        className="inline-flex items-center gap-1 text-xs font-medium text-indigo-700 hover:text-indigo-900"
      >
        Inspect SHAP
        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
      </Link>
    ),
  },
];

export default function StudentPredictionsPage() {
  const [items, setItems] = useState<PredictionHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(
    null
  );
  const [studentQuery, setStudentQuery] = useState("");
  const [uploadId, setUploadId] = useState("");

  useEffect(() => {
    let active = true;
    fetchPredictionHistory({ page: 1, pageSize: 15 })
      .then((res) => {
        if (active) {
          setItems(res.items);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError({
            message:
              err instanceof ApiClientError
                ? err.message
                : "Unable to load student predictions.",
            code: err instanceof ApiClientError ? err.errorCode : undefined,
          });
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const loadPredictions = async (
    nextUploadId: string,
    query: string
  ) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchPredictionHistory({
        page: 1,
        pageSize: 15,
        uploadId: nextUploadId || undefined,
        studentReference: query || undefined,
      });
      setItems(res.items);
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
  };

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    await loadPredictions(uploadId, studentQuery);
  };

  return (
    <div className="space-y-6">
      <DecisionSupportNotice />
      <DatasetSelectorBar
        selectedUploadId={uploadId}
        onSelectUpload={(nextId) => {
          setUploadId(nextId);
          void loadPredictions(nextId, studentQuery);
        }}
      />

      <Card>
        <CardHeader>
          <CardTitle>Student-Course Withdrawal Predictions</CardTitle>
          <CardDescription>
            Search by student reference and open individual SHAP explanations.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => void handleSearch(e)}
            className="flex flex-col gap-3 sm:flex-row sm:items-center"
          >
            <div className="relative flex-1">
              <Search
                className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="text"
                value={studentQuery}
                onChange={(e) => setStudentQuery(e.target.value)}
                placeholder="Search by student reference (e.g. 5001)..."
                aria-label="Search by student reference"
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-600 focus:outline-none"
              />
            </div>
            <Button type="submit">Search</Button>
            <Link href="/upload">
              <Button type="button" variant="outline">
                Upload New Batch
              </Button>
            </Link>
          </form>
        </CardContent>
      </Card>

      {error ? (
        <ErrorAlert
          title="Unable to load predictions"
          message={error.message}
          errorCode={error.code}
        />
      ) : loading ? (
        <LoadingState message="Fetching student-course predictions..." />
      ) : (
        <DataTable
          columns={COLUMNS}
          data={items}
          rowKey={(r) => r.id}
          emptyTitle="No student predictions found"
          emptyDescription="Upload a student-course CSV batch to generate predictions and SHAP explanations."
        />
      )}
    </div>
  );
}
