import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/Button";

interface ErrorAlertProps {
  title?: string;
  message: string;
  errorCode?: string;
  onRetry?: () => void;
}

export function ErrorAlert({
  title = "Unable to complete request",
  message,
  errorCode,
  onRetry,
}: ErrorAlertProps) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-900 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold">
            {title}
            {errorCode ? (
              <span className="ml-2 font-mono text-xs font-normal text-rose-700">
                [{errorCode}]
              </span>
            ) : null}
          </p>
          <p className="mt-0.5 text-sm text-rose-800">{message}</p>
        </div>
      </div>
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry} className="shrink-0">
          Retry
        </Button>
      ) : null}
    </div>
  );
}
