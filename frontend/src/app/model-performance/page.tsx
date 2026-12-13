import { Activity } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";

export default function ModelPerformancePage() {
  return (
    <EmptyState
      icon={<Activity className="h-5 w-5" aria-hidden="true" />}
      title="Model Performance & Global SHAP"
      description="Evaluation metrics (ROC-AUC, PR-AUC, Recall), calibration curves, and global SHAP drivers will be displayed here from backend artifacts."
    />
  );
}
