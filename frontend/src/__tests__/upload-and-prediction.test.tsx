import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import PredictionDetailPage from "@/app/predictions/[id]/page";
import UploadDatasetPage from "@/app/upload/page";
import { ApiClientError } from "@/lib/api/client";
import * as predictionsApi from "@/lib/api/predictions";
import * as uploadsApi from "@/lib/api/uploads";

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "pred-123" }),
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

describe("CSV Upload & Prediction Details Workflows", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("displays selected CSV file info and validation summary after upload", async () => {
    vi.spyOn(uploadsApi, "uploadCsvWithProgress").mockResolvedValueOnce({
      id: "up-1",
      uploader: "usr-1",
      original_filename: "cohort.csv",
      upload_timestamp: "2026-12-13T12:00:00Z",
      validation_status: "valid",
      processing_summary: {
        total_rows: 2,
        accepted_rows: 1,
        rejected_rows: 1,
        missing_columns: [],
        high_risk_count: 1,
        medium_risk_count: 0,
        low_risk_count: 0,
        row_errors: [
          {
            row_number: 2,
            student_reference: "bad",
            course_reference: "AAA-2014J",
            errors: ["Invalid integer for 'id_student'."],
          },
        ],
        prediction_ids: ["pred-1"],
      },
    });
    vi.spyOn(uploadsApi, "fetchUploadResults").mockResolvedValueOnce({
      upload_id: "up-1",
      total: 1,
      page: 1,
      page_size: 50,
      items: [
        {
          id: "pred-1",
          student_reference: "1001",
          course_reference: "AAA-2014J",
          model_version: "1.0.0",
          predicted_probability: 0.72,
          risk_category: "High Risk",
          prediction_timestamp: "2026-12-13T12:00:00Z",
          top_contributing_factors: [
            {
              feature: "last_active_day",
              display_name: "Last Active Day in VLE",
              value: 10,
              shap_value: 0.55,
              direction: "increases_risk",
            },
          ],
        },
      ],
    });

    render(<UploadDatasetPage />);

    const file = new File(["id_student\n1001\n"], "cohort.csv", {
      type: "text/csv",
    });
    const input = screen.getByLabelText("Select CSV dataset file");
    fireEvent.change(input, { target: { files: [file] } });

    expect(screen.getByText("cohort.csv")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Upload & Run Predictions" }));

    await waitFor(() => {
      expect(screen.getByText("Processing Summary")).toBeInTheDocument();
      expect(screen.getByText("Rejected Row Validation Errors")).toBeInTheDocument();
      expect(screen.getByText("Invalid integer for 'id_student'.")).toBeInTheDocument();
      expect(screen.getByText("1001")).toBeInTheDocument();
    });
  });

  it("renders SHAP prediction detail and handles 404 unavailable record", async () => {
    vi.spyOn(predictionsApi, "fetchPredictionDetail").mockResolvedValueOnce({
      id: "pred-123",
      student_reference: "5001",
      course_reference: "AAA-2014J",
      model_version: "1.0.0",
      algorithm: "xgboost",
      operating_threshold: 0.36,
      predicted_probability: 0.81,
      risk_category: "High Risk",
      prediction_timestamp: "2026-12-13T12:00:00Z",
      top_contributing_factors: [
        {
          feature: "last_active_day",
          display_name: "Last Active Day in VLE",
          value: 5,
          shap_value: 0.62,
          direction: "increases_risk",
        },
      ],
      positive_risk_factors: [
        {
          feature: "last_active_day",
          display_name: "Last Active Day in VLE",
          value: 5,
          shap_value: 0.62,
          direction: "increases_risk",
        },
      ],
      negative_risk_factors: [],
    });

    const { unmount } = render(<PredictionDetailPage />);
    expect(await screen.findByText("5001")).toBeInTheDocument();
    expect(screen.getByText("81.0%")).toBeInTheDocument();
    expect(screen.getByText("Last Active Day in VLE")).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(
      "Human review is required."
    );
    unmount();

    vi.spyOn(predictionsApi, "fetchPredictionDetail").mockRejectedValueOnce(
      new ApiClientError("Not found", 404, "PREDICTION_NOT_FOUND")
    );
    render(<PredictionDetailPage />);
    expect(
      await screen.findByText("Prediction Record Unavailable")
    ).toBeInTheDocument();
  });
});
