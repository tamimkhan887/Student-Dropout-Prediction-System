import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import DatasetDashboardDetailPage from "@/app/dashboard/datasets/[datasetId]/page";
import HomeDatasetLibraryPage from "@/app/page";
import * as dashboardApi from "@/lib/api/dashboard";
import * as uploadsApi from "@/lib/api/uploads";
import type { DashboardSummaryResponse } from "@/types/api";

const { pushMock } = vi.hoisted(() => ({
  pushMock: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useParams: () => ({ datasetId: "up-101" }),
  useRouter: () => ({
    push: pushMock,
    replace: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 600, height: 300 }}>{children}</div>
    ),
  };
});

const MOCK_SUMMARY: DashboardSummaryResponse = {
  total_analyzed: 12,
  high_risk_count: 3,
  medium_risk_count: 4,
  low_risk_count: 5,
  avg_withdrawal_probability: 0.41,
  risk_distribution: [
    { risk_category: "Low Risk", count: 5, percentage: 41.67 },
    { risk_category: "Medium Risk", count: 4, percentage: 33.33 },
    { risk_category: "High Risk", count: 3, percentage: 25.0 },
  ],
  probability_histogram: [{ bin_label: "0–10%", count: 2 }],
  course_comparison: [
    {
      course_reference: "GP",
      total: 12,
      low_risk: 5,
      medium_risk: 4,
      high_risk: 3,
      avg_probability: 0.41,
    },
  ],
  tier_metrics: [
    {
      risk_category: "High Risk",
      record_count: 3,
      avg_total_clicks: 30,
      avg_active_days: 3,
      avg_mean_score: 45,
      avg_completion_rate: 0.5,
    },
  ],
  engagement_summary: {
    records_with_metrics: 12,
    avg_total_clicks: 150,
    avg_active_days: 12,
  },
  assessment_summary: {
    records_with_metrics: 12,
    avg_mean_score: 72,
    avg_completion_rate: 0.8,
  },
  recent_predictions: [
    {
      id: "pred-1",
      student_reference: "9001",
      course_reference: "GP",
      model_version: "2.0.0",
      predicted_probability: 0.78,
      risk_category: "High Risk",
      prediction_timestamp: "2026-12-18T12:00:00Z",
    },
  ],
  available_courses: ["GP"],
};

describe("Dataset Library & Dataset Dashboard Workflows", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
  });

  it("renders dataset dashboard KPIs and recent predictions from backend", async () => {
    const metaSpy = vi
      .spyOn(uploadsApi, "fetchUploadMetadata")
      .mockResolvedValueOnce({
        id: "up-101",
        uploader: "usr-1",
        original_filename: "std_1.csv",
        upload_timestamp: "2026-12-18T12:00:00Z",
        validation_status: "valid",
        processing_summary: {
          total_rows: 12,
          accepted_rows: 12,
          rejected_rows: 0,
          missing_columns: [],
          high_risk_count: 3,
          medium_risk_count: 4,
          low_risk_count: 5,
          row_errors: [],
          prediction_ids: [],
        },
      });
    const dashSpy = vi
      .spyOn(dashboardApi, "fetchDashboardSummary")
      .mockResolvedValueOnce(MOCK_SUMMARY);

    render(<DatasetDashboardDetailPage />);

    expect(await screen.findByText("std_1.csv")).toBeInTheDocument();
    expect(screen.getByText("Total Students")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("9001")).toBeInTheDocument();
    expect(metaSpy).toHaveBeenCalledWith("up-101");
    expect(dashSpy).toHaveBeenCalledWith({ uploadId: "up-101" });
  });

  it("renders empty state and populated dataset cards on Home Dataset Library", async () => {
    vi.spyOn(uploadsApi, "fetchUserUploads")
      .mockResolvedValueOnce({ total: 0, items: [] })
      .mockResolvedValueOnce({
        total: 1,
        items: [
          {
            id: "up-101",
            uploader: "usr-1",
            original_filename: "std_1.csv",
            upload_timestamp: "2026-12-18T12:00:00Z",
            validation_status: "valid",
            processing_summary: {
              total_rows: 25,
              accepted_rows: 25,
              rejected_rows: 0,
              missing_columns: [],
              high_risk_count: 5,
              medium_risk_count: 10,
              low_risk_count: 10,
              row_errors: [],
              prediction_ids: [],
            },
          },
        ],
      });

    const { unmount } = render(<HomeDatasetLibraryPage />);
    expect(await screen.findByText("No datasets yet")).toBeInTheDocument();
    unmount();

    render(<HomeDatasetLibraryPage />);
    expect(await screen.findByText("std_1.csv")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /Open Dataset/i })
    ).toHaveAttribute("href", "/dashboard/datasets/up-101");
  });
});
