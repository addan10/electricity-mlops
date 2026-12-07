"use client";

import { Calendar as CalendarIcon, Moon, Search, Sun } from "lucide-react";
import { usePathname } from "next/navigation";
import * as React from "react";

import { NotificationsMenu } from "./notifications-menu";

function titleFor(pathname: string): string {
  if (pathname.startsWith("/dashboard")) return "Dashboard";
  if (pathname.startsWith("/forecast")) return "Predictions";
  if (pathname.startsWith("/historical")) return "Consumption Analysis";
  if (pathname.startsWith("/reports")) return "Reports";
  if (pathname.startsWith("/settings")) return "Settings";
  if (pathname.startsWith("/admin/analytics")) return "Analytics";
  if (pathname.startsWith("/admin/users")) return "Users";
  if (pathname.startsWith("/admin/train")) return "Train Model";
  if (pathname.startsWith("/admin/system")) return "System";
  return "";
}

export function AppTopbar() {
  const pathname = usePathname();
  const title = titleFor(pathname);
  const [dark, setDark] = React.useState<boolean>(false);

  // Pick up whatever the pre-hydration script in app/layout.tsx
  // already decided for this page load, so the button's icon matches
  // the actual document state from the first paint.
  React.useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
  }, []);

  function toggleTheme() {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("theme", next ? "dark" : "light");
    } catch {
      // Private/incognito storage can throw; the class is still toggled
      // so the current tab stays correct even without persistence.
    }
  }

  return (
    <header className="sticky top-0 z-20 h-16 flex items-center justify-between gap-4 px-6
                       border-b border-[color:var(--color-neutral-200)]
                       bg-white/80 backdrop-blur
                       dark:bg-[color:var(--color-neutral-900)]/80
                       dark:border-[color:var(--color-neutral-800)]">
      <h1 className="text-xl sm:text-2xl font-bold tracking-tight truncate">
        {title}
      </h1>

      <div className="flex items-center gap-2 sm:gap-3">
        <div className="hidden sm:flex items-center gap-2 h-9 px-3 rounded-md border border-[color:var(--color-neutral-200)] bg-[color:var(--color-neutral-50)] text-sm w-56 lg:w-72
                        dark:border-[color:var(--color-neutral-800)] dark:bg-[color:var(--color-neutral-950)]">
          <Search className="h-4 w-4 text-[color:var(--color-neutral-500)]" aria-hidden />
          <input
            type="search"
            placeholder="Search..."
            className="bg-transparent outline-none text-sm w-full placeholder:text-[color:var(--color-neutral-500)]"
          />
        </div>

        <NotificationsMenu />

        <button
          type="button"
          className="h-9 inline-flex items-center gap-2 px-3 rounded-md border border-[color:var(--color-neutral-200)] bg-white text-sm hover:bg-[color:var(--color-neutral-50)] dark:border-[color:var(--color-neutral-800)] dark:bg-[color:var(--color-neutral-900)]"
        >
          <CalendarIcon className="h-4 w-4" aria-hidden />
          Today
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label="Toggle theme"
          className="h-9 w-9 inline-flex items-center justify-center rounded-full border border-[color:var(--color-neutral-200)] bg-white hover:bg-[color:var(--color-neutral-50)]
                     dark:border-[color:var(--color-neutral-800)] dark:bg-[color:var(--color-neutral-900)]"
        >
          {dark ? (
            <Sun className="h-4 w-4 text-amber-400" aria-hidden />
          ) : (
            <Moon className="h-4 w-4" aria-hidden />
          )}
        </button>
      </div>
    </header>
  );
}