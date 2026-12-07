"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { useAuth } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { toast } from "@/components/ui/toast";

import {
  ApiError,
  authChangePassword,
  authListSessions,
  authLogoutAll,
  authRevokeSession,
  authSendVerification,
} from "@/lib/api";
import {
  changePasswordSchema,
  type ChangePasswordValues,
} from "@/lib/auth-schemas";
import type { SessionPublic } from "@/lib/types";

export default function SettingsPage() {
  const { user } = useAuth();

  return (
    <div className="space-y-6">
      <Section title="Account">
        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-3 text-sm">
          <Field label="Email" value={user?.email ?? "-"} />
          <Field label="Role" value={user?.role ?? "-"} capitalize />
          <Field label="Status" value={user?.status ?? "-"} capitalize />
          <EmailVerificationField verified={user?.is_email_verified ?? false} />
          <Field
            label="Last login"
            value={user?.last_login_at ? fmt(user.last_login_at) : "-"}
          />
          <Field label="Account id" value={user?.id ?? "-"} mono />
        </dl>
      </Section>

      <Section title="Change password">
        <ChangePasswordForm />
      </Section>

      <Section title="Active sessions">
        <SessionsPanel />
      </Section>

      <Section title="Notifications">
        <NotificationsPreferences />
      </Section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Small presentational helpers
// ---------------------------------------------------------------------------

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-6">
      <h2 className="text-lg font-semibold">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Field({
  label,
  value,
  mono = false,
  capitalize = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
  capitalize?: boolean;
}) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-[color:var(--color-neutral-500)]">
        {label}
      </dt>
      <dd
        className={[
          "mt-1",
          mono ? "font-mono text-xs truncate" : "",
          capitalize ? "capitalize" : "",
        ]
          .filter(Boolean)
          .join(" ")}
      >
        {value}
      </dd>
    </div>
  );
}

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

// ---------------------------------------------------------------------------
// Notifications preferences
// ---------------------------------------------------------------------------

const PREFS = {
  emailHighDemand: "eforecast.notifications.emailAlerts",
  forecastRunSummary: "eforecast.notifications.runSummary",
  systemHealth: "eforecast.notifications.systemHealth",
} as const;

function NotificationsPreferences() {
  const [prefs, setPrefs] = React.useState({
    emailHighDemand: false,
    forecastRunSummary: true,
    systemHealth: true,
  });

  React.useEffect(() => {
    try {
      setPrefs({
        emailHighDemand:
          localStorage.getItem(PREFS.emailHighDemand) === "1",
        forecastRunSummary:
          localStorage.getItem(PREFS.forecastRunSummary) !== "0",
        systemHealth:
          localStorage.getItem(PREFS.systemHealth) !== "0",
      });
    } catch {
      // ignored
    }
  }, []);

  function update<K extends keyof typeof prefs>(key: K, next: boolean) {
    setPrefs((p) => ({ ...p, [key]: next }));
    try {
      localStorage.setItem(PREFS[key], next ? "1" : "0");
    } catch {
      // ignored
    }
    toast.success("Notification preference saved.");
  }

  return (
    <div className="space-y-4">
      <PrefRow
        label="Forecast run summary in the bell"
        hint="Show each saved forecast in the topbar notifications dropdown."
        checked={prefs.forecastRunSummary}
        onChange={(v) => update("forecastRunSummary", v)}
      />
      <PrefRow
        label="System-health alerts in the bell"
        hint="Surface the model, DB and data-file readiness. Red dot when something is off."
        checked={prefs.systemHealth}
        onChange={(v) => update("systemHealth", v)}
      />
      <PrefRow
        label="Email me when demand is high"
        hint="Opt-in to a (future) email when a forecast run predicts a peak above capacity. The sender is wired next; your choice is stored now."
        checked={prefs.emailHighDemand}
        onChange={(v) => update("emailHighDemand", v)}
      />
    </div>
  );
}

function PrefRow({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string;
  hint: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="flex items-start gap-3 cursor-pointer">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-1 h-4 w-4 accent-[color:var(--color-brand-500)]"
      />
      <span className="flex-1 min-w-0">
        <span className="block text-sm font-medium">{label}</span>
        <span className="mt-0.5 block text-xs text-[color:var(--color-neutral-500)]">
          {hint}
        </span>
      </span>
    </label>
  );
}

