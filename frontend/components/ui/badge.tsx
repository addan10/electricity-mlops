import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[color:var(--color-brand-600)] focus-visible:ring-offset-2 focus-visible:ring-offset-[color:var(--color-neutral-50)] dark:focus-visible:ring-offset-[color:var(--color-neutral-950)]",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-[color:var(--color-brand-600)] text-white",
        secondary:
          "border-transparent bg-[color:var(--color-neutral-200)] text-[color:var(--color-neutral-900)] dark:bg-[color:var(--color-neutral-800)] dark:text-[color:var(--color-neutral-100)]",
        destructive:
          "border-transparent bg-[color:var(--color-danger-500)] text-white",
        outline:
          "border-[color:var(--color-neutral-300)] bg-transparent text-[color:var(--color-neutral-900)] dark:border-[color:var(--color-neutral-700)] dark:text-[color:var(--color-neutral-100)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

export { Badge, badgeVariants };
