"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import apiFetch from "@/lib/api";
import { toast, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { FileText, Plus, AlertCircle, Trash2, RefreshCw } from "lucide-react";
import type { ResumeResponse, ResumeDetailResponse, CandidateSkillResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function ResumesPage() {
  const [resumes, setResumes] = useState<ResumeResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("list");

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await apiFetch<ResumeResponse[]>("/api/v1/resumes?limit=50");
        if (!cancelled) setResumes(data);
      } catch {
        error("Failed to load resumes");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => { cancelled = true; };
  }, []);

  if (loading) {
    return <div className="flex items-center justify-center min-h-[300px]">Loading resumes...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">My Resumes</h1>
          <p className="text-slate-400">Upload and manage your resumes. Skills are extracted automatically.</p>
        </div>
        <Link href="/resumes/new">
          <Button className="bg-blue-600 hover:bg-blue-700">
            <Plus className="h-4 w-4 mr-2" /> Upload Resume
          </Button>
        </Link>
      </div>

      <Tabs defaultValue="list" value={activeTab} onValueChange={setActiveTab} className="w-full max-w-md">
        <TabsList>
          <TabsTrigger value="list">All Resumes</TabsTrigger>
          <TabsTrigger value="skills">Extracted Skills</TabsTrigger>
        </TabsList>
        <TabsContent value="list" className="mt-4">
          {resumes.length === 0 ? (
            <Card className="border-slate-800">
              <CardContent className="p-8 text-center">
                <AlertCircle className="h-10 w-10 mx-auto text-slate-600 mb-3" />
                <h3 className="font-medium text-slate-200">No resumes yet</h3>
                <p className="text-sm text-slate-500 mt-1">Upload your first resume to get started.</p>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {resumes.map((r) => (
                <ResumeListItem key={r.id} resume={r} />
              ))}
            </div>
          )}
        </TabsContent>
        <TabsContent value="skills" className="mt-4">
          <p className="text-sm text-slate-500">View aggregated skills across all your resumes.</p>
          <Link href="/resumes/new" className="text-xs font-medium text-blue-400 hover:underline mt-2 inline-block">
            Upload a resume to extract skills
          </Link>
        </TabsContent>
      </Tabs>
    </div>
  );
}

function ResumeListItem({ resume }: { resume: ResumeResponse }) {
  const statusColor = resume.parse_status === "completed" ? "bg-green-500/10 text-green-400" : "bg-amber-500/10 text-amber-400";
  return (
    <Card key={resume.id} className="border-slate-800 hover:border-slate-700 transition-border group">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1">
            <Link href={`/resumes/${resume.id}`} className="font-medium text-slate-200 hover:text-blue-400">
              {resume.original_filename}
            </Link>
            <p className="text-xs text-slate-500 mt-1">
              {resume.file_type} · {(resume.file_size / 1024).toFixed(1)} KB
            </p>
          </div>
          <Badge variant={resume.parse_status === "completed" ? "success" : "default"} className={cn(statusColor, "text-xs")}>
            {resume.parse_status}
          </Badge>
        </div>
      </CardContent>
      <CardFooter className="p-3 pt-2 flex items-center justify-between">
        <span className="text-xs text-slate-500">{new Date(resume.uploaded_at).toLocaleDateString()}</span>
        <Link href={`/resumes/${resume.id}`} className="text-xs font-medium text-blue-400 hover:text-blue-300">
          View details
        </Link>
      </CardFooter>
    </Card>
  );
}
