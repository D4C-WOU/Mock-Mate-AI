"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import apiFetch from "@/lib/api";
import { toast, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { History, Clock, AlertCircle, CheckCircle2 } from "lucide-react";
import type { InterviewSessionResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function InterviewsPage() {
  const [interviews, setInterviews] = useState<InterviewSessionResponse[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await apiFetch<InterviewSessionResponse[]>(
          "/api/v1/interviews?limit=100"
        );
        if (!cancelled) setInterviews(data);
      } catch {
        error("Failed to load interviews");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3 animate-pulse">
          <div className="h-8 w-24 rounded bg-slate-800" />
          <div className="h-4 w-12 rounded bg-slate-800" />
        </div>
      </div>
    );
  }

  const completed = interviews.filter((i) => i.status === "completed");
  const active = interviews.filter((i) => i.status !== "completed");

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Interview History</h1>
          <p className="text-slate-400">
            Track your past and in-progress interview sessions.
          </p>
        </div>
        <Link href="/interviews/new">
          <Button className="bg-blue-600 hover:bg-blue-700">
            <History className="h-4 w-4 mr-2" /> New Interview
          </Button>
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <StatCard title="Total" value={interviews.length} icon={History} />
        <StatCard
          title="Completed"
          value={completed.length}
          icon={CheckCircle2}
          variant="success"
        />
        <StatCard title="In Progress" value={active.length} icon={Clock} variant="warning" />
        <StatCard
          title="Completed"
          value={completed.length}
          icon={CheckCircle2}
        />
      </div>

      {interviews.length === 0 ? (
        <Card className="border-slate-800">
          <CardContent className="p-8 text-center">
            <AlertCircle className="h-10 w-10 mx-auto text-slate-600 mb-3" />
            <h3 className="font-medium text-slate-200">No interviews yet</h3>
            <p className="text-sm text-slate-500 mt-1">
              Start your first mock interview to build your history.
            </p>
            <Button
              asChild
              className="mt-4 bg-blue-600 hover:bg-blue-700"
              onClick={() => {}}
            >
              <Link href="/interviews/new">Create Interview</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {interviews.map((i) => (
            <InterviewRow key={i.id} item={i} />
          ))}
        </div>
      )}
    </div>
  );
}

function StatCard({
  title,
  value,
  icon: Icon,
  variant = "default",
}: {
  title: string;
  value: number;
  icon: React.ComponentType<{ className?: string }>;
  variant?: "default" | "success" | "warning";
}) {
  const variantColors = {
    default: "text-slate-300 border-slate-800",
    success: "text-green-400 border-green-500/20",
    warning: "text-amber-400 border-amber-500/20",
  };
  return (
    <Card className="border-slate-800">
      <CardHeader className="flex flex-row items-center justify-between py-4">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>
        <Icon className={cn("h-4 w-4", variantColors[variant])} />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold text-slate-100">{value}</div>
      </CardContent>
    </Card>
  );
}

function InterviewRow({ item }: { item: InterviewSessionResponse }) {
  const statusColor =
    item.status === "completed"
      ? "bg-green-500/10 text-green-400 border-green-500/20"
      : "bg-amber-500/10 text-amber-400 border-amber-500/20";
  return (
    <Card key={item.id} className="border-slate-800 hover:border-slate-700 transition-border">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1">
            <Link
              href={`/interviews/${item.id}`}
              className="font-medium text-slate-200 hover:text-blue-400"
            >
              {item.title}
            </Link>
            <p className="text-xs text-slate-500 mt-1">
              {item.category} · {item.difficulty}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant={item.status === "completed" ? "success" : "default"} className="text-xs">
              {item.status}
            </Badge>
          </div>
        </div>
        <div className="flex items-center justify-between mt-3 text-xs text-slate-500">
          <span>{item.max_questions} questions</span>
          <span>{new Date(item.created_at).toLocaleDateString()}</span>
        </div>
      </CardContent>
      <CardFooter className="p-3 pt-2">
        <Link
          href={`/interviews/${item.id}`}
          className="text-xs font-medium text-blue-400 hover:text-blue-300"
        >
          Open Interview
        </Link>
      </CardFooter>
    </Card>
  );
}
