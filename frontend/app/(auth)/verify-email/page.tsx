"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

import { ApiError, authVerifyEmail } from "@/lib/api";

type State =
  | { status: "idle" }
  | { status: "verifying" }
  | { status: "ok" }
  | { status: "error"; message: string };

// Inner component carries useSearchParams. Next.js 15 requires everything
// below a useSearchParams() call to sit under a <Suspense> boundary so
// static prerender does not try to resolve search params at build time.
function VerifyEmailInner() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const [state, setState] = React.useState<State>({ status: "idle" });

  // Fire once per token. If the URL has no token we drop straight to
  // the error panel instead of silently doing nothing.
  React.useEffect(() => {
    if (!token) {
      setState({
        status: "error",
        message: "The verification link is missing the token.",
      });
      return;
    }
    let cancelled = false;
    setState({ status: "verifying" });
    (async () => {
      try {
        await authVerifyEmail(token);
        if (!cancelled) setState({ status: "ok" });
      } catch (e) {
        if (cancelled) return;
        setState({
          status: "error",
          message:
            e instanceof ApiError
              ? e.message
              : "Could not verify the email. Please request a new link.",
        });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Email verification</CardTitle>
        <CardDescription>
          {state.status === "verifying"
            ? "Verifying..."
            : state.status === "ok"
              ? "Your email is verified."
              : "Finishing the sign-up."}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {state.status === "ok" && (
          <Alert>
            <AlertTitle>Verified</AlertTitle>
            <AlertDescription>
              Thanks - your email has been verified. You can close this
              tab or head back to sign in.
            </AlertDescription>
          </Alert>
        )}
        {state.status === "error" && (
          <Alert variant="warn">
            <AlertTitle>Verification failed</AlertTitle>
            <AlertDescription>{state.message}</AlertDescription>
          </Alert>
        )}
        <p className="text-sm text-center">
          <Link
            href="/login"
            className="text-[color:var(--color-brand-600)] hover:underline"
          >
            Go to sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}

export default function VerifyEmailPage() {
  return (
    <React.Suspense fallback={null}>
      <VerifyEmailInner />
    </React.Suspense>
  );
}
