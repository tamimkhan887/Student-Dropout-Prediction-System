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
import type { CourseRiskComparisonItem } from "@/types/api";

interface RiskCategoryComparisonChartProps {
  data: CourseRiskComparisonItem[];
}

export function RiskCategoryComparisonChart({
  data,
}: RiskCategoryComparisonChartProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Risk Category Comparison Across Courses</CardTitle>
        <CardDescription>
          Stacked breakdown of Low, Medium, and High Risk enrollments per course.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {data.length === 0 ? (
          <EmptyState
            title="No course comparison data"
            description="Course-level risk breakdowns will appear once predictions exist."
          />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="course_reference" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="low_risk" stackId="risk" name="Low Risk" fill="#10b981" />
                <Bar dataKey="medium_risk" stackId="risk" name="Medium Risk" fill="#f59e0b" />
                <Bar dataKey="high_risk" stackId="risk" name="High Risk" fill="#f43f5e" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