function EmailVerificationField({ verified }: { verified: boolean }) {
  const [sending, setSending] = React.useState(false);
  const [sent, setSent] = React.useState(false);

  async function resend() {
    setSending(true);
    try {
      await authSendVerification();
      setSent(true);
      toast.success("Verification email sent.");
    } catch (e) {
      toast.error(
        e instanceof ApiError
          ? e.message
          : "Could not send verification email.",
      );
    } finally {
      setSending(false);
    }
  }

  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-[color:var(--color-neutral-500)]">
        Email verified
      </dt>
      <dd className="mt-1 flex items-center gap-2 flex-wrap">
        <span>{verified ? "Yes" : "No"}</span>
        {!verified && (
          <Button
            type="button"
            variant="outline"
            onClick={resend}
            disabled={sending || sent}
            className="h-7 px-2 text-xs"
          >
            {sending ? "Sending..." : sent ? "Email sent" : "Resend link"}
          </Button>
        )}
      </dd>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Change password
// ---------------------------------------------------------------------------

function ChangePasswordForm() {
  const form = useForm<ChangePasswordValues>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
  });
  const [submitting, setSubmitting] = React.useState<boolean>(false);

  async function onSubmit(values: ChangePasswordValues) {
    setSubmitting(true);
    try {
      const r = await authChangePassword(
        values.current_password,
        values.new_password,
      );
      toast.success(r.message ?? "Password updated.");
      form.reset();
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.code === "invalid_credentials") {
          form.setError("current_password", {
            message: "Incorrect current password.",
          });
        } else if (e.code === "password_unchanged") {
          form.setError("new_password", {
            message: "The new password must differ from the current one.",
          });
        } else {
          toast.error(e.message);
        }
      } else {
        toast.error("Could not update the password. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Form {...form}>
      <form
        onSubmit={form.handleSubmit(onSubmit)}
        className="space-y-4 max-w-md"
      >
        <FormField
          control={form.control}
          name="current_password"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Current password</FormLabel>
              <FormControl>
                <Input
                  type="password"
                  autoComplete="current-password"
                  {...field}
                />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="new_password"
          render={({ field }) => (
            <FormItem>
              <FormLabel>New password</FormLabel>
              <FormControl>
                <Input
                  type="password"
                  autoComplete="new-password"
                  {...field}
                />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="confirm_password"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Confirm new password</FormLabel>
              <FormControl>
                <Input
                  type="password"
                  autoComplete="new-password"
                  {...field}
                />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <Button type="submit" disabled={submitting}>
          {submitting ? "Updating..." : "Update password"}
        </Button>
        <p className="text-xs text-[color:var(--color-neutral-500)]">
          All your other signed-in devices will be signed out after a
          successful change.
        </p>
      </form>
    </Form>
  );
}

// ---------------------------------------------------------------------------
// Sessions
// ---------------------------------------------------------------------------

function SessionsPanel() {
  const router = useRouter();
  const [sessions, setSessions] = React.useState<SessionPublic[] | null>(null);
  const [loading, setLoading] = React.useState<boolean>(true);
  const [error, setError] = React.useState<string | null>(null);
  const [busyId, setBusyId] = React.useState<string | null>(null);
  const [logoutAllBusy, setLogoutAllBusy] = React.useState<boolean>(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const r = await authListSessions();
      setSessions(r.items);
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Could not load sessions.",
      );
      setSessions([]);
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function revoke(s: SessionPublic) {
    if (s.current) return; // Guarded in the UI; the API also silently no-ops
    setBusyId(s.id);
    try {
      await authRevokeSession(s.id);
      toast.success("Session revoked.");
      await load();
    } catch (e) {
      toast.error(
        e instanceof ApiError ? e.message : "Could not revoke the session.",
      );
    } finally {
      setBusyId(null);
    }
  }

  async function logoutAll() {
    setLogoutAllBusy(true);
    try {
      await authLogoutAll();
      // Current session is gone - send the user to the login page.
      router.push("/login");
      router.refresh();
    } catch (e) {
      toast.error(
        e instanceof ApiError ? e.message : "Could not sign out everywhere.",
      );
    } finally {
      setLogoutAllBusy(false);
    }
  }

  if (loading) {
    return (
      <p className="text-sm text-[color:var(--color-neutral-500)]">
        Loading sessions...
      </p>
    );
  }
  if (error) {
    return (
      <Alert variant="warn">
        <AlertTitle>Sessions unavailable</AlertTitle>
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }
  if (!sessions || sessions.length === 0) {
    return (
      <p className="text-sm text-[color:var(--color-neutral-500)]">
        No active sessions.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <ul className="divide-y divide-[color:var(--color-neutral-200)] dark:divide-[color:var(--color-neutral-800)]">
        {sessions.map((s) => (
          <li
            key={s.id}
            className="flex items-start justify-between gap-4 py-3 text-sm"
          >
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-medium truncate">
                  {s.user_agent ?? "Unknown device"}
                </span>
                {s.current && <Badge>This device</Badge>}
              </div>
              <div className="mt-1 text-xs text-[color:var(--color-neutral-500)]">
                {s.ip ?? "no ip"} - started {fmt(s.created_at)} - expires{" "}
                {fmt(s.expires_at)}
              </div>
            </div>
            <Button
              type="button"
              variant="outline"
              disabled={s.current || busyId === s.id}
              onClick={() => revoke(s)}
            >
              {busyId === s.id ? "Revoking..." : "Revoke"}
            </Button>
          </li>
        ))}
      </ul>
      <div className="pt-2 border-t border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
        <Button
          type="button"
          variant="outline"
          disabled={logoutAllBusy}
          onClick={logoutAll}
        >
          {logoutAllBusy
            ? "Signing out..."
            : "Sign out of all sessions (including this one)"}
        </Button>
      </div>
    </div>
  );
}
