"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Menu } from "lucide-react";
import { MAIN_NAV_ITEMS } from "@/components/layout/navItems";
import { Badge } from "@/components/ui/Badge";
import { fetchHealthStatus } from "@/lib/api/health";
import type { HealthResponse } from "@/types/api";

interface TopBarProps {
  onOpenMenu: () => void;
}

export function TopBar({ onOpenMenu }: TopBarProps) {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthFailed, setHealthFailed] = useState(false);

  const activeItem =
    MAIN_NAV_ITEMS.find((item) =>
      item.href === "/" ? pathname === "/" : pathname.startsWith(item.href)
    ) ?? MAIN_NAV_ITEMS[0];

  useEffect(() => {
    let active = true;
    fetchHealthStatus()
      .then((res) => {
        if (active) {
          setHealth(res);
          setHealthFailed(false);
        }
      })
      .catch(() => {
        if (active) {
          setHealth(null);
          setHealthFailed(true);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMenu}
          aria-label="Open navigation menu"
          className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <div>
          <h1 className="text-base font-semibold text-slate-900 sm:text-lg">
            {activeItem.label}
          </h1>
          <p className="hidden text-xs text-slate-500 sm:block">
            {activeItem.description}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        {health ? (
          <Badge variant="success">
            API {health.status} (v{health.version})
          </Badge>
        ) : healthFailed ? (
          <Badge variant="danger">API Offline</Badge>
        ) : (
          <Badge variant="neutral">Checking API...</Badge>
        )}
      </div>
    </header>
  );
}
