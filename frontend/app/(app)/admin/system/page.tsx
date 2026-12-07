import { SystemStatus } from "@/components/admin/system-status";

export const metadata = {
  title: "Admin Â· System",
};

export default function AdminSystemPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">System</h1>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Readiness check for the backend: model, MongoDB, data, JWT.
        </p>
      </div>
      <SystemStatus />
    </div>
  );
}