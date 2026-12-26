"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, useEffect } from "react";
import {
  LayoutDashboard,
  FileText,
  Briefcase,
  GraduationCap,
  History,
  BookOpen,
  Settings,
  User,
  LogOut,
  Menu,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const navItems = [
  { name: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { name: "My Resumes", href: "/resumes", icon: FileText },
  { name: "Job Descriptions", href: "/jobs", icon: Briefcase },
  { name: "Skill Analysis", href: "/skill-analysis", icon: GraduationCap },
  { name: "Interviews", href: "/interviews", icon: History },
  { name: "Knowledge Library", href: "/knowledge", icon: BookOpen },
  { name: "Settings", href: "/settings", icon: Settings },
];

export function Sidebar({ className, onLogout }: { className?: string; onLogout: () => void }) {
  const pathname = usePathname();

  return (
    <aside
      className={cn(
        "fixed inset-y-0 left-0 z-50 w-64 border-r border-slate-800 bg-slate-900 flex flex-col transform transition-transform duration-300 -translate-x-full lg:translate-x-0 lg:static lg:z-auto lg:border-r lg:bg-slate-900",
        className
      )}
    >
      <div className="flex h-16 items-center justify-between px-6 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded bg-slate-800 flex items-center justify-center">
            <span className="text-xs font-bold text-blue-400">M</span>
          </div>
          <span className="font-bold text-xl tracking-tight text-slate-100">MockMate</span>
        </div>
      </div>

      <nav className="flex-1 px-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.name}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-slate-800 text-slate-50"
                  : "text-slate-400 hover:bg-slate-800 hover:text-slate-50"
              )}
            >
              <Icon className="h-5 w-5" />
              {item.name}
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-800">
        <Button
          onClick={onLogout}
          variant="ghost"
          className="w-full flex items-center gap-3 text-sm text-slate-400 hover:text-red-400 hover:bg-transparent"
        >
          <LogOut className="h-4 w-4" /> <span>Sign out</span>
        </Button>
      </div>
    </aside>
  );
}

export function MobileSidebar({ className, isOpen, onClose, onLogout }: { className?: string; isOpen: boolean; onClose: () => void; onLogout: () => void }) {
  const pathname = usePathname();

  return (
    <div
      className={cn(
        "fixed inset-0 z-[60] flex flex-col lg:hidden transform transition-transform duration-300",
        isOpen ? "translate-x-0" : "-translate-x-full",
        className
      )}
    >
      <div className="flex h-16 items-center justify-between px-6 border-b border-slate-800 bg-slate-900">
        <span className="font-bold text-xl tracking-tight text-slate-100">MockMate</span>
        <button
          className="p-2 text-slate-400 hover:text-slate-100"
          onClick={onClose}
          aria-label="Close menu"
        >
          <X className="h-6 w-6" />
        </button>
      </div>

      <nav className="flex-1 px-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.name}
              href={item.href}
              onClick={onClose}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium transition-colors block",
                isActive
                  ? "bg-slate-800 text-slate-50"
                  : "text-slate-400 hover:bg-slate-800 hover:text-slate-50"
              )}
            >
              <Icon className="h-5 w-5" />
              {item.name}
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-800">
        <Button
          variant="destructive"
          className="w-full flex items-center gap-3 text-sm"
          onClick={() => { onClose(); onLogout(); }}
        >
          <LogOut className="h-4 w-4" /> <span>Sign out</span>
        </Button>
      </div>
    </div>
  );
}

export function MobileOverlay({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  if (!isOpen) return null;
  return (
    <div
      className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur lg:hidden"
      onClick={onClose}
    />
  );
}
