"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import apiFetch from "@/lib/api";
import { toast, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Activity,
  ClipboardList,
  FileText,
  TrendingUp,
  User,
  CheckCircle2,
  AlertCircle,
  Clock,
} from "lucide-react";
import type { UserResponse, InterviewSessionResponse, ResumeResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

interface DashboardData {
  user: UserResponse | null;
  interviews: InterviewSessionResponse[];
  resumes: ResumeResponse[];
  loading: boolean;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState<DashboardData>({
    user: null,
    interviews: [],
    resumes: [],
    loading: true,
  });

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const [interviewsRes, resumesRes] = await Promise.all([
          apiFetch<InterviewSessionResponse[]>("/api/v1/interviews?limit=5"),
          apiFetch<ResumeResponse[]>("/api/v1/resumes?limit=5"),
        ]);
        if (!cancelled) {
          setData((prev) => ({
            ...prev,
            interviews: interviewsRes,
            resumes: resumesRes,
            loading: false,
          }));
        }
      } catch {
        if (!cancelled) setData((prev) => ({ ...prev, loading: false }));
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const completedInterviews = data.interviews.filter((i) => i.status === "completed");
  const activeInterviews = data.interviews.filter((i) => i.status !== "completed");

  if (data.loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3 animate-pulse">
          <div className="h-8 w-24 rounded bg-slate-800" />
          <div className="h-4 w-12 rounded bg-slate-800" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Dashboard</h1>
          <p className="text-slate-400">
            Welcome back, {user?.candidate_profile?.full_name ?? user?.email}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link href="/interviews/new">
            <Button className="bg-blue-600 hover:bg-blue-700">New Interview</Button>
          </Link>
          <Link href="/resumes/new">
            <Button variant="outline">Upload Resume</Button>
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <StatCard
          title="Total Interviews"
          value={data.interviews.length}
          icon={Activity}
          trend="+12% this month"
        />
        <StatCard
          title="Completed"
          value={completedInterviews.length}
          icon={CheckCircle2}
          variant="success"
        />
        <StatCard
          title="In Progress"
          value={activeInterviews.length}
          icon={ClipboardList}
          variant="warning"
        />
        <StatCard
          title="Resumes"
          value={data.resumes.length}
          icon={FileText}
        />
      </div>

      <Tabs defaultValue="recent" className="mt-4">
        <TabsList className="grid w-full grid-cols-1 lg:grid-cols-2 gap-4 p-1 border border-slate-800 rounded-xl bg-slate-900">
          <TabsTrigger value="recent" className="data-[state=active]:bg-blue-600/10 data-[state=active]:text-blue-400">
            Recent Interviews
          </TabsTrigger>
          <TabsTrigger value="resumes" className="data-[state=active]:bg-blue-600/10 data-[state=active]:text-blue-400">
            Recent Resumes
          </TabsTrigger>
        </TabsList>
        <TabsContent value="recent" className="mt-4">
          <EmptyOrList
            title="No interviews yet"
            description="Start your first interview to track progress."
            items={data.interviews}
            renderItem={(i) => <InterviewCard item={i} />}
            emptyIcon={AlertCircle}
          />
        </TabsContent>
        <TabsContent value="resumes" className="mt-4">
          <EmptyOrList
            title="No resumes uploaded"
            description="Upload your resume to extract skills and start interviews."
            items={data.resumes}
            renderItem={(r) => <ResumeCard item={r} />}
            emptyIcon={FileText}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function StatCard({
  title,
  value,
  icon: Icon,
  variant = "default",
  trend,
}: {
  title: string;
  value: number;
  icon: React.ComponentType<{ className?: string }>;
  variant?: "default" | "success" | "warning";
  trend?: string;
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
        {trend && <p className="text-xs text-slate-500 mt-1">{trend}</p>}
      </CardContent>
    </Card>
  );
}

function InterviewCard({ item }: { item: InterviewSessionResponse }) {
  const statusColor =
    item.status === "completed"
      ? "bg-green-500/10 text-green-400 border-green-500/20"
      : "bg-amber-500/10 text-amber-400 border-amber-500/20";
  return (
    <Card key={item.id} className="border-slate-800 hover:border-slate-700 transition-border">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1">
            <h3 className="font-medium text-slate-200">{item.title}</h3>
            <p className="text-xs text-slate-500 mt-1">
              {item.category} · {item.difficulty}
            </p>
          </div>
          <Badge variant={item.status === "completed" ? "success" : "default"} className="text-xs">
            {item.status}
          </Badge>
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
          Continue
        </Link>
      </CardFooter>
    </Card>
  );
}

function ResumeCard({ item }: { item: ResumeResponse }) {
  return (
    <Card key={item.id} className="border-slate-800 hover:border-slate-700 transition-border">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1">
            <h3 className="font-medium text-slate-200">{item.original_filename}</h3>
            <p className="text-xs text-slate-500 mt-1">{item.parse_status}</p>
          </div>
        </div>
        <div className="flex items-center justify-between mt-3 text-xs text-slate-500">
          <span>{(item.file_size / 1024).toFixed(0)} KB</span>
          <span>{new Date(item.uploaded_at).toLocaleDateString()}</span>
        </div>
      </CardContent>
    </Card>
  );
}

function EmptyOrList({
  title,
  description,
  items,
  renderItem,
  emptyIcon: EmptyIcon,
}: {
  title: string;
  description: string;
  items: any[];
  renderItem: (item: any) => React.ReactNode;
  emptyIcon: React.ComponentType<{ className?: string }>;
}) {
  if (items.length === 0) {
    return (
      <Card className="border-slate-800">
        <CardContent className="p-8 text-center">
          <EmptyIcon className="h-10 w-10 mx-auto text-slate-600 mb-3" />
          <h3 className="font-medium text-slate-200">{title}</h3>
          <p className="text-sm text-slate-500 mt-1">{description}</p>
        </CardContent>
      </Card>
    );
  }
  return <div className="space-y-3">{items.map(renderItem)}</div>;
}
