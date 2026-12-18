export type UserRole = "Admin" | "Academic Staff";

export type RiskCategory = "Low Risk" | "Medium Risk" | "High Risk";

export interface ApiErrorResponse {
  error_code: string;
  message: string;
  path: string;
  details?: unknown;
  timestamp?: string;
}

export interface HealthResponse {
  status: "healthy" | "degraded";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface UserResponse {
  user_id: string;
  name: string;
  email: string;
  role: UserRole;
  account_status: "active" | "inactive" | "suspended";
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: UserResponse;
}

export interface ContributingFactor {
  feature: string;
  display_name: string;
  value: string | number | boolean | null;
  shap_value: number;
  direction: "increases_risk" | "decreases_risk";
}

export interface PredictionResult {
  student_course: {
    id_student: number;
    code_module: string;
    code_presentation: string;
  };
  withdrawal_probability: number;
  predicted_class: 0 | 1;
  risk_category: RiskCategory;
  operating_threshold: number;
  model_version: string;
  algorithm: string;
  top_contributing_factors: ContributingFactor[];
  positive_risk_factors: ContributingFactor[];
  negative_risk_factors: ContributingFactor[];
  inference_time_ms: number;
}

export interface RiskCountItem {
  risk_category: RiskCategory;
  count: number;
  percentage: number;
}

export interface ProbabilityBinItem {
  bin_label: string;
  count: number;
}

export interface CourseRiskComparisonItem {
  course_reference: string;
  total: number;
  low_risk: number;
  medium_risk: number;
  high_risk: number;
  avg_probability: number;
}

export interface TierMetricSummary {
  risk_category: RiskCategory;
  record_count: number;
  avg_total_clicks: number | null;
  avg_active_days: number | null;
  avg_mean_score: number | null;
  avg_completion_rate: number | null;
}

export interface RecentPredictionItem {
  id: string;
  student_reference: string;
  course_reference: string;
  model_version: string;
  predicted_probability: number;
  risk_category: RiskCategory;
  prediction_timestamp: string;
}

export interface DashboardSummaryResponse {
  total_analyzed: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  avg_withdrawal_probability: number | null;
  risk_distribution: RiskCountItem[];
  probability_histogram: ProbabilityBinItem[];
  course_comparison: CourseRiskComparisonItem[];
  tier_metrics: TierMetricSummary[];
  engagement_summary: {
    records_with_metrics: number;
    avg_total_clicks: number | null;
    avg_active_days: number | null;
  };
  assessment_summary: {
    records_with_metrics: number;
    avg_mean_score: number | null;
    avg_completion_rate: number | null;
  };
  recent_predictions: RecentPredictionItem[];
  available_courses: string[];
}

export interface RowValidationError {
  row_number: number;
  student_reference: string | null;
  course_reference: string | null;
  errors: string[];
}

export interface UploadProcessingSummary {
  total_rows: number;
  accepted_rows: number;
  rejected_rows: number;
  missing_columns: string[];
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  row_errors: RowValidationError[];
  prediction_ids: string[];
}

export interface UploadResponse {
  id: string;
  uploader: string;
  original_filename: string;
  upload_timestamp: string;
  validation_status: "pending" | "valid" | "invalid" | "failed";
  processing_summary: UploadProcessingSummary;
}

export interface UploadPredictionResultItem {
  id: string;
  student_reference: string;
  course_reference: string;
  model_version: string;
  predicted_probability: number;
  risk_category: RiskCategory;
  prediction_timestamp: string;
  top_contributing_factors: ContributingFactor[];
}

export interface UploadResultsResponse {
  upload_id: string;
  total: number;
  page: number;
  page_size: number;
  items: UploadPredictionResultItem[];
}

export interface UploadListResponse {
  total: number;
  items: UploadResponse[];
}

export interface PredictionDetailResponse {
  id: string;
  student_reference: string;
  course_reference: string;
  model_version: string;
  algorithm: string;
  operating_threshold: number;
  predicted_probability: number;
  risk_category: RiskCategory;
  prediction_timestamp: string;
  top_contributing_factors: ContributingFactor[];
  positive_risk_factors: ContributingFactor[];
  negative_risk_factors: ContributingFactor[];
}

export interface PredictionHistoryItem {
  id: string;
  student_reference: string;
  course_reference: string;
  model_version: string;
  predicted_probability: number;
  risk_category: RiskCategory;
  prediction_timestamp: string;
}

export interface PredictionHistoryResponse {
  total: number;
  page: number;
  page_size: number;
  available_courses: string[];
  items: PredictionHistoryItem[];
}

export interface ConfusionMatrixCounts {
  tn: number;
  fp: number;
  fn: number;
  tp: number;
}

export interface DetailedEvaluationMetrics {
  threshold: number;
  confusion_matrix: ConfusionMatrixCounts;
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
  roc_auc: number;
  pr_auc: number;
  brier_score: number;
}

export interface ModelEvaluationEntry {
  threshold_selection: {
    selected_threshold: number;
    val_fbeta_score: number;
    beta: number;
  };
  validation_metrics_at_tuned_threshold: DetailedEvaluationMetrics;
  test_metrics_at_default_0_50: DetailedEvaluationMetrics;
  test_metrics_at_tuned_threshold: DetailedEvaluationMetrics;
}

export interface ModelEvaluationSummaryResponse {
  selected_final_model: string;
  selected_operating_threshold: number;
  model_version: string;
  dataset_info: {
    cutoff_day: number;
    train_rows: number | null;
    val_rows: number | null;
    test_set_size: number;
    test_withdrawn_count: number;
    test_non_withdrawn_count: number;
  };
  models: Record<string, ModelEvaluationEntry>;
  global_shap_top_features: Array<{
    feature: string;
    display_name: string;
    mean_abs_shap: number;
  }>;
}
