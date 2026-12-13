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

interface StudentEngagementChartProps {
  data: TierMetricSummary[];
}

export function StudentEngagementChart({ data }: StudentEngagementChartProps) {
  const chartData = data
    .filter((d) => d.avg_total_clicks !== null || d.avg_active_days !== null)
    .map((d) => ({
      risk_category: d.risk_category,
      avg_total_clicks: Number((d.avg_total_clicks ?? 0).toFixed(1)),
      avg_active_days: Number((d.avg_active_days ?? 0).toFixed(1)),
    }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>Student VLE Engagement by Risk Tier</CardTitle>
        <CardDescription>
          Average total VLE clicks and active learning days by risk category.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {chartData.length === 0 ? (
          <EmptyState
            title="No engagement metrics recorded"
            description="Predictions with VLE engagement summary metrics will populate this chart."
          />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="risk_category" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar
                  dataKey="avg_total_clicks"
                  name="Avg VLE Clicks"
                  fill="#6366f1"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="avg_active_days"
                  name="Avg Active Days"
                  fill="#f59e0b"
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
