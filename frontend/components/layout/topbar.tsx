"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "@/components/auth/auth-provider";
import { UserMenu } from "@/components/auth/user-menu";
import { BRAND_NAME } from "@/components/layout/brand";
import { cn } from "@/lib/utils";

const BASE_NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/historical", label: "Historical" },
  { href: "/forecast", label: "Forecast" },
];

const ADMIN_NAV = [
  { href: "/admin/users", label: "Users" },
  { href: "/admin/system", label: "System" },
];

export function Topbar() {
  const pathname = usePathname();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const nav = isAdmin ? [...BASE_NAV, ...ADMIN_NAV] : BASE_NAV;

  return (
    <header className="border-b border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
      <div className="mx-auto max-w-6xl flex items-center justify-between px-6 py-3">
        <Link href="/dashboard" className="font-semibold">
          {BRAND_NAME}
        </Link>
        <nav className="flex items-center gap-1 sm:gap-2 flex-wrap">
          {nav.map((item) => {
            const active =
              pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm transition-colors",
                  active
                    ? "bg-[color:var(--color-neutral-100)] text-[color:var(--color-neutral-900)] dark:bg-[color:var(--color-neutral-800)] dark:text-[color:var(--color-neutral-50)]"
                    : "text-[color:var(--color-neutral-600)] hover:text-[color:var(--color-neutral-900)] dark:text-[color:var(--color-neutral-400)] dark:hover:text-[color:var(--color-neutral-100)]",
                )}
              >
                {item.label}
              </Link>
            );
          })}
          <div className="ml-2">
            <UserMenu />
          </div>
        </nav>
      </div>
    </header>
  );
}