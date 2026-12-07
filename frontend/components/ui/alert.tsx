import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const alertVariants = cva(
  "relative w-full rounded-lg border px-4 py-3 text-sm [&>svg]:absolute [&>svg]:left-4 [&>svg]:top-4 [&>svg]:size-4 [&>svg~*]:pl-7",
  {
    variants: {
      variant: {
        default:
          "border-[color:var(--color-neutral-200)] bg-[color:var(--color-neutral-50)] text-[color:var(--color-neutral-900)] dark:border-[color:var(--color-neutral-800)] dark:bg-[color:var(--color-neutral-900)] dark:text-[color:var(--color-neutral-100)]",
        destructive:
          "border-[color:var(--color-danger-500)]/40 bg-[color:var(--color-danger-500)]/10 text-[color:var(--color-danger-700)] dark:text-[color:var(--color-danger-300)] [&>svg]:text-[color:var(--color-danger-500)]",
        warn:
          "border-[color:var(--color-warn-500)]/40 bg-[color:var(--color-warn-500)]/10 text-[color:var(--color-warn-700)] dark:text-[color:var(--color-warn-300)] [&>svg]:text-[color:var(--color-warn-500)]",
        success:
          "border-[color:var(--color-success-500)]/40 bg-[color:var(--color-success-500)]/10 text-[color:var(--color-success-700)] dark:text-[color:var(--color-success-300)] [&>svg]:text-[color:var(--color-success-500)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface AlertProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof alertVariants> {}

const Alert = React.forwardRef<HTMLDivElement, AlertProps>(
  ({ className, variant, ...props }, ref) => (
    <div
      ref={ref}
      role="alert"
      className={cn(alertVariants({ variant }), className)}
      {...props}
    />
  ),
);
Alert.displayName = "Alert";

const AlertTitle = React.forwardRef<
  HTMLHeadingElement,
  React.HTMLAttributes<HTMLHeadingElement>
>(({ className, ...props }, ref) => (
  <h5
    ref={ref}
    className={cn("mb-1 font-medium leading-none tracking-tight", className)}
    {...props}
  />
));
AlertTitle.displayName = "AlertTitle";

const AlertDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn("text-sm [&_p]:leading-relaxed", className)}
    {...props}
  />
));
AlertDescription.displayName = "AlertDescription";

export { Alert, AlertTitle, AlertDescription, alertVariants };
