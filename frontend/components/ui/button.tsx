"use client";

import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[color:var(--color-brand-600)] focus-visible:ring-offset-2 focus-visible:ring-offset-[color:var(--color-neutral-50)] dark:focus-visible:ring-offset-[color:var(--color-neutral-950)] disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "bg-[color:var(--color-brand-600)] text-white hover:bg-[color:var(--color-brand-700)] active:bg-[color:var(--color-brand-800)]",
        destructive:
          "bg-[color:var(--color-danger-500)] text-white hover:bg-[color:var(--color-danger-600)] active:bg-[color:var(--color-danger-700)]",
        outline:
          "border border-[color:var(--color-neutral-300)] bg-transparent text-[color:var(--color-neutral-900)] hover:bg-[color:var(--color-neutral-100)] dark:border-[color:var(--color-neutral-700)] dark:text-[color:var(--color-neutral-100)] dark:hover:bg-[color:var(--color-neutral-800)]",
        ghost:
          "bg-transparent text-[color:var(--color-neutral-900)] hover:bg-[color:var(--color-neutral-100)] dark:text-[color:var(--color-neutral-100)] dark:hover:bg-[color:var(--color-neutral-800)]",
        link:
          "bg-transparent text-[color:var(--color-brand-600)] underline-offset-4 hover:underline dark:text-[color:var(--color-brand-400)]",
      },
      size: {
        default: "h-10 px-4 py-2",
        sm: "h-9 rounded-md px-3 text-xs",
        lg: "h-11 rounded-md px-6 text-base",
        icon: "h-10 w-10",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, type, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        ref={ref}
        type={asChild ? undefined : type ?? "button"}
        className={cn(buttonVariants({ variant, size }), className)}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
