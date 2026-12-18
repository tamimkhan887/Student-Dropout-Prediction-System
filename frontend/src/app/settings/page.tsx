import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { getApiBaseUrl } from "@/lib/api/client";

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>API & Environment Configuration</CardTitle>
          <CardDescription>
            Runtime configuration resolved from <code className="font-mono">NEXT_PUBLIC_API_BASE_URL</code>.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <span className="text-slate-500">Backend Base URL</span>
            <span className="font-mono text-xs text-slate-800">{getApiBaseUrl()}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-500">Risk Thresholds</span>
            <span className="text-slate-800">
              Low (&lt; 0.46) / Medium (0.46–0.70) / High (&ge; 0.70)
            </span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
