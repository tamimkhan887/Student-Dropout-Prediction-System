"use client";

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
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import type { TierMetricSummary } from "@/types/api";

interface AcademicPerformanceChartProps {
  data: TierMetricSummary[];
}

export function AcademicPerformanceChart({
  data,
}: AcademicPerformanceChartProps) {
  const chartData = data
    .filter((d) => d.avg_mean_score !== null || d.avg_completion_rate !== null)
    .map((d) => ({
      risk_category: d.risk_category,
      mean_score: d.avg_mean_score ?? 0,
      completion_pct:
        d.avg_completion_rate !== null
          ? Number((d.avg_completion_rate * 100).toFixed(1))
          : 0,
    }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>Academic Performance by Risk Tier</CardTitle>
        <CardDescription>
          Average assessment score and completion rate (%) across risk levels.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {chartData.length === 0 ? (
          <EmptyState
            title="No assessment metrics recorded"
            description="Predictions with assessment summary metrics will populate this chart."
          />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="risk_category" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar
                  dataKey="mean_score"
                  name="Mean Score"
                  fill="#0ea5e9"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="completion_pct"
                  name="Completion Rate (%)"
                  fill="#10b981"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
