"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export interface SheetProps {
  children?: React.ReactNode;
}

export interface SheetContentProps
  extends React.HTMLAttributes<HTMLDivElement> {}

const Sheet = ({ children }: SheetProps) => {
  return <div className="fixed inset-0 z-50 outnone">{children}</div>;
};

const SheetContent = React.forwardRef<HTMLDivElement, SheetContentProps>(
  ({ className, ...props }, ref) => (
    <div
      ref={ref}
      className={cn(
        "fixed right-0 top-0 z-50 h-full w-full overflow-hidden border-l border-slate-800 bg-slate-900 shadow-2xl",
        className
      )}
      {...props}
    />
  )
);
SheetContent.displayName = "SheetContent";

export { Sheet, SheetContent };
