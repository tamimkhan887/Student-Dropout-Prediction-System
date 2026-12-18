"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Navbar } from "@/components/layout/Navbar";
import { LoadingState } from "@/components/ui/LoadingState";
import { useSession } from "@/lib/auth-client";

interface AppShellProps {
  children: ReactNode;
}

const PUBLIC_ROUTES = new Set(["/login", "/register"]);

export function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { data: session, isPending } = useSession();

  const isPublicRoute = PUBLIC_ROUTES.has(pathname);
  const isAuthenticated = Boolean(session?.user);
  const isDatasetWorkspace = pathname.startsWith("/dashboard/datasets/");

  useEffect(() => {
    if (isPending) return;
    if (!isAuthenticated && !isPublicRoute) {
      router.replace("/login");
    } else if (isAuthenticated && isPublicRoute) {
      router.replace("/");
    }
  }, [isAuthenticated, isPending, isPublicRoute, router]);

  if (isPublicRoute) {
    if (isAuthenticated) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
          <LoadingState message="Redirecting to Dataset Library..." />
        </div>
      );
    }

    return <div className="min-h-screen bg-slate-50 text-slate-900">{children}</div>;
  }

  if (isPending) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
        <LoadingState message="Verifying staff session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
        <LoadingState message="Authentication required. Redirecting to sign in..." />
      </div>
    );
  }

  if (isDatasetWorkspace) {
    return (
      <div className="min-h-screen bg-slate-50 text-slate-900">
        <Navbar />
        {children}
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Navbar />
      <main className="mx-auto w-full max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {children}
      </main>
    </div>
  );
}
