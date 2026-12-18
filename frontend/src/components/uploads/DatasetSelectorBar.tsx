"use client";

import { useEffect, useRef, useState } from "react";
import { FileSpreadsheet, Layers } from "lucide-react";
import { fetchUserUploads } from "@/lib/api/uploads";
import type { UploadResponse } from "@/types/api";

interface DatasetSelectorBarProps {
  selectedUploadId: string;
  onSelectUpload: (uploadId: string) => void;
  autoSelectLatest?: boolean;
}

export function DatasetSelectorBar({
  selectedUploadId,
  onSelectUpload,
  autoSelectLatest = true,
}: DatasetSelectorBarProps) {
  const [uploads, setUploads] = useState<UploadResponse[]>([]);
  const didAutoSelect = useRef(false);
  const onSelectRef = useRef(onSelectUpload);

  useEffect(() => {
    onSelectRef.current = onSelectUpload;
  }, [onSelectUpload]);

  useEffect(() => {
    let active = true;
    fetchUserUploads()
      .then((res) => {
        if (!active) return;
        const validUploads = res.items.filter(
          (u) => Number(u.processing_summary?.accepted_rows ?? 0) > 0
        );
        setUploads(validUploads);
        if (
          autoSelectLatest &&
          !didAutoSelect.current &&
          selectedUploadId === "" &&
          validUploads.length > 0
        ) {
          didAutoSelect.current = true;
          onSelectRef.current(validUploads[0].id);
        }
      })
      .catch(() => {
        // Ignore in isolated unit test environments
      });
    return () => {
      active = false;
    };
  }, [autoSelectLatest, selectedUploadId]);

  if (uploads.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
      <span className="mr-1 inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
        <Layers className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
        Dataset:
      </span>

      <button
        type="button"
        onClick={() => onSelectUpload("")}
        className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
          selectedUploadId === ""
            ? "bg-indigo-600 text-white shadow-xs"
            : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
        }`}
      >
        All Datasets
      </button>

      {uploads.map((item) => {
        const isSelected = selectedUploadId === item.id;
        const rows = Number(item.processing_summary?.accepted_rows ?? 0);
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => onSelectUpload(item.id)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
              isSelected
                ? "bg-indigo-600 text-white shadow-xs"
                : "border border-slate-200 bg-slate-50 text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/50"
            }`}
          >
            <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{item.original_filename}</span>
            <span
              className={`rounded-full px-1.5 py-0.5 text-[10px] ${
                isSelected
                  ? "bg-white/20 text-white"
                  : "bg-slate-200/80 text-slate-600"
              }`}
            >
              {rows}
            </span>
          </button>
        );
      })}
    </div>
  );
}
