import type { LucideIcon } from "lucide-react";
import {
  Activity,
  History,
  LayoutDashboard,
  Settings,
  Upload,
  Users,
} from "lucide-react";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  description: string;
}

export const MAIN_NAV_ITEMS: NavItem[] = [
  {
    label: "Dashboard",
    href: "/",
    icon: LayoutDashboard,
    description: "Overview of system health and early-warning readiness",
  },
  {
    label: "Student Predictions",
    href: "/predictions",
    icon: Users,
    description: "Predict course withdrawal risk and inspect SHAP factors",
  },
  {
    label: "Upload Dataset",
    href: "/upload",
    icon: Upload,
    description: "Upload student-course CSV batches for risk scoring",
  },
  {
    label: "Prediction History",
    href: "/history",
    icon: History,
    description: "Review persisted predictions and past explanations",
  },
  {
    label: "Model Performance",
    href: "/model-performance",
    icon: Activity,
    description: "Evaluation metrics, calibration, and global SHAP drivers",
  },
  {
    label: "Settings",
    href: "/settings",
    icon: Settings,
    description: "API connection, threshold configuration, and session info",
  },
];
