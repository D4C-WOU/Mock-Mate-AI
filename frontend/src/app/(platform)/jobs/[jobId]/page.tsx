"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import apiFetch from "@/lib/api";
import { toast, success, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Briefcase, Trash2, RefreshCw } from "lucide-react";
import type { JobDescriptionDetailResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function JobDetailPage() {
  const params = useParams();
  const router = useRouter();
  const jobId = params.jobId as string;
  const [job, setJob] = useState<JobDescriptionDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await apiFetch<JobDescriptionDetailResponse>(`/api/v1/job-descriptions/${jobId}`);
        if (!cancelled) setJob(data);
      } catch {
        error("Failed to load job description");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => { cancelled = true; };
  }, [jobId]);

  if (loading) return <div className="flex items-center justify-center min-h-[300px]">Loading...</div>;
  if (!job) return <div className="flex items-center justify-center min-h-[300px]">Job not found.</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <Link href="/jobs" className="text-sm font-medium text-blue-400 hover:underline">← Back to jobs</Link>
        <div className="flex items-center gap-2">
          <Button onClick={() => window.location.reload()} variant="outline" size="icon" className="h-9 w-9">
            <RefreshCw className="h-4 w-4" />
          </Button>
          <Button onClick={handleDelete} variant="destructive" className="h-9">
            <Trash2 className="h-4 w-4 mr-2" /> Delete
          </Button>
        </div>
      </div>

      <Card className="border-slate-800">
        <CardHeader>
          <div className="flex items-start justify-between gap-2">
            <div>
              <CardTitle>{job.title}</CardTitle>
              {job.company_name && <p className="text-sm text-slate-400">{job.company_name}</p>}
              {job.experience_requirement && (
                <p className="text-sm text-slate-400">{job.experience_requirement}</p>
              )}
            </div>
            <Badge className="text-xs">Created {new Date(job.created_at).toLocaleDateString()}</Badge>
          </div>
        </CardHeader>
        <CardContent className="py-4">
          <div className="rounded border border-slate-800 bg-slate-900 p-4 text-sm text-slate-300 max-h-96 overflow-y-auto whitespace-pre-wrap">
            {job.raw_text}
          </div>
        </CardContent>
        <CardContent className="pt-0">
          <h4 className="text-sm font-medium text-slate-300 mb-3">Required Skills ({job.skill_requirements.length})</h4>
          {job.skill_requirements.length === 0 ? (
            <p className="text-sm text-slate-500">No skills extracted.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {job.skill_requirements.map((s) => (
                <span
                  key={s.id}
                  className={cn(
                    "px-2.5 py-1 rounded border text-xs font-medium",
                    s.requirement_type === "required"
                      ? "bg-blue-500/10 border-blue-500/20 text-blue-400"
                      : "bg-slate-800 border-slate-700 text-slate-400"
                  )}
                >
                  {s.skill_name} <span className="ml-1 opacity-60 text-[10px] uppercase">{s.requirement_type}</span>
                </span>
              ))}
            </div>
          )}
        </CardContent>
        <CardFooter className="p-4 flex items-center justify-between">
          <Link href={`/skill-analysis?job=${jobId}`} className="text-sm font-medium text-blue-400 hover:text-blue-300">
            Analyze skill gap →
          </Link>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span>{job.skill_requirements.length} skills</span>
          </div>
        </CardFooter>
      </Card>
    </div>
  );

  async function handleDelete() {
    if (!confirm("Delete this job description? This cannot be undone.")) return;
    try {
      await apiFetch(`/api/v1/job-descriptions/${jobId}`, { method: "DELETE" });
      success("Job description deleted");
      router.push("/jobs");
    } catch {
      error("Failed to delete job description");
    }
  }
}
