"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { GraduationCap } from "lucide-react";

interface AuthLayoutProps {
  mode: "login" | "register";
  title: string;
  subtitle: string;
  children: ReactNode;
}

export function AuthLayout({ mode, title, subtitle, children }: AuthLayoutProps) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-gradient-to-br from-slate-950 via-indigo-950 to-slate-900 px-4 py-10 sm:px-6">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-24 -top-24 h-96 w-96 rounded-full bg-indigo-500/20 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 -right-24 h-96 w-96 rounded-full bg-violet-500/15 blur-3xl"
      />

      <div className="relative z-10 w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500/20 text-indigo-300 ring-1 ring-indigo-400/40">
            <GraduationCap className="h-6 w-6" />
          </div>
          <p className="text-base font-semibold tracking-tight text-white">
            Student Early Alert
          </p>
          <p className="text-xs text-indigo-200/80">
            AI Dropout Risk Prediction System
          </p>
        </div>

        <div className="rounded-2xl border border-white/15 bg-white p-7 shadow-2xl shadow-slate-950/50 sm:p-9">
          <div className="mb-7 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
            <Link
              href="/login"
              className={`rounded-lg py-2 text-center text-sm font-semibold transition-all ${
                mode === "login"
                  ? "bg-white text-slate-900 shadow-xs"
                  : "text-slate-500 hover:text-slate-800"
              }`}
            >
              Sign In
            </Link>
            <Link
              href="/register"
              className={`rounded-lg py-2 text-center text-sm font-semibold transition-all ${
                mode === "register"
                  ? "bg-white text-slate-900 shadow-xs"
                  : "text-slate-500 hover:text-slate-800"
              }`}
            >
              Create Account
            </Link>
          </div>

          <div className="mb-6">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              {title}
            </h1>
            <p className="mt-1.5 text-sm text-slate-500">{subtitle}</p>
          </div>

          {children}
        </div>

        <p className="mt-6 text-center text-xs text-slate-400">
          Decision-support estimates only. Human academic review is required.
        </p>
      </div>
    </div>
  );
}
