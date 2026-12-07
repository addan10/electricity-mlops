"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

export type InputProps = React.InputHTMLAttributes<HTMLInputElement>;

const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type, ...props }, ref) => {
    return (
      <input
        ref={ref}
        type={type ?? "text"}
        className={cn(
          "flex h-10 w-full rounded-md border border-[color:var(--color-neutral-300)] bg-[color:var(--color-neutral-50)] px-3 py-2 text-sm text-[color:var(--color-neutral-900)] shadow-sm transition-colors",
          "placeholder:text-[color:var(--color-neutral-500)]",
          "file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-[color:var(--color-neutral-900)]",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[color:var(--color-brand-600)] focus-visible:ring-offset-2 focus-visible:ring-offset-[color:var(--color-neutral-50)]",
          "disabled:cursor-not-allowed disabled:opacity-50",
          "aria-[invalid=true]:border-[color:var(--color-danger-500)] aria-[invalid=true]:focus-visible:ring-[color:var(--color-danger-500)]",
          "dark:border-[color:var(--color-neutral-700)] dark:bg-[color:var(--color-neutral-900)] dark:text-[color:var(--color-neutral-100)] dark:placeholder:text-[color:var(--color-neutral-500)] dark:focus-visible:ring-offset-[color:var(--color-neutral-950)]",
          className,
        )}
        {...props}
      />
    );
  },
);
Input.displayName = "Input";

export { Input };
