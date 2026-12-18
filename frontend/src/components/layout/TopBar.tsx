"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogIn, LogOut, Menu, UserPlus } from "lucide-react";
import { MAIN_NAV_ITEMS } from "@/components/layout/navItems";
import { Badge } from "@/components/ui/Badge";
import { fetchHealthStatus } from "@/lib/api/health";
import { signOut, useSession } from "@/lib/auth-client";
import type { HealthResponse } from "@/types/api";

interface TopBarProps {
  onOpenMenu: () => void;
}

export function TopBar({ onOpenMenu }: TopBarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { data: session, isPending: sessionPending } = useSession();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthFailed, setHealthFailed] = useState(false);

  const activeItem =
    pathname === "/login"
      ? { label: "Staff Sign In", description: "Authenticate with Better Auth" }
      : pathname === "/register"
      ? { label: "Create Account", description: "Register a new staff account" }
      : MAIN_NAV_ITEMS.find((item) =>
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href)
        ) ?? MAIN_NAV_ITEMS[0];

  const handleSignOut = async () => {
    await signOut();
    router.push("/login");
    router.refresh();
  };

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

        {!sessionPending && session?.user ? (
          <div className="flex items-center gap-2 border-l border-slate-200 pl-3">
            <div className="hidden text-right sm:block">
              <p className="text-xs font-medium text-slate-900">
                {session.user.name || session.user.email}
              </p>
              <p className="text-[11px] text-slate-500">
                {(session.user as { role?: string }).role ?? "Academic Staff"}
              </p>
            </div>
            <button
              type="button"
              onClick={() => void handleSignOut()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        ) : !sessionPending ? (
          <div className="flex items-center gap-2 border-l border-slate-200 pl-3">
            <Link
              href="/login"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Sign In</span>
            </Link>
            <Link
              href="/register"
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
            >
              <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Register</span>
            </Link>
          </div>
        ) : null}
      </div>
    </header>
  );
}
