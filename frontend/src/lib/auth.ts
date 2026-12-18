import { betterAuth } from "better-auth";
import { mongodbAdapter } from "better-auth/adapters/mongodb";
import { getMongoDb } from "@/lib/mongodb";

function resolveBaseUrl(): string | undefined {
  const candidates = [
    process.env.BETTER_AUTH_URL,
    process.env.VERCEL_PROJECT_PRODUCTION_URL
      ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
      : undefined,
    process.env.VERCEL_URL ? `https://${process.env.VERCEL_URL}` : undefined,
    "http://localhost:3000",
  ];
  for (const raw of candidates) {
    if (!raw) continue;
    try {
      return new URL(raw.trim()).origin;
    } catch {
      continue;
    }
  }
  return undefined;
}

const baseURL = resolveBaseUrl();

const trustedOrigins = Array.from(
  new Set(
    [
      "http://localhost:3000",
      "https://student-dropout-prediction-system-one.vercel.app",
      baseURL,
    ].filter((v): v is string => Boolean(v))
  )
);

export const auth = betterAuth({
  database: mongodbAdapter(getMongoDb()),
  secret:
    process.env.BETTER_AUTH_SECRET ||
    process.env.JWT_SECRET_KEY ||
    "dev-only-better-auth-secret-change-in-production",
  baseURL,
  trustedOrigins,
  emailAndPassword: {
    enabled: true,
    minPasswordLength: 8,
  },
  user: {
    additionalFields: {
      role: {
        type: "string",
        required: false,
        defaultValue: "Academic Staff",
        input: false,
      },
    },
  },
});
