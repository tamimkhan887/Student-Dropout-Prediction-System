import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import DashboardPage from "@/app/page";
import { ApiClientError } from "@/lib/api/client";
import * as dashboardApi from "@/lib/api/dashboard";
import type { DashboardSummaryResponse } from "@/types/api";

const { signInEmailMock } = vi.hoisted(() => ({
  signInEmailMock: vi.fn(),
}));

vi.mock("@/lib/auth-client", () => ({
  signIn: { email: signInEmailMock },
  signUp: { email: vi.fn() },
  signOut: vi.fn(),
  useSession: () => ({ data: null, isPending: false }),
}));

// Mock Recharts ResponsiveContainer for jsdom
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
      course_reference: "AAA-2014J",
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
      course_reference: "AAA-2014J",
      model_version: "1.0.0",
      predicted_probability: 0.78,
      risk_category: "High Risk",
      prediction_timestamp: "2026-12-13T12:00:00Z",
    },
  ],
  available_courses: ["AAA-2014J"],
};

describe("Dashboard & Staff Login Workflow", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    signInEmailMock.mockReset();
  });

  it("shows login form on 401 and renders dashboard metrics after sign-in", async () => {
    const dashSpy = vi
      .spyOn(dashboardApi, "fetchDashboardSummary")
      .mockRejectedValueOnce(
        new ApiClientError("Authentication required.", 401, "AUTHENTICATION_ERROR")
      )
      .mockResolvedValueOnce(MOCK_SUMMARY);

    signInEmailMock.mockResolvedValueOnce({ data: { user: { id: "usr-1" } }, error: null });

    render(<DashboardPage />);

    expect(await screen.findByText("Staff Sign-In Required")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("University Email"), {
      target: { value: "advisor@university.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "AdvisorPass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In to Dashboard" }));

    await waitFor(() => {
      expect(signInEmailMock).toHaveBeenCalledWith({
        email: "advisor@university.edu",
        password: "AdvisorPass123!",
      });
      expect(dashSpy).toHaveBeenCalledTimes(2);
    });

    expect(await screen.findByText("Records Analyzed")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("9001")).toBeInTheDocument();
  });
});
