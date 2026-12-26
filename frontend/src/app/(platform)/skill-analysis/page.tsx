"use client";

import { Suspense } from "react";
import { useEffect, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import apiFetch from "@/lib/api";
import { toast, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { GraduationCap, AlertCircle, CheckCircle2, ChevronRight } from "lucide-react";
import type { SkillGapResponse, JobDescriptionResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

function SkillAnalysisContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const jobId = searchParams.get("job");
  const [gap, setGap] = useState<SkillGapResponse | null>(null);
  const [job, setJob] = useState<JobDescriptionResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      if (!jobId) {
        setLoading(false);
        return;
      }
      try {
        const [gapData, jobData] = await Promise.all([
          apiFetch<SkillGapResponse>(`/api/v1/job-descriptions/${jobId}/skill-gap`),
          apiFetch<JobDescriptionResponse>(`/api/v1/job-descriptions/${jobId}`),
        ]);
        if (!cancelled) {
          setGap(gapData);
          setJob(jobData);
        }
      } catch {
        error("Failed to load skill gap analysis");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => { cancelled = true; };
  }, [jobId]);

  if (loading) return <div className="flex items-center justify-center min-h-[300px]">Loading analysis...</div>;
  if (!jobId) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px] text-center p-6">
        <AlertCircle className="h-10 w-10 text-slate-600 mb-3" />
        <h3 className="font-medium text-slate-200">Select a job description</h3>
        <p className="text-sm text-slate-500 mt-1">Choose a job from the Job Descriptions page to analyze skill gaps.</p>
        <Link href="/jobs" className="mt-4 text-sm font-medium text-blue-400 hover:underline">Go to Job Descriptions</Link>
      </div>
    );
  }
  if (!gap || !job) return <div className="flex items-center justify-center min-h-[300px]">No data available.</div>;

  const matchPercent = Math.round(gap.match_percentage);

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <Link href="/jobs" className="text-sm font-medium text-blue-400 hover:underline">← Back to jobs</Link>
          <h1 className="text-2xl font-bold text-slate-100 mt-2">Skill Gap Analysis</h1>
          <p className="text-slate-400">{job.title}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <StatCard title="Match" value={`${matchPercent}%`} icon={CheckCircle2} variant="success" />
        <StatCard title="Matched" value={gap.matched_skills.length} icon={CheckCircle2} />
        <StatCard title="Missing Required" value={gap.missing_required_skills.length} icon={AlertCircle} variant="warning" />
        <StatCard title="Missing Preferred" value={gap.missing_preferred_skills.length} icon={AlertCircle} variant="default" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <Card className="border-slate-800">
            <CardHeader>
              <CardTitle>Missing Required Skills</CardTitle>
              <p className="text-sm text-slate-500">Focus on these to meet core requirements.</p>
            </CardHeader>
            <CardContent className="p-0">
              {gap.missing_required_skills.length === 0 ? (
                <div className="p-4 text-center text-sm text-green-400">
                  <CheckCircle2 className="h-4 w-4 inline-block mr-1" /> All required skills matched
                </div>
              ) : (
                <ul className="divide-y divide-slate-800">
                  {gap.missing_required_skills.map((s) => (
                    <li key={s.skill_name + s.normalized_name} className="p-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-sm font-medium text-slate-200">{s.skill_name}</p>
                          {s.evidence_text && (
                            <p className="text-xs text-slate-500 mt-0.5">&quot; {s.evidence_text} &quot;</p>
                          )}
                        </div>
                        <Badge variant="outline" className="text-xs">
                          {s.priority}
                        </Badge>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card className="border-slate-800 mt-4">
            <CardHeader>
              <CardTitle>Missing Preferred Skills</CardTitle>
              <p className="text-sm text-slate-500">Nice-to-have skills to strengthen your profile.</p>
            </CardHeader>
            <CardContent className="p-0">
              {gap.missing_preferred_skills.length === 0 ? (
                <div className="p-4 text-center text-sm text-slate-400">
                  All preferred skills matched
                </div>
              ) : (
                <ul className="divide-y divide-slate-800">
                  {gap.missing_preferred_skills.map((s) => (
                    <li key={s.skill_name + s.normalized_name} className="p-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-sm font-medium text-slate-200">{s.skill_name}</p>
                          {s.evidence_text && (
                            <p className="text-xs text-slate-500 mt-0.5">&quot; {s.evidence_text} &quot;</p>
                          )}
                        </div>
                        <Badge variant="outline" className="text-xs">
                          {s.priority}
                        </Badge>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="lg:col-span-1">
          <Card className="border-slate-800">
            <CardHeader>
              <CardTitle>Matched Skills</CardTitle>
              <p className="text-sm text-slate-500">{gap.matched_skills.length} skills demonstrated</p>
            </CardHeader>
            <CardContent className="p-3">
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {gap.matched_skills.length === 0 ? (
                  <p className="text-xs text-slate-500">No matched skills.</p>
                ) : (
                  gap.matched_skills.map((s) => (
                    <div key={s.skill_name} className="flex items-center justify-between p-2 rounded bg-slate-900/50 text-sm">
                      <span className="text-slate-300">{s.skill_name}</span>
                      <Badge variant="success" className="text-[10px] px-2">
                        {s.requirement_type}
                      </Badge>
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>

          <div className="mt-4">
            <Button onClick={() => router.push(`/interviews/new?job=${jobId}`)} className="w-full bg-blue-600 hover:bg-blue-700">
              Start Interview for This Role
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}

function StatCard({ title, value, icon: Icon, variant = "default" }: { title: string; value: string | number; icon: React.ComponentType<{ className?: string }>; variant?: "default" | "success" | "warning" }) {
  const colors = {
    default: "text-slate-300 border-slate-800",
    success: "text-green-400 border-green-500/20",
    warning: "text-amber-400 border-amber-500/20",
  };
  return (
    <Card className={cn("border-slate-800", colors[variant])}>
      <CardHeader className="flex flex-row items-center justify-between py-4">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>
        <Icon className="h-4 w-4" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold text-slate-100">{value}</div>
      </CardContent>
    </Card>
  );
}

export default function SkillAnalysisPage() {
  return (
    <Suspense fallback={<div className="flex items-center justify-center min-h-[400px]">Loading...</div>}>
      <SkillAnalysisContent />
    </Suspense>
  );
}
