import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClientError, apiRequest } from "@/lib/api/client";

describe("API client error handling", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("parses structured FastAPI ErrorResponse", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error_code: "AUTHENTICATION_ERROR",
          message: "Invalid email or password.",
          path: "/api/v1/auth/login",
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    );

    await expect(apiRequest("/auth/login", { method: "POST" })).rejects.toMatchObject({
      name: "ApiClientError",
      status: 401,
      errorCode: "AUTHENTICATION_ERROR",
      message: "Invalid email or password.",
    });
  });

  it("wraps network failures in ApiClientError", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("Connection refused"));

    try {
      await apiRequest("/health");
      expect.unreachable("Should have thrown ApiClientError");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiClientError);
      expect((err as ApiClientError).errorCode).toBe("NETWORK_ERROR");
      expect((err as ApiClientError).status).toBe(0);
    }
  });
});
