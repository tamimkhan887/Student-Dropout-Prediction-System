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
