"use client";

import * as React from "react";
import { useRouter, usePathname } from "next/navigation";

import { AppShell } from "@/components/layout/app-shell";
import { useAuth } from "@/components/auth/auth-provider";
import { Skeleton } from "@/components/ui/skeleton";

export default function AppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  React.useEffect(() => {
    if (!loading && !user) {
      const next = encodeURIComponent(pathname || "/dashboard");
      router.replace(`/login?next=${next}`);
    }
  }, [loading, user, router, pathname]);

  if (loading || !user) {
    return (
      <div className="min-h-dvh bg-[color:var(--color-neutral-100)] dark:bg-[color:var(--color-neutral-950)]">
        <div className="fixed left-0 top-0 h-dvh w-60 bg-[color:var(--color-neutral-950)] border-r border-[color:var(--color-neutral-800)]" />
        <div className="ml-60 p-6 space-y-4">
          <Skeleton className="h-10 w-72" />
          <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
            <Skeleton className="h-28" />
            <Skeleton className="h-28" />
            <Skeleton className="h-28" />
            <Skeleton className="h-28" />
          </div>
        </div>
      </div>
    );
  }

  return <AppShell>{children}</AppShell>;
}