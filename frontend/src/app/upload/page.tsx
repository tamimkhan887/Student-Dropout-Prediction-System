import { Upload } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";

export default function UploadDatasetPage() {
  return (
    <EmptyState
      icon={<Upload className="h-5 w-5" aria-hidden="true" />}
      title="Batch CSV Upload Ready for Integration"
      description="Upload student-course CSV files for schema validation and batch withdrawal risk scoring once the upload endpoint is wired."
    />
  );
}
