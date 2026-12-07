"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Battery,
  Cpu,
  FileText,
  Home,
  LineChart,
  LogOut,
  Settings as SettingsIcon,
  Shield,
  User as UserIcon,
  Zap,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";

import { BRAND_NAME, BRAND_SHORT } from "./brand";

const USER_NAV = [
  { href: "/dashboard", label: "Dashboard", icon: Home },
  { href: "/forecast", label: "Predictions", icon: BarChart3 },
  { href: "/historical", label: "Consumption", icon: Battery },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/settings", label: "Settings", icon: SettingsIcon },
];

const ADMIN_NAV = [
  { href: "/admin/analytics", label: "Analytics", icon: LineChart },
  { href: "/admin/users", label: "Users", icon: UserIcon },
  { href: "/admin/train", label: "Train Model", icon: Cpu },
  { href: "/admin/system", label: "System", icon: Shield },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const router = useRouter();
  const isAdmin = user?.role === "admin";

  async function handleLogout() {
    await logout();
    router.push("/login");
    router.refresh();
  }

  return (
    <aside
      className="fixed left-0 top-0 h-dvh w-60 flex flex-col z-30
                 bg-[color:var(--color-neutral-950)]
                 text-[color:var(--color-neutral-300)]
                 border-r border-[color:var(--color-neutral-800)]"
    >
      {/* Brand */}
      <div className="px-5 pt-6 pb-5">
        <Link href="/dashboard" className="flex items-center gap-2.5 group">
          <span className="inline-flex items-center justify-center w-9 h-9 rounded-md bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)]">
            <Zap className="h-5 w-5" aria-hidden />
          </span>
          <span className="flex flex-col leading-tight">
            <span className="text-[11px] font-semibold tracking-widest uppercase text-[color:var(--color-neutral-500)]">
              {BRAND_SHORT}
            </span>
            <span className="text-sm font-semibold text-white">{BRAND_NAME}</span>
          </span>
        </Link>
      </div>

      {/* User identity chip */}
      <div className="mx-3 mb-4 px-3 py-2.5 rounded-md border border-[color:var(--color-neutral-800)] bg-[color:var(--color-neutral-900)]">
        <p className="text-[10px] font-semibold tracking-widest uppercase text-[color:var(--color-neutral-500)]">
          {isAdmin ? "Admin" : "Operator"}
        </p>
        <p className="mt-0.5 text-xs truncate text-[color:var(--color-neutral-200)]">
          {user?.email ?? "Not signed in"}
        </p>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 space-y-0.5 text-sm">
        <NavSection title="Workspace" items={USER_NAV} pathname={pathname} />
        {isAdmin && (
          <NavSection
            title="Management"
            items={ADMIN_NAV}
            pathname={pathname}
            className="mt-6"
          />
        )}
      </nav>

      {/* Footer: logout */}
      <div className="px-3 py-4 border-t border-[color:var(--color-neutral-800)]">
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-sm transition-colors
                     text-[color:var(--color-neutral-400)] hover:text-white
                     hover:bg-[color:var(--color-neutral-900)]
                     focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[color:var(--color-brand-500)]"
        >
          <LogOut className="h-4 w-4" aria-hidden />
          Sign out
        </button>
      </div>
    </aside>
  );
}

interface NavItem {
  href: string;
  label: string;
  icon: typeof Home;
}

function NavSection({
  title,
  items,
  pathname,
  className,
}: {
  title: string;
  items: NavItem[];
  pathname: string;
  className?: string;
}) {
  return (
    <div className={className}>
      <p className="px-3 pt-3 pb-2 text-[10px] font-semibold tracking-widest uppercase text-[color:var(--color-neutral-500)]">
        {title}
      </p>
      {items.map((item) => {
        const active =
          pathname === item.href || pathname.startsWith(item.href + "/");
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            className={cn(
              "flex items-center gap-2.5 px-3 py-2 rounded-md transition-colors",
              active
                ? "bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)]"
                : "text-[color:var(--color-neutral-400)] hover:text-white hover:bg-[color:var(--color-neutral-900)]",
            )}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden />
            <span>{item.label}</span>
          </Link>
        );
      })}
    </div>
  );
}