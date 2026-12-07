"use client";

import * as React from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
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

import { ApiError, authForgotPassword } from "@/lib/api";
import { forgotSchema, type ForgotValues } from "@/lib/auth-schemas";

export default function ForgotPasswordPage() {
  const form = useForm<ForgotValues>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: "" },
  });

  // "submitted" is a UI-only flag; the server response is identical whether
  // the email exists or not (backend section 6), so we never reveal either.
  const [submitted, setSubmitted] = React.useState<boolean>(false);
  const [submitting, setSubmitting] = React.useState<boolean>(false);
  const [error, setError] = React.useState<string | null>(null);

  async function onSubmit(values: ForgotValues) {
    setSubmitting(true);
    setError(null);
    try {
      await authForgotPassword(values.email);
      setSubmitted(true);
    } catch (e) {
      if (e instanceof ApiError && e.code === "rate_limited") {
        setError(e.message);
      } else {
        // We never admit "no such email"; show the same success panel.
        setSubmitted(true);
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Check your email</CardTitle>
          <CardDescription>
            If an account exists for that email, a reset link has been
            sent. The link expires in 15 minutes.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Alert>
            <AlertTitle>In development</AlertTitle>
            <AlertDescription>
              The backend logs the reset token to the server console
              instead of sending email. Grab the link from the uvicorn
              log and paste it into the reset page.
            </AlertDescription>
          </Alert>
          <p className="text-sm text-center">
            <Link
              href="/login"
              className="text-[color:var(--color-brand-600)] hover:underline"
            >
              Back to sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Forgot password</CardTitle>
        <CardDescription>
          Enter the email on your account and we will send a reset link.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && (
          <Alert variant="warn">
            <AlertTitle>Please wait</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
            <FormField
              control={form.control}
              name="email"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Email</FormLabel>
                  <FormControl>
                    <Input
                      type="email"
                      autoComplete="email"
                      placeholder="you@example.com"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <Button
              type="submit"
              disabled={submitting}
              className="w-full"
            >
              {submitting ? "Sending..." : "Send reset link"}
            </Button>
          </form>
        </Form>
        <p className="text-sm text-center">
          <Link
            href="/login"
            className="text-[color:var(--color-brand-600)] hover:underline"
          >
            Back to sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
