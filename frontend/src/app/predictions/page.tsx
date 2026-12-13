import { Users } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";

export default function StudentPredictionsPage() {
  return (
    <EmptyState
      icon={<Users className="h-5 w-5" aria-hidden="true" />}
      title="Student Predictions Ready for Integration"
      description="Single-student risk prediction and interactive SHAP factor breakdown will connect to the FastAPI prediction endpoints in the next stage."
    />
  );
}
