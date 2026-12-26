"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    React.ComponentPropsWithoutRef<typeof Badge> {}

const badgeVariants = {
  default: "border-transparent bg-slate-800 text-slate-50 hover:bg-slate-700",
  secondary:
    "border-transparent bg-slate-900 text-slate-50 hover:bg-slate-800",
  destructive:
    "border-transparent bg-red-600 text-white hover:bg-red-700",
  outline: "border border-slate-700 text-slate-300",
  success: "border-transparent bg-green-600/20 text-green-400",
  warning: "border-transparent bg-amber-600/20 text-amber-400",
} as const;

interface VariantProps {
  variant?: keyof typeof badgeVariants;
}

const Badge = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement> & VariantProps
>(({ className, variant, ...props }, ref) => {
  return (
    <div
      ref={ref}
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-tight transition-colors",
        badgeVariants[variant || "default"],
        className
      )}
      {...props}
    />
  );
});
Badge.displayName = "Badge";

export { Badge };
