"use client";

import { ErrorAlert } from "@/components/ui/ErrorAlert";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="py-10">
      <ErrorAlert
        title="An unexpected interface error occurred"
        message={error.message || "Please try reloading the page."}
        onRetry={reset}
      />
    </div>
  );
}
