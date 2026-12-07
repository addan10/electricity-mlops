import { AppTopbar } from "./app-topbar";
import { Sidebar } from "./sidebar";

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh bg-[color:var(--color-neutral-100)] dark:bg-[color:var(--color-neutral-950)]">
      <Sidebar />
      <div className="ml-0 sm:ml-60 min-h-dvh flex flex-col">
        <AppTopbar />
        <main className="flex-1 p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}