import Link from "next/link";

import { RegisterForm } from "@/components/auth/register-form";

export const metadata = {
  title: "Create account",
};

export default function RegisterPage() {
  return (
    <div className="rounded-xl border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] bg-white dark:bg-[color:var(--color-neutral-900)] p-7 shadow-sm">
      <h2 className="text-2xl font-bold tracking-tight">Create your account</h2>
      <p className="mt-1.5 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        You'll be created as a regular user. Admin accounts are seeded
        separately by the forecasting team.
      </p>

      <div className="mt-6">
        <RegisterForm />
      </div>

      <p className="mt-5 text-sm text-center text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-[color:var(--color-success-500)] hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}