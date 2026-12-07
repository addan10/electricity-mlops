"use client";

import * as React from "react";
import { MoreHorizontal } from "lucide-react";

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
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";

import { useAuth } from "@/components/auth/auth-provider";
import {
  ApiError,
  adminListUsers,
  adminSetUserRole,
  adminSetUserStatus,
} from "@/lib/api";
import type { UserPublic } from "@/lib/types";

export function UsersTable() {
  const { user: me } = useAuth();
  const [users, setUsers] = React.useState<UserPublic[]>([]);
  const [total, setTotal] = React.useState<number>(0);
  const [loading, setLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);
  const [actingId, setActingId] = React.useState<string | null>(null);

  const refresh = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminListUsers({ limit: 200 });
      setUsers(res.items);
      setTotal(res.total);
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : "Failed to load users.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  async function updateStatus(u: UserPublic, status: "active" | "inactive") {
    setActingId(u.id);
    try {
      const updated = await adminSetUserStatus(u.id, status);
      setUsers((prev) =>
        prev.map((x) => (x.id === updated.id ? updated : x)),
      );
      toast.success(`${updated.email} is now ${updated.status}.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Update failed.");
    } finally {
      setActingId(null);
    }
  }

  async function updateRole(u: UserPublic, role: "admin" | "user") {
    setActingId(u.id);
    try {
      const updated = await adminSetUserRole(u.id, role);
      setUsers((prev) =>
        prev.map((x) => (x.id === updated.id ? updated : x)),
      );
      toast.success(`${updated.email} is now ${updated.role}.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Update failed.");
    } finally {
      setActingId(null);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Users</CardTitle>
        <CardDescription>
          {loading ? "Loading users..." : `${users.length} of ${total} shown Â· newest first`}
        </CardDescription>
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
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        ) : !error && users.length === 0 ? (
          <p className="text-sm text-[color:var(--color-neutral-500)]">
            No users yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)]">
                  <th className="pb-2 pr-3 font-medium">Email</th>
                  <th className="pb-2 pr-3 font-medium">Role</th>
                  <th className="pb-2 pr-3 font-medium">Status</th>
                  <th className="pb-2 pr-3 font-medium">Created</th>
                  <th className="pb-2 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => {
                  const isSelf = me?.id === u.id;
                  const acting = actingId === u.id;
                  return (
                    <tr
                      key={u.id}
                      className="border-t border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]"
                    >
                      <td className="py-3 pr-3 font-medium">
                        {u.email}
                        {isSelf && (
                          <span className="ml-2 text-xs text-[color:var(--color-neutral-500)]">
                            (you)
                          </span>
                        )}
                      </td>
                      <td className="py-3 pr-3">
                        <Badge
                          variant={u.role === "admin" ? "default" : "secondary"}
                        >
                          {u.role}
                        </Badge>
                      </td>
                      <td className="py-3 pr-3">
                        <Badge
                          variant={
                            u.status === "active" ? "secondary" : "outline"
                          }
                        >
                          {u.status}
                        </Badge>
                      </td>
                      <td className="py-3 pr-3 text-[color:var(--color-neutral-500)]">
                        {new Date(u.created_at).toLocaleDateString()}
                      </td>
                      <td className="py-3 text-right">
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button
                              variant="ghost"
                              size="icon"
                              disabled={acting}
                              aria-label={`Actions for ${u.email}`}
                            >
                              <MoreHorizontal className="h-4 w-4" />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end" className="w-56">
                            <DropdownMenuLabel>
                              {u.email}
                            </DropdownMenuLabel>
                            <DropdownMenuSeparator />
                            {u.status === "active" ? (
                              <DropdownMenuItem
                                disabled={isSelf}
                                onSelect={() => updateStatus(u, "inactive")}
                              >
                                Deactivate account
                              </DropdownMenuItem>
                            ) : (
                              <DropdownMenuItem
                                onSelect={() => updateStatus(u, "active")}
                              >
                                Reactivate account
                              </DropdownMenuItem>
                            )}
                            <DropdownMenuSeparator />
                            {u.role === "admin" ? (
                              <DropdownMenuItem
                                disabled={isSelf}
                                onSelect={() => updateRole(u, "user")}
                              >
                                Demote to user
                              </DropdownMenuItem>
                            ) : (
                              <DropdownMenuItem
                                onSelect={() => updateRole(u, "admin")}
                              >
                                Promote to admin
                              </DropdownMenuItem>
                            )}
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}