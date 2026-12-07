"use client";

import * as React from "react";
import {
  Clock,
  FileText,
  Pencil,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  Users as UsersIcon,
  Zap,
} from "lucide-react";

import {
  Alert,
  AlertDescription,
  AlertTitle,
} from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";

import { useAuth } from "@/components/auth/auth-provider";
import {
  ApiError,
  adminAnalytics,
  adminDeleteUser,
  adminListUsers,
  adminSetUserRole,
  adminSetUserStatus,
  authRegister,
  type AdminAnalyticsResponse,
} from "@/lib/api";
import type { UserPublic } from "@/lib/types";

const PAGE_SIZE = 5;

export function UserManagement() {
  const { user: me } = useAuth();
  const [users, setUsers] = React.useState<UserPublic[]>([]);
  const [analytics, setAnalytics] =
    React.useState<AdminAnalyticsResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [query, setQuery] = React.useState("");
  const [page, setPage] = React.useState(1);
  const [actingId, setActingId] = React.useState<string | null>(null);
  const [addOpen, setAddOpen] = React.useState(false);
  const [policiesOpen, setPoliciesOpen] = React.useState(false);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [usersRes, analyticsRes] = await Promise.all([
        adminListUsers({ limit: 500 }),
        adminAnalytics().catch(() => null),
      ]);
      setUsers(usersRes.items);
      setAnalytics(analyticsRes);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to load users.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  // Filter by free-text query (email + id prefix). Pagination follows.
  const filtered = React.useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return users;
    return users.filter((u) => u.email.toLowerCase().includes(q));
  }, [users, query]);

  const total = filtered.length;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageStart = (safePage - 1) * PAGE_SIZE;
  const pageEnd = Math.min(pageStart + PAGE_SIZE, total);
  const pageRows = filtered.slice(pageStart, pageEnd);

  const kpis = computeKpis(users, analytics);

  async function handleStatus(u: UserPublic, status: "active" | "inactive") {
    setActingId(u.id);
    try {
      const updated = await adminSetUserStatus(u.id, status);
      setUsers((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      toast.success(`${updated.email} is now ${updated.status}.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Update failed.");
    } finally {
      setActingId(null);
    }
  }

  async function handleRole(u: UserPublic, role: "admin" | "user") {
    setActingId(u.id);
    try {
      const updated = await adminSetUserRole(u.id, role);
      setUsers((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      toast.success(`${updated.email} is now ${updated.role}.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Update failed.");
    } finally {
      setActingId(null);
    }
  }

  async function handleDelete(u: UserPublic) {
    if (
      !window.confirm(
        `Delete ${u.email}? This removes their sessions, tokens and ownership links. This cannot be undone.`,
      )
    ) {
      return;
    }
    setActingId(u.id);
    try {
      await adminDeleteUser(u.id);
      setUsers((prev) => prev.filter((x) => x.id !== u.id));
      toast.success(`${u.email} has been deleted.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Delete failed.");
    } finally {
      setActingId(null);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header row */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">User Management</h2>
          <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
            Add, edit and remove the people who can access NGS.
          </p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => setAddOpen(true)} className="gap-2">
            <Plus className="h-4 w-4" />
            Add User
          </Button>
          <Button
            variant="outline"
            onClick={() => setPoliciesOpen(true)}
            className="gap-2"
          >
            <ShieldCheck className="h-4 w-4" />
            User Policies
          </Button>
        </div>
      </div>

      {/* KPI row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiTile
          label="Total Users"
          value={kpis.total}
          icon={<UsersIcon className="h-4 w-4" />}
          sub={
            kpis.newThisMonth > 0
              ? `+${kpis.newThisMonth} this month`
              : "no change this month"
          }
          subTone={kpis.newThisMonth > 0 ? "good" : "muted"}
        />
        <KpiTile
          label="Admins"
          value={kpis.admins}
          icon={<ShieldCheck className="h-4 w-4" />}
          sub={
            kpis.newAdminsThisMonth > 0
              ? `+${kpis.newAdminsThisMonth} this month`
              : "no change this month"
          }
          subTone={kpis.newAdminsThisMonth > 0 ? "good" : "muted"}
        />
        <KpiTile
          label="Active Users"
          value={kpis.active}
          icon={<Zap className="h-4 w-4" />}
          sub={
            kpis.activeLast7d > 0
              ? `+${kpis.activeLast7d} last 7 days`
              : "quiet last 7 days"
          }
          subTone={kpis.activeLast7d > 0 ? "good" : "muted"}
        />
        <KpiTile
          label="Pending Invites"
          value={kpis.pending}
          icon={<Clock className="h-4 w-4" />}
          sub={
            kpis.pending === 0 ? "0 unchanged" : "emails not yet verified"
          }
          subTone="muted"
          accent="warn"
        />
      </div>

      {/* System Users table */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <CardTitle>System Users</CardTitle>
          <div className="relative w-full sm:w-72">
            <Search className="absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[color:var(--color-neutral-500)]" />
            <Input
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Search users..."
              className="pl-8"
            />
          </div>
        </CardHeader>
        <CardContent>
          {error && (
            <Alert variant="destructive" className="mb-4">
              <AlertTitle>Could not load users</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          {loading && !error ? (
            <div className="space-y-2">
              {Array.from({ length: PAGE_SIZE }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : total === 0 ? (
            <p className="py-8 text-center text-sm text-[color:var(--color-neutral-500)]">
              {query ? "No users match that search." : "No users yet."}
            </p>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)]">
                      <th className="pb-3 pr-3 font-medium">User</th>
                      <th className="pb-3 pr-3 font-medium">Email</th>
                      <th className="pb-3 pr-3 font-medium">Role</th>
                      <th className="pb-3 pr-3 font-medium">Last Active</th>
                      <th className="pb-3 pr-3 font-medium">Status</th>
                      <th className="pb-3 font-medium text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pageRows.map((u) => {
                      const isSelf = me?.id === u.id;
                      const acting = actingId === u.id;
                      const name = u.email.split("@")[0];
                      return (
                        <tr
                          key={u.id}
                          className="border-t border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]"
                        >
                          <td className="py-3 pr-3">
                            <div className="flex items-center gap-2.5">
                              <Avatar letter={name.charAt(0)} />
                              <span className="font-medium">
                                {name}
                                {isSelf && (
                                  <span className="ml-1.5 text-xs text-[color:var(--color-neutral-500)]">
                                    (you)
                                  </span>
                                )}
                              </span>
                            </div>
                          </td>
                          <td className="py-3 pr-3 text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                            {u.email}
                          </td>
                          <td className="py-3 pr-3">
                            <RolePill role={u.role} />
                          </td>
                          <td className="py-3 pr-3 text-[color:var(--color-neutral-500)]">
                            {formatLastActive(u.last_login_at)}
                          </td>
                          <td className="py-3 pr-3">
                            <StatusPill status={u.status} />
                          </td>
                          <td className="py-3 text-right">
                            <div className="flex justify-end gap-3">
                              <DropdownMenu>
                                <DropdownMenuTrigger asChild>
                                  <button
                                    disabled={acting}
                                    className="inline-flex items-center gap-1 text-xs font-medium text-[color:var(--color-neutral-700)] dark:text-[color:var(--color-neutral-300)] hover:underline disabled:opacity-50"
                                  >
                                    <Pencil className="h-3.5 w-3.5" />
                                    Edit
                                  </button>
                                </DropdownMenuTrigger>
                                <DropdownMenuContent
                                  align="end"
                                  className="w-56"
                                >
                                  <DropdownMenuLabel>
                                    {u.email}
                                  </DropdownMenuLabel>
                                  <DropdownMenuSeparator />
                                  {u.status === "active" ? (
                                    <DropdownMenuItem
                                      disabled={isSelf}
                                      onSelect={() =>
                                        handleStatus(u, "inactive")
                                      }
                                    >
                                      Deactivate account
                                    </DropdownMenuItem>
                                  ) : (
                                    <DropdownMenuItem
                                      onSelect={() => handleStatus(u, "active")}
                                    >
                                      Reactivate account
                                    </DropdownMenuItem>
                                  )}
                                  <DropdownMenuSeparator />
                                  {u.role === "admin" ? (
                                    <DropdownMenuItem
                                      disabled={isSelf}
                                      onSelect={() => handleRole(u, "user")}
                                    >
                                      Demote to user
                                    </DropdownMenuItem>
                                  ) : (
                                    <DropdownMenuItem
                                      onSelect={() => handleRole(u, "admin")}
                                    >
                                      Promote to admin
                                    </DropdownMenuItem>
                                  )}
                                </DropdownMenuContent>
                              </DropdownMenu>
                              <button
                                disabled={acting || isSelf}
                                onClick={() => handleDelete(u)}
                                className="inline-flex items-center gap-1 text-xs font-medium text-[color:var(--color-danger-500)] hover:underline disabled:opacity-50"
                                title={
                                  isSelf
                                    ? "You cannot delete your own account."
                                    : undefined
                                }
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                                Delete
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-[color:var(--color-neutral-500)]">
                  Showing {total === 0 ? 0 : pageStart + 1}&ndash;{pageEnd} of{" "}
                  {total} users
                  {query && (
                    <>
                      {" "}(filter: &ldquo;{query}&rdquo;,{" "}
                      {users.length} total)
                    </>
                  )}
                </p>
                <Pager
                  page={safePage}
                  totalPages={totalPages}
                  onChange={setPage}
                />
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {/* Activity + roles */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Recent User Activity</CardTitle>
            <CardDescription>
              Latest forecast runs and account changes.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {analytics ? (
              <RecentActivity analytics={analytics} />
            ) : (
              <Skeleton className="h-48 w-full" />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>User Roles &amp; Permissions</CardTitle>
            <CardDescription>
              Two roles ship by default. Policies are enforced server-side.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <RoleRow
              title="Administrator"
              summary="Full system access, user management, configuration, training models."
              count={kpis.admins}
              highlighted
            />
            <RoleRow
              title="endUser"
              summary="View dashboards, analyze consumption, personal settings."
              count={Math.max(0, kpis.total - kpis.admins)}
            />
            <Button
              variant="outline"
              className="w-full"
              onClick={() =>
                toast.info("Custom roles arrive in the next release.")
              }
            >
              Create New Role
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* Dialogs */}
      <AddUserDialog
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onCreated={async () => {
          setAddOpen(false);
          await refresh();
        }}
      />

      <Dialog open={policiesOpen} onOpenChange={setPoliciesOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>User Policies</DialogTitle>
            <DialogDescription>
              Platform-wide rules enforced on every login and admin action.
            </DialogDescription>
          </DialogHeader>
          <ul className="list-disc space-y-1.5 pl-5 text-sm">
            <li>Passwords: 10+ characters, at least one letter and one digit.</li>
            <li>Argon2id hashing. Raw passwords are never stored or logged.</li>
            <li>Access tokens expire after 15 minutes; refresh tokens after 7 days.</li>
            <li>Changing your password revokes every other active session.</li>
            <li>Admins cannot deactivate, demote or delete their own account.</li>
            <li>Reset and email-verification tokens are single-use and stored only as SHA-256 hashes.</li>
          </ul>
          <DialogFooter>
            <Button onClick={() => setPoliciesOpen(false)}>Close</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

    </div>
  );
}

// -------------------------------------------------------------------- bits --

function Avatar({ letter }: { letter: string }) {
  return (
    <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-[color:var(--color-neutral-200)] text-sm font-semibold text-[color:var(--color-neutral-700)] dark:bg-[color:var(--color-neutral-800)] dark:text-[color:var(--color-neutral-200)]">
      {letter.toLowerCase()}
    </span>
  );
}

function RolePill({ role }: { role: string }) {
  if (role === "admin") {
    return (
      <Badge className="bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)] border-[color:var(--color-success-500)]/30">
        admin
      </Badge>
    );
  }
  return <Badge variant="outline">user</Badge>;
}

function StatusPill({ status }: { status: string }) {
  if (status === "active") {
    return (
      <Badge className="bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)] border-[color:var(--color-success-500)]/30">
        Active
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="text-[color:var(--color-neutral-500)]">
      Inactive
    </Badge>
  );
}

function KpiTile({
  label,
  value,
  icon,
  sub,
  subTone = "muted",
  accent = "brand",
}: {
  label: string;
  value: number | string;
  icon: React.ReactNode;
  sub: string;
  subTone?: "good" | "muted";
  accent?: "brand" | "warn";
}) {
  const subColor =
    subTone === "good"
      ? "text-[color:var(--color-success-500)]"
      : "text-[color:var(--color-neutral-500)]";
  const iconBg =
    accent === "warn"
      ? "bg-[color:var(--color-warn-500)]/15 text-[color:var(--color-warn-500)]"
      : "bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)]";
  return (
    <div className="flex items-start justify-between rounded-lg border border-[color:var(--color-neutral-200)] bg-white p-5 shadow-sm dark:border-[color:var(--color-neutral-800)] dark:bg-[color:var(--color-neutral-900)]">
      <div>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          {label}
        </p>
        <p className="mt-2 text-3xl font-bold tracking-tight leading-none">
          {value}
        </p>
        <p className={`mt-3 text-xs ${subColor}`}>{sub}</p>
      </div>
      <span
        className={`inline-flex h-9 w-9 items-center justify-center rounded-md ${iconBg}`}
      >
        {icon}
      </span>
    </div>
  );
}

function Pager({
  page,
  totalPages,
  onChange,
}: {
  page: number;
  totalPages: number;
  onChange: (next: number) => void;
}) {
  const pages = React.useMemo(() => {
    // Compact window of up to 5 numbers centered on the current page.
    const span = 5;
    const start = Math.max(1, Math.min(page - Math.floor(span / 2), totalPages - span + 1));
    const safeStart = Math.max(1, start);
    const end = Math.min(totalPages, safeStart + span - 1);
    const out: number[] = [];
    for (let i = safeStart; i <= end; i++) out.push(i);
    return out;
  }, [page, totalPages]);

  return (
    <nav className="flex items-center gap-1" aria-label="Pagination">
      <Button
        variant="outline"
        size="sm"
        disabled={page <= 1}
        onClick={() => onChange(page - 1)}
      >
        Previous
      </Button>
      {pages.map((n) => (
        <button
          key={n}
          onClick={() => onChange(n)}
          aria-current={n === page ? "page" : undefined}
          className={
            n === page
              ? "inline-flex h-8 min-w-8 items-center justify-center rounded-md bg-[color:var(--color-neutral-900)] px-2 text-sm font-semibold text-white dark:bg-white dark:text-[color:var(--color-neutral-900)]"
              : "inline-flex h-8 min-w-8 items-center justify-center rounded-md border border-[color:var(--color-neutral-200)] px-2 text-sm text-[color:var(--color-neutral-700)] hover:bg-[color:var(--color-neutral-100)] dark:border-[color:var(--color-neutral-800)] dark:text-[color:var(--color-neutral-300)] dark:hover:bg-[color:var(--color-neutral-800)]"
          }
        >
          {n}
        </button>
      ))}
      <Button
        variant="outline"
        size="sm"
        disabled={page >= totalPages}
        onClick={() => onChange(page + 1)}
      >
        Next
      </Button>
    </nav>
  );
}

function RoleRow({
  title,
  summary,
  count,
  highlighted,
}: {
  title: string;
  summary: string;
  count: number;
  highlighted?: boolean;
}) {
  return (
    <div
      className={
        highlighted
          ? "rounded-md border border-[color:var(--color-success-500)]/30 bg-[color:var(--color-success-500)]/5 p-3"
          : "rounded-md border border-[color:var(--color-neutral-200)] p-3 dark:border-[color:var(--color-neutral-800)]"
      }
    >
      <div className="flex items-center justify-between">
        <p className="font-semibold">{title}</p>
        <span className="text-xs text-[color:var(--color-neutral-500)]">
          {count} {count === 1 ? "user" : "users"}
        </span>
      </div>
      <p className="mt-1 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        {summary}
      </p>
      <button
        onClick={() => toast.info("Fine-grained permissions ship next release.")}
        className="mt-2 text-xs font-medium text-[color:var(--color-success-500)] hover:underline"
      >
        Edit Permissions
      </button>
    </div>
  );
}

function RecentActivity({
  analytics,
}: {
  analytics: AdminAnalyticsResponse;
}) {
  const items = analytics.recent_events.slice(0, 6);
  if (items.length === 0) {
    return (
      <p className="py-8 text-center text-sm text-[color:var(--color-neutral-500)]">
        No activity in the last run window. Activity shows once users run forecasts.
      </p>
    );
  }
  return (
    <ul className="space-y-3">
      {items.map((ev, i) => {
        const who = ev.user_email ?? "an anonymous caller";
        const when = relativeTime(ev.timestamp);
        const initial = (ev.user_email ?? "?").charAt(0);
        return (
          <li key={i} className="flex items-start gap-3">
            <Avatar letter={initial} />
            <div className="min-w-0 flex-1">
              <p className="text-sm">
                <span className="font-medium">{who}</span>{" "}
                <span className="text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                  ran a forecast on {ev.region ?? "unknown"}
                </span>
              </p>
              <p className="text-xs text-[color:var(--color-neutral-500)]">
                {when}
              </p>
            </div>
            <FileText className="mt-1 h-4 w-4 shrink-0 text-[color:var(--color-neutral-400)]" />
          </li>
        );
      })}
    </ul>
  );
}

function AddUserDialog({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
}) {
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [role, setRole] = React.useState<"user" | "admin">("user");
  const [submitting, setSubmitting] = React.useState(false);
  const [err, setErr] = React.useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setSubmitting(true);
    try {
      const auth = await authRegister(email, password);
      if (role === "admin") {
        await adminSetUserRole(auth.user.id, "admin");
      }
      toast.success(`Created ${auth.user.email} (${role}).`);
      setEmail("");
      setPassword("");
      setRole("user");
      onCreated();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Could not create user.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        if (!v) onClose();
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add User</DialogTitle>
          <DialogDescription>
            Creates the account and sends the welcome email flow. The password
            must be 10+ characters with at least one letter and one digit.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          {err && (
            <Alert variant="destructive">
              <AlertTitle>Could not create user</AlertTitle>
              <AlertDescription>{err}</AlertDescription>
            </Alert>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="new-user-email">Email</Label>
            <Input
              id="new-user-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="off"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="new-user-password">Temporary password</Label>
            <Input
              id="new-user-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={10}
              autoComplete="new-password"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="new-user-role">Role</Label>
            <Select
              value={role}
              onValueChange={(v) => setRole(v as "user" | "admin")}
            >
              <SelectTrigger id="new-user-role">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="user">endUser</SelectItem>
                <SelectItem value="admin">Administrator</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? "Creating..." : "Create user"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// -------------------------------------------------------------------- utils -

function computeKpis(
  users: UserPublic[],
  analytics: AdminAnalyticsResponse | null,
) {
  const total = analytics?.totals.users ?? users.length;
  const active = analytics?.totals.active_users ?? users.filter((u) => u.status === "active").length;
  const admins = analytics?.totals.admins ?? users.filter((u) => u.role === "admin").length;
  const pending = users.filter((u) => !u.is_email_verified).length;

  const now = Date.now();
  const monthStart = new Date();
  monthStart.setDate(1);
  monthStart.setHours(0, 0, 0, 0);
  const monthMs = monthStart.getTime();

  const sevenDaysAgo = now - 7 * 24 * 60 * 60 * 1000;

  const newThisMonth = users.filter(
    (u) => new Date(u.created_at).getTime() >= monthMs,
  ).length;

  const newAdminsThisMonth = users.filter(
    (u) =>
      u.role === "admin" &&
      new Date(u.created_at).getTime() >= monthMs,
  ).length;

  const activeLast7d = users.filter(
    (u) =>
      u.last_login_at &&
      new Date(u.last_login_at).getTime() >= sevenDaysAgo,
  ).length;

  return {
    total,
    active,
    admins,
    pending,
    newThisMonth,
    newAdminsThisMonth,
    activeLast7d,
  };
}

function formatLastActive(raw: string | null | undefined): string {
  if (!raw) return "N/A";
  const t = new Date(raw).getTime();
  if (Number.isNaN(t)) return "N/A";
  return relativeTime(raw);
}

function relativeTime(iso: string): string {
  const ms = Date.now() - new Date(iso).getTime();
  if (ms < 60_000) return "just now";
  const mins = Math.floor(ms / 60_000);
  if (mins < 60) return `${mins} minute${mins === 1 ? "" : "s"} ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} hour${hrs === 1 ? "" : "s"} ago`;
  const days = Math.floor(hrs / 24);
  if (days < 30) return `${days} day${days === 1 ? "" : "s"} ago`;
  const months = Math.floor(days / 30);
  if (months < 12) return `${months} month${months === 1 ? "" : "s"} ago`;
  const years = Math.floor(days / 365);
  return `${years} year${years === 1 ? "" : "s"} ago`;
}

