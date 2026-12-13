"use client";

import {
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import type { RiskCountItem } from "@/types/api";

const RISK_COLORS: Record<string, string> = {
  "Low Risk": "#10b981",
  "Medium Risk": "#f59e0b",
  "High Risk": "#f43f5e",
};

interface RiskDistributionChartProps {
  data: RiskCountItem[];
}

export function RiskDistributionChart({ data }: RiskDistributionChartProps) {
  const total = data.reduce((sum, item) => sum + item.count, 0);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Overall Withdrawal-Risk Distribution</CardTitle>
        <CardDescription>
          Share of analyzed student-course records by risk tier.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {total === 0 ? (
          <EmptyState
            title="No risk records yet"
            description="Risk distribution will appear once predictions are stored."
          />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data}
                  dataKey="count"
                  nameKey="risk_category"
                  cx="50%"
                  cy="50%"
                  innerRadius={58}
                  outerRadius={92}
                  paddingAngle={3}
                >
                  {data.map((entry) => (
                    <Cell
                      key={entry.risk_category}
                      fill={RISK_COLORS[entry.risk_category] ?? "#64748b"}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value) => [`${value} records`, "Count"]}
                />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
