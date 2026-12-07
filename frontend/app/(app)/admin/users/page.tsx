import { UserManagement } from "@/components/admin/user-management";

export const metadata = {
  title: "User Management",
};

export default function AdminUsersPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">User Management</h1>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Add people, edit their role or status, and see who&apos;s active.
        </p>
      </div>
      <UserManagement />
    </div>
  );
}
