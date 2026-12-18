"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  KeyRound,
  RotateCcw,
  Sliders,
  User,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { ApiClientError } from "@/lib/api/client";
import {
  fetchRiskPreferences,
  updateRiskPreferences,
} from "@/lib/api/auth";
import { authClient, useSession } from "@/lib/auth-client";

const DEFAULT_MEDIUM = 0.46;
const DEFAULT_HIGH = 0.7;

export default function SettingsPage() {
  const router = useRouter();
  const { data: session } = useSession();

  // Profile name state
  const [nameInput, setNameInput] = useState<string | null>(null);
  const displayedName = nameInput ?? session?.user?.name ?? "";
  const [savingName, setSavingName] = useState(false);
  const [nameFeedback, setNameFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Password state
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);
  const [passwordFeedback, setPasswordFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Risk threshold state
  const [mediumThreshold, setMediumThreshold] = useState(DEFAULT_MEDIUM);
  const [highThreshold, setHighThreshold] = useState(DEFAULT_HIGH);
  const [savingThresholds, setSavingThresholds] = useState(false);
  const [thresholdFeedback, setThresholdFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    fetchRiskPreferences()
      .then((prefs) => {
        if (!active) return;
        setMediumThreshold(prefs.medium_risk_threshold);
        setHighThreshold(prefs.high_risk_threshold);
      })
      .catch(() => {
        // Keep defaults if preferences endpoint is unavailable
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSaveName = async (e: FormEvent) => {
    e.preventDefault();
    setNameFeedback(null);
    const trimmed = displayedName.trim();
    if (trimmed.length < 2) {
      setNameFeedback({
        type: "error",
        text: "Name must be at least 2 characters long.",
      });
      return;
    }

    setSavingName(true);
    try {
      const { error } = await authClient.updateUser({ name: trimmed });
      if (error) {
        setNameFeedback({
          type: "error",
          text: error.message ?? "Unable to update profile name.",
        });
        return;
      }
      setNameFeedback({
        type: "success",
        text: "Profile name updated successfully.",
      });
      router.refresh();
    } catch (err) {
      setNameFeedback({
        type: "error",
        text:
          err instanceof Error ? err.message : "Unable to update profile name.",
      });
    } finally {
      setSavingName(false);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    setPasswordFeedback(null);

    if (!currentPassword || !newPassword) {
      setPasswordFeedback({
        type: "error",
        text: "Please enter both your current and new password.",
      });
      return;
    }

    if (newPassword.length < 8) {
      setPasswordFeedback({
        type: "error",
        text: "New password must be at least 8 characters long.",
      });
      return;
    }

    if (newPassword !== confirmPassword) {
      setPasswordFeedback({
        type: "error",
        text: "New passwords do not match.",
      });
      return;
    }

    setSavingPassword(true);
    try {
      const { error } = await authClient.changePassword({
        currentPassword,
        newPassword,
        revokeOtherSessions: false,
      });
      if (error) {
        setPasswordFeedback({
          type: "error",
          text: error.message ?? "Failed to update password.",
        });
        return;
      }
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPasswordFeedback({
        type: "success",
        text: "Password updated successfully.",
      });
    } catch (err) {
      setPasswordFeedback({
        type: "error",
        text:
          err instanceof Error ? err.message : "Failed to update password.",
      });
    } finally {
      setSavingPassword(false);
    }
  };

  const handleSaveThresholds = async (e: FormEvent) => {
    e.preventDefault();
    setThresholdFeedback(null);

    if (mediumThreshold >= highThreshold) {
      setThresholdFeedback({
        type: "error",
        text: "Medium risk cutoff must be strictly lower than High risk cutoff.",
      });
      return;
    }

    setSavingThresholds(true);
    try {
      const saved = await updateRiskPreferences({
        medium_risk_threshold: Number(mediumThreshold),
        high_risk_threshold: Number(highThreshold),
      });
      setMediumThreshold(saved.medium_risk_threshold);
      setHighThreshold(saved.high_risk_threshold);
      setThresholdFeedback({
        type: "success",
        text: "Risk thresholds saved. Future CSV uploads will use these boundaries.",
      });
    } catch (err) {
      setThresholdFeedback({
        type: "error",
        text:
          err instanceof ApiClientError
            ? err.message
            : "Failed to save risk thresholds.",
      });
    } finally {
      setSavingThresholds(false);
    }
  };

  const handleResetThresholds = () => {
    setMediumThreshold(DEFAULT_MEDIUM);
    setHighThreshold(DEFAULT_HIGH);
    setThresholdFeedback(null);
  };

  const renderFeedback = (
    feedback: { type: "success" | "error"; text: string } | null
  ) => {
    if (!feedback) return null;
    const isSuccess = feedback.type === "success";
    return (
      <div
        role={isSuccess ? "status" : "alert"}
        className={`flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-medium ${
          isSuccess
            ? "border-emerald-200 bg-emerald-50 text-emerald-700"
            : "border-rose-200 bg-rose-50 text-rose-700"
        }`}
      >
        {isSuccess ? (
          <CheckCircle2 className="h-4 w-4 shrink-0" />
        ) : (
          <AlertCircle className="h-4 w-4 shrink-0" />
        )}
        <span>{feedback.text}</span>
      </div>
    );
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Profile &amp; Settings
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Manage your staff profile, account password, and dropout risk
          classification thresholds.
        </p>
      </div>

      {/* 1. Profile Details (Edit Name) */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <User className="h-5 w-5 text-indigo-600" aria-hidden="true" />
              <CardTitle>Profile Information</CardTitle>
            </div>
            <Badge variant="neutral">
              {(session?.user as { role?: string } | undefined)?.role ??
                "Academic Staff"}
            </Badge>
          </div>
          <CardDescription>
            Update your display name shown across the DropoutAI workspace.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleSaveName(e)} className="space-y-4">
            {renderFeedback(nameFeedback)}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="profile-name"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  Full Name
                </label>
                <input
                  id="profile-name"
                  type="text"
                  required
                  value={displayedName}
                  onChange={(e) => setNameInput(e.target.value)}
                  placeholder="Dr. Jane Smith"
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>

              <div>
                <label
                  htmlFor="profile-email"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  Email Address
                </label>
                <input
                  id="profile-email"
                  type="email"
                  disabled
                  value={session?.user?.email ?? ""}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm text-slate-500"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <Button type="submit" isLoading={savingName}>
                Save Name
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* 2. Change Password */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <KeyRound className="h-5 w-5 text-indigo-600" aria-hidden="true" />
            <CardTitle>Change Password</CardTitle>
          </div>
          <CardDescription>
            Update your Better Auth password (minimum 8 characters).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => void handleChangePassword(e)}
            className="space-y-4"
          >
            {renderFeedback(passwordFeedback)}

            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label
                  htmlFor="current-password"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  Current Password
                </label>
                <input
                  id="current-password"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>

              <div>
                <label
                  htmlFor="new-password"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  New Password
                </label>
                <input
                  id="new-password"
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>

              <div>
                <label
                  htmlFor="confirm-new-password"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  Confirm New Password
                </label>
                <input
                  id="confirm-new-password"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <Button type="submit" isLoading={savingPassword}>
                Update Password
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* 3. Risk Threshold Configuration */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Sliders className="h-5 w-5 text-indigo-600" aria-hidden="true" />
            <CardTitle>Risk Threshold Configuration</CardTitle>
          </div>
          <CardDescription>
            Customize probability cutoffs used to classify students into Low,
            Medium, and High dropout risk tiers for your future CSV uploads.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => void handleSaveThresholds(e)}
            className="space-y-5"
          >
            {renderFeedback(thresholdFeedback)}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="medium-threshold"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  Medium Risk Cutoff (0.05 – 0.90)
                </label>
                <input
                  id="medium-threshold"
                  type="number"
                  step="0.01"
                  min="0.05"
                  max="0.90"
                  required
                  value={mediumThreshold}
                  onChange={(e) => setMediumThreshold(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>

              <div>
                <label
                  htmlFor="high-threshold"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  High Risk Cutoff (0.10 – 0.95)
                </label>
                <input
                  id="high-threshold"
                  type="number"
                  step="0.01"
                  min="0.10"
                  max="0.95"
                  required
                  value={highThreshold}
                  onChange={(e) => setHighThreshold(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3 rounded-xl bg-slate-50 p-3.5 text-center text-xs">
              <div>
                <Badge variant="success">Low Risk</Badge>
                <p className="mt-1.5 font-mono text-slate-600">
                  &lt; {(mediumThreshold * 100).toFixed(0)}%
                </p>
              </div>
              <div>
                <Badge variant="warning">Medium Risk</Badge>
                <p className="mt-1.5 font-mono text-slate-600">
                  {(mediumThreshold * 100).toFixed(0)}% –{" "}
                  {(highThreshold * 100).toFixed(0)}%
                </p>
              </div>
              <div>
                <Badge variant="danger">High Risk</Badge>
                <p className="mt-1.5 font-mono text-slate-600">
                  &ge; {(highThreshold * 100).toFixed(0)}%
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleResetThresholds}
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Reset to Defaults (0.46 / 0.70)
              </Button>
              <Button type="submit" isLoading={savingThresholds}>
                Save Risk Thresholds
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
