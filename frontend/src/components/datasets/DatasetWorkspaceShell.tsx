"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import {
  Activity,
  ArrowLeft,
  FileSpreadsheet,
  LayoutDashboard,
  Menu,
  Upload,
  Users,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { fetchUploadMetadata } from "@/lib/api/uploads";
import type { UploadResponse } from "@/types/api";

interface DatasetWorkspaceShellProps {
  children: ReactNode;
}

export function DatasetWorkspaceShell({ children }: DatasetWorkspaceShellProps) {
  const params = useParams<{ datasetId: string }>();
  const pathname = usePathname();
  const datasetId = params?.datasetId ?? "";

  const [mobileOpen, setMobileOpen] = useState(false);
  const [dataset, setDataset] = useState<UploadResponse | null>(null);

  useEffect(() => {
    if (!datasetId) return;
    let active = true;
    fetchUploadMetadata(datasetId)
      .then((res) => {
        if (active) setDataset(res);
      })
      .catch(() => {
        if (active) setDataset(null);
      });
    return () => {
      active = false;
    };
  }, [datasetId]);

  const baseHref = `/dashboard/datasets/${encodeURIComponent(datasetId)}`;
  const navItems = [
    {
      label: "Dashboard",
      href: baseHref,
      icon: LayoutDashboard,
      match: (path: string) => path === baseHref,
    },
    {
      label: "Student Predictions",
      href: `${baseHref}/predictions`,
      icon: Users,
      match: (path: string) => path.startsWith(`${baseHref}/predictions`),
    },
    {
      label: "Upload New Dataset",
      href: `${baseHref}/upload`,
      icon: Upload,
      match: (path: string) => path.startsWith(`${baseHref}/upload`),
    },
    {
      label: "Model Performance",
      href: `${baseHref}/performance`,
      icon: Activity,
      match: (path: string) => path.startsWith(`${baseHref}/performance`),
    },
  ];

  const sidebarBody = (
    <div className="flex h-full flex-col justify-between bg-white">
      <div>
        <div className="border-b border-slate-200 px-5 py-4">
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Dataset Library
          </Link>

          <div className="mt-3 flex items-start gap-2.5">
            <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-slate-900">
                {dataset?.original_filename ?? "Selected Dataset"}
              </p>
              <div className="mt-1 flex items-center gap-2">
                {dataset ? (
                  <Badge
                    variant={
                      dataset.validation_status === "valid" ? "success" : "danger"
                    }
                  >
                    {dataset.validation_status === "valid"
                      ? "Processed"
                      : "Invalid"}
                  </Badge>
                ) : (
                  <span className="text-[11px] text-slate-400">
                    Loading metadata...
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>

        <nav aria-label="Dataset navigation" className="space-y-1 p-3">
          {navItems.map((item) => {
            const active = item.match(pathname);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                aria-current={active ? "page" : undefined}
                className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-indigo-50 text-indigo-700 ring-1 ring-inset ring-indigo-200"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    active ? "text-indigo-600" : "text-slate-400"
                  }`}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-slate-200 p-4 text-[11px] text-slate-500">
        <p className="font-semibold text-slate-700">Decision Support Only</p>
        <p className="mt-0.5">
          SHAP attributions explain model associations, not causation.
        </p>
      </div>
    </div>
  );

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-7xl">
      {/* Desktop persistent vertical sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block">
        <div className="sticky top-16 h-[calc(100vh-4rem)] overflow-y-auto">
          {sidebarBody}
        </div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen ? (
        <div
          className="fixed inset-0 z-40 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Dataset navigation"
        >
          <div
            className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-50 flex w-72 max-w-[85vw] flex-col border-r border-slate-200 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <span className="text-sm font-semibold text-slate-900">
                Dataset Menu
              </span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close dataset menu"
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto">{sidebarBody}</div>
          </div>
        </div>
      ) : null}

      {/* Main content area */}
      <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8">
        <div className="mb-4 flex items-center justify-between lg:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-xs"
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
            Dataset Menu
          </button>
          <span className="truncate text-xs font-medium text-slate-500">
            {dataset?.original_filename ?? ""}
          </span>
        </div>
        {children}
      </main>
    </div>
  );
}
