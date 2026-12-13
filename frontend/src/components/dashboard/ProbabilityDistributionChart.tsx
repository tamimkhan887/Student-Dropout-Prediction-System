"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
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
import type { ProbabilityBinItem } from "@/types/api";

interface ProbabilityDistributionChartProps {
  data: ProbabilityBinItem[];
}

export function ProbabilityDistributionChart({
  data,
}: ProbabilityDistributionChartProps) {
  const hasData = data.some((d) => d.count > 0);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Withdrawal Probability Distribution</CardTitle>
        <CardDescription>
          Histogram of predicted withdrawal probabilities across 10% bins.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!hasData ? (
          <EmptyState
            title="No probability distribution yet"
            description="Run predictions to visualize probability spread."
          />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bin_label" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar
                  dataKey="count"
                  name="Enrollments"
                  fill="#4338ca"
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
