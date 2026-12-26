"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import apiFetch from "@/lib/api";
import { toast, success, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { FileText, Trash2, RefreshCw } from "lucide-react";
import type { ResumeDetailResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function ResumeDetailPage() {
  const params = useParams();
  const resumeId = params.resumeId as string;
  const router = useRouter();
  const [resume, setResume] = useState<ResumeDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await apiFetch<ResumeDetailResponse>(`/api/v1/resumes/${resumeId}`);
        if (!cancelled) setResume(data);
      } catch {
        error("Failed to load resume");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => { cancelled = true; };
  }, [resumeId]);

  if (loading) return <div className="flex items-center justify-center min-h-[300px]">Loading...</div>;
  if (!resume) return <div className="flex items-center justify-center min-h-[300px]">Resume not found.</div>;

  const statusColor = resume.parse_status === "completed" ? "bg-green-500/10 text-green-400 border-green-500/20" : "bg-amber-500/10 text-amber-400 border-amber-500/20";

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <Link href="/resumes" className="text-sm font-medium text-blue-400 hover:underline">← Back to resumes</Link>
        <div className="flex items-center gap-2">
          <Button
            onClick={() => window.location.reload()}
            variant="outline"
            size="icon"
            className="h-9 w-9"
          >
            <RefreshCw className="h-4 w-4" />
          </Button>
          <Button
            onClick={handleDelete}
            variant="destructive"
            className="h-9"
          >
            <Trash2 className="h-4 w-4 mr-2" /> Delete
          </Button>
        </div>
      </div>

      <Card className="border-slate-800">
        <CardHeader>
          <CardTitle>{resume.original_filename}</CardTitle>
          <p className="text-sm text-slate-500">
            {resume.file_type} · {(resume.file_size / 1024).toFixed(1)} KB · Uploaded {new Date(resume.uploaded_at).toLocaleDateString()}
          </p>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <Badge variant={resume.parse_status === "completed" ? "success" : "default"} className={cn(statusColor, "text-xs")}>
              {resume.parse_status}
            </Badge>
          </div>
          {resume.extracted_text && (
            <div className="col-span-2">
              <h4 className="text-sm font-medium text-slate-300 mb-2">Extracted Text (preview)</h4>
              <div className="rounded border border-slate-800 bg-slate-900 p-4 font-mono text-xs text-slate-400 max-h-64 overflow-y-auto">
                {resume.extracted_text.slice(0, 500)}{resume.extracted_text.length > 500 ? "…" : null}
              </div>
            </div>
          )}
        </CardContent>
        <CardFooter className="p-4">
          <h4 className="text-sm font-medium text-slate-300 mb-3">Extracted Skills ({resume.extracted_skills.length})</h4>
          {resume.extracted_skills.length === 0 ? (
            <p className="text-sm text-slate-500">No skills extracted yet.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {resume.extracted_skills.map((s) => (
                <span
                  key={s.id}
                  className={cn(
                    "px-2.5 py-1 rounded border text-xs font-medium",
                    s.evidence_status === "sufficient"
                      ? "bg-green-500/10 border-green-500/20 text-green-400"
                      : "bg-slate-800 border-slate-700 text-slate-400"
                  )}
                >
                  {s.skill.name} {s.evidence_status !== "sufficient" && <span className="ml-1 opacity-50">({s.evidence_status})</span>}
                </span>
              ))}
            </div>
          )}
        </CardFooter>
      </Card>
    </div>
  );

  async function handleDelete() {
    if (!confirm("Delete this resume? This cannot be undone.")) return;
    try {
      await apiFetch(`/api/v1/resumes/${resumeId}`, { method: "DELETE" });
      success("Resume deleted");
      router.push("/resumes");
    } catch {
      error("Failed to delete resume");
    }
  }
}
