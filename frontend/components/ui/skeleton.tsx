import * as React from "react";

import { cn } from "@/lib/utils";

export type SkeletonProps = React.HTMLAttributes<HTMLDivElement>;

function Skeleton({ className, ...props }: SkeletonProps) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-md bg-[color:var(--color-neutral-200)] motion-reduce:animate-none dark:bg-[color:var(--color-neutral-800)]",
        className,
      )}
      {...props}
    />
  );
}

export { Skeleton };
