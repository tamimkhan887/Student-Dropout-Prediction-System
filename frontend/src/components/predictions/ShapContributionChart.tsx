"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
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
import type { ContributingFactor } from "@/types/api";

interface ShapContributionChartProps {
  factors: ContributingFactor[];
}

export function ShapContributionChart({ factors }: ShapContributionChartProps) {
  const chartData = [...factors]
    .slice(0, 10)
    .reverse()
    .map((f) => ({
      name: f.display_name,
      shap_value: Number(f.shap_value.toFixed(4)),
      value: f.value,
    }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>SHAP Feature Contribution Visualization</CardTitle>
        <CardDescription>
          Positive values (rose) push the prediction toward higher withdrawal risk;
          negative values (emerald) push toward lower risk.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {chartData.length === 0 ? (
          <EmptyState
            title="No SHAP contributions recorded"
            description="No feature contribution data is available for this prediction."
          />
        ) : (
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={chartData}
                layout="vertical"
                margin={{ top: 8, right: 24, left: 16, bottom: 8 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={185}
                  tick={{ fontSize: 11 }}
                />
                <ReferenceLine x={0} stroke="#475569" />
                <Tooltip
                  formatter={(val) => [Number(val).toFixed(4), "SHAP Impact"]}
                />
                <Bar dataKey="shap_value" radius={[0, 4, 4, 0]}>
                  {chartData.map((entry, idx) => (
                    <Cell
                      key={`${entry.name}-${idx}`}
                      fill={entry.shap_value >= 0 ? "#f43f5e" : "#10b981"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
