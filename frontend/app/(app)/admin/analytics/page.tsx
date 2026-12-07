import { AdminAnalytics } from "@/components/admin/admin-analytics";

export const metadata = {
  title: "Admin · Analytics",
};

export default function AdminAnalyticsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Analytics</h1>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Platform activity: user growth, forecast volume, region mix, and
          the newest runs.
        </p>
      </div>
      <AdminAnalytics />
    </div>
  );
}
