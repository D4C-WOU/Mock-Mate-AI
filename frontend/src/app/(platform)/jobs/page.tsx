"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import apiFetch from "@/lib/api";
import { toast, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Briefcase, Plus, AlertCircle } from "lucide-react";
import type { JobDescriptionResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function JobsPage() {
  const [jobs, setJobs] = useState<JobDescriptionResponse[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await apiFetch<JobDescriptionResponse[]>("/api/v1/job-descriptions?limit=50");
        if (!cancelled) setJobs(data);
      } catch {
        error("Failed to load job descriptions");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => { cancelled = true; };
  }, []);

  if (loading) return <div className="flex items-center justify-center min-h-[300px]">Loading jobs...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Job Descriptions</h1>
          <p className="text-slate-400">Save and analyze job descriptions to identify skill gaps.</p>
        </div>
        <Link href="/jobs/new">
          <Button className="bg-blue-600 hover:bg-blue-700">
            <Plus className="h-4 w-4 mr-2" /> Add Job Description
          </Button>
        </Link>
      </div>

      {jobs.length === 0 ? (
        <Card className="border-slate-800">
          <CardContent className="p-8 text-center">
            <AlertCircle className="h-10 w-10 mx-auto text-slate-600 mb-3" />
            <h3 className="font-medium text-slate-200">No job descriptions yet</h3>
            <p className="text-sm text-slate-500 mt-1">Add a job description to compare against your resume skills.</p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {jobs.map((j) => (
            <JobCard key={j.id} job={j} />
          ))}
        </div>
      )}
    </div>
  );
}

function JobCard({ job }: { job: JobDescriptionResponse }) {
  return (
    <Card key={job.id} className="border-slate-800 hover:border-slate-700 transition-border group">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1">
            <Link href={`/jobs/${job.id}`} className="font-medium text-slate-200 hover:text-blue-400">
              {job.title}
            </Link>
            {job.company_name && (
              <p className="text-xs text-slate-500 mt-1">{job.company_name}</p>
            )}
            {job.experience_requirement && (
              <p className="text-xs text-slate-500 mt-1">{job.experience_requirement}</p>
            )}
          </div>
          <span className="text-xs text-slate-500">{new Date(job.created_at).toLocaleDateString()}</span>
        </div>
      </CardContent>
      <CardFooter className="p-3 pt-2">
        <Link href={`/jobs/${job.id}`} className="text-xs font-medium text-blue-400 hover:text-blue-300">
          Open details
        </Link>
      </CardFooter>
    </Card>
  );
}
