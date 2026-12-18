import { apiRequest } from "@/lib/api/client";
import type { TokenResponse, UserResponse } from "@/types/api";

export async function loginStaff(
  email: string,
  password: string
): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/auth/login", {
    method: "POST",
    body: { email, password },
  });
}

export async function logoutStaff(): Promise<void> {
  await apiRequest("/auth/logout", { method: "POST" });
}

export async function fetchCurrentUser(): Promise<UserResponse> {
  return apiRequest<UserResponse>("/auth/me", { method: "GET" });
}

export interface RiskThresholdPreferences {
  medium_risk_threshold: number;
  high_risk_threshold: number;
}

export async function fetchRiskPreferences(): Promise<RiskThresholdPreferences> {
  return apiRequest<RiskThresholdPreferences>("/auth/preferences", {
    method: "GET",
  });
}

export async function updateRiskPreferences(
  payload: RiskThresholdPreferences
): Promise<RiskThresholdPreferences> {
  return apiRequest<RiskThresholdPreferences>("/auth/preferences", {
    method: "PUT",
    body: payload,
  });
}
