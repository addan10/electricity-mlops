"use client";

import * as React from "react";
import { Toaster as SonnerToaster, toast } from "sonner";

import { cn } from "@/lib/utils";

type ToasterProps = React.ComponentPropsWithoutRef<typeof SonnerToaster>;

function Toaster({ className, ...props }: ToasterProps) {
  return (
    <SonnerToaster
      richColors
      closeButton
      position="bottom-right"
      theme="system"
      className={cn("toaster group", className)}
      toastOptions={{
        classNames: {
          toast: cn(
            "group toast rounded-lg border shadow-lg",
            "border-[color:var(--color-neutral-200)]",
            "bg-[color:var(--color-neutral-50)]",
            "text-[color:var(--color-neutral-900)]",
            "dark:border-[color:var(--color-neutral-800)]",
            "dark:bg-[color:var(--color-neutral-900)]",
            "dark:text-[color:var(--color-neutral-50)]",
          ),
          description: cn(
            "text-[color:var(--color-neutral-600)]",
            "dark:text-[color:var(--color-neutral-400)]",
          ),
          actionButton: cn(
            "bg-[color:var(--color-brand-600)] text-white",
            "rounded-md px-3 py-1 text-sm font-medium",
            "focus-visible:outline-none focus-visible:ring-2",
            "focus-visible:ring-[color:var(--color-brand-600)] focus-visible:ring-offset-2",
          ),
          cancelButton: cn(
            "bg-[color:var(--color-neutral-100)]",
            "text-[color:var(--color-neutral-700)]",
            "rounded-md px-3 py-1 text-sm font-medium",
            "dark:bg-[color:var(--color-neutral-800)]",
            "dark:text-[color:var(--color-neutral-300)]",
          ),
          closeButton: cn(
            "border-[color:var(--color-neutral-200)]",
            "bg-[color:var(--color-neutral-50)]",
            "text-[color:var(--color-neutral-700)]",
            "dark:border-[color:var(--color-neutral-800)]",
            "dark:bg-[color:var(--color-neutral-900)]",
            "dark:text-[color:var(--color-neutral-300)]",
          ),
          success: "group-[.toaster]:text-[color:var(--color-success-600)]",
          error: "group-[.toaster]:text-[color:var(--color-danger-600)]",
          warning: "group-[.toaster]:text-[color:var(--color-warn-600)]",
          info: "group-[.toaster]:text-[color:var(--color-brand-600)]",
        },
      }}
      {...props}
    />
  );
}
Toaster.displayName = "Toaster";

export { Toaster, toast };
export type { ToasterProps };
