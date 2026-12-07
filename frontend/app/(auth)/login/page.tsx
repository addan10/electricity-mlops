import { Suspense } from "react";
import Link from "next/link";

import { LoginForm } from "@/components/auth/login-form";

export const metadata = {
  title: "Sign in",
};

export default function LoginPage() {
  return (
    <div className="rounded-xl border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] bg-white dark:bg-[color:var(--color-neutral-900)] p-7 shadow-sm">
      <h2 className="text-2xl font-bold tracking-tight">Welcome back</h2>
      <p className="mt-1.5 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        Sign in with the credentials your operator admin provisioned.
      </p>

      <div className="mt-6">
        <Suspense fallback={null}>
          <LoginForm />
        </Suspense>
      </div>

      <div className="mt-5 pt-4 border-t border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] text-center text-sm">
        <p className="text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Don&apos;t have an account?{" "}
          <Link
            href="/register"
            className="font-semibold text-[color:var(--color-success-500)] hover:underline"
          >
            Sign up
          </Link>
        </p>
        <p className="mt-2 text-xs">
          <Link
            href="/forgot-password"
            className="text-[color:var(--color-neutral-500)] hover:underline"
          >
            Forgot password?
          </Link>
        </p>
      </div>
    </div>
  );
}