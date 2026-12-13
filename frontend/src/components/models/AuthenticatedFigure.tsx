"use client";

import { useEffect, useState } from "react";
import { getApiBaseUrl } from "@/lib/api/client";

interface AuthenticatedFigureProps {
  figureName: string;
  alt: string;
}

export function AuthenticatedFigure({ figureName, alt }: AuthenticatedFigureProps) {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let createdUrl: string | null = null;

    fetch(`${getApiBaseUrl()}/api/v1/models/figures/${encodeURIComponent(figureName)}`, {
      credentials: "include",
    })
      .then((res) => {
        if (!res.ok) throw new Error("Failed to load figure");
        return res.blob();
      })
      .then((blob) => {
        if (active) {
          createdUrl = URL.createObjectURL(blob);
          setObjectUrl(createdUrl);
        }
      })
      .catch(() => {
        if (active) setFailed(true);
      });

    return () => {
      active = false;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [figureName]);

  if (failed) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 text-xs text-slate-500">
        Figure unavailable ({figureName})
      </div>
    );
  }

  if (!objectUrl) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg bg-slate-100 text-xs text-slate-500">
        Loading chart...
      </div>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={objectUrl}
      alt={alt}
      className="h-auto w-full rounded-lg border border-slate-200 bg-white"
    />
  );
}
