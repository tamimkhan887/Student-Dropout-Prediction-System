import { Info } from "lucide-react";

export function DecisionSupportNotice() {
  return (
    <div
      role="note"
      className="flex items-start gap-3 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-sm text-indigo-950"
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-700" aria-hidden="true" />
      <p>
        <strong>Decision-Support Notice:</strong> Predictions are decision-support
        estimates, not definitive judgments about a student&apos;s academic future.
        Human review is required.
      </p>
    </div>
  );
}
