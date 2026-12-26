"use client";

import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { Bell, Search, User as UserIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import Link from "next/link";

export function Header({ className }: { className?: string }) {
  const pathname = usePathname();
  const [search, setSearch] = useState("");

  return (
    <header
      className={cn(
        "sticky top-0 z-40 flex h-16 items-center gap-4 border-b border-slate-800 bg-slate-900/95 backdrop-blur px-6",
        className
      )}
    >
      <div className="flex items-center gap-4">
        <div className="hidden lg:flex items-center gap-2 relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
          <Input
            type="search"
            placeholder="Search interviews, resumes, jobs..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-10 w-64"
          />
        </div>
        <Button variant="ghost" size="icon" className="hidden lg:block">
          <Bell className="h-5 w-5" />
        </Button>
      </div>

      <div className="flex-1" />

      <div className="flex items-center gap-3">
        <Link href="/dashboard" className="flex items-center gap-2 text-sm font-medium text-slate-300 hover:text-slate-100">
          <UserIcon className="h-5 w-5" />
          <span className="hidden sm:inline">Dashboard</span>
        </Link>
      </div>
    </header>
  );
}

export function MobileHeader({ onMenu }: { onMenu: () => void }) {
  return (
    <header className="sticky top-0 z-40 flex h-16 items-center justify-between border-b border-slate-800 bg-slate-900/95 backdrop-blur px-4">
      <Button variant="ghost" size="icon" onClick={onMenu} aria-label="Open menu">
        <span className="relative z-10 flex items-center gap-2">
          <MenuIcon className="h-6 w-6" />
        </span>
      </Button>
      <div className="flex items-center gap-2 text-sm font-medium text-slate-300">MockMate</div>
      <div className="w-10" />
    </header>
  );
}

function MenuIcon({ className }: { className?: string }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      className={cn("h-6 w-6", className)}
      fill="none"
      viewBox="0 0 24 24"
      stroke="currentColor"
    >
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  );
}
