import { betterAuth } from "better-auth";
import { mongodbAdapter } from "better-auth/adapters/mongodb";
import { getMongoDb } from "@/lib/mongodb";

export const auth = betterAuth({
  database: mongodbAdapter(getMongoDb()),
  secret:
    process.env.BETTER_AUTH_SECRET ||
    process.env.JWT_SECRET_KEY ||
    "dev-only-better-auth-secret-change-in-production",
  baseURL: process.env.BETTER_AUTH_URL || "http://localhost:3000",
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
