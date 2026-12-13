import { History } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";

export default function PredictionHistoryPage() {
  return (
    <EmptyState
      icon={<History className="h-5 w-5" aria-hidden="true" />}
      title="No Prediction History Loaded"
      description="Historical predictions and persisted SHAP explanations from MongoDB will appear here."
    />
  );
}
