"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { FileText, Upload, AlertCircle, CheckCircle2 } from "lucide-react";
import { toast, success, error } from "@/lib/toast";
import apiFetch from "@/lib/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function NewResumePage() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploaded, setUploaded] = useState<{ id: string; filename: string } | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (!selected) return;
    if (selected.type !== "application/pdf") {
      error("Only PDF files are supported.");
      return;
    }
    const maxSize = 5 * 1024 * 1024; // 5 MB
    if (selected.size > maxSize) {
      error("File must be smaller than 5 MB.");
      return;
    }
    setFile(selected);
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const data = await apiFetch<{ id: string; original_filename: string }>("/api/v1/resumes", {
        method: "POST",
        body: formData,
      });
      setUploaded({ id: data.id, filename: data.original_filename });
      success("Resume uploaded and processed");
    } catch (err) {
      const apiErr = err as { status?: number; message?: string };
      if (apiErr.status === 413) {
        error("File is too large (max 5 MB).");
      } else if (apiErr.status === 415) {
        error("Unsupported file type. Please upload a PDF.");
      } else {
        error("Upload failed. Please try again.");
      }
    } finally {
      setUploading(false);
    }
  };

  if (uploaded) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
        <Card className="w-full max-w-md text-center">
          <CardHeader>
            <CheckCircle2 className="h-12 w-12 mx-auto text-green-400 mb-4" />
            <CardTitle>Resume uploaded</CardTitle>
            <CardDescription>{uploaded.filename} has been processed and skills extracted.</CardDescription>
          </CardHeader>
          <CardFooter>
            <Button onClick={() => router.push(`/resumes/${uploaded.id}`)} className="w-full">
              View Resume
            </Button>
            <Button variant="outline" onClick={() => router.push("/resumes")} className="w-full mt-2">
              Back to Resumes
            </Button>
          </CardFooter>
        </Card>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>Upload Resume</CardTitle>
          <CardDescription>Upload a PDF resume. We&apos;ll extract your skills automatically.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleUpload} className="space-y-4">
            <div className="border-2 border-dashed border-slate-700 rounded-xl p-8 text-center hover:border-slate-500 transition-colors group">
              <Upload className="h-10 w-10 mx-auto text-slate-400 group-hover:text-blue-400 mb-3" />
              <p className="text-sm font-medium text-slate-300">Click to upload or drag and drop</p>
              <p className="text-xs text-slate-500 mt-1">PDF only, max 5 MB</p>
              <input
                type="file"
                accept=".pdf"
                className="sr-only"
                onChange={handleFileChange}
              />
              <button type="button" onClick={() => {
                const el = document.querySelector('input[type="file"]');
                (el as HTMLInputElement)?.click();
              }} className="mt-4 text-xs font-medium text-blue-400 hover:underline">
                Browse files
              </button>
            </div>
            {file && (
              <div className="flex items-center gap-3 px-3 py-2 rounded-lg bg-slate-800/50 border border-slate-700/50">
                <FileText className="h-4 w-4 text-slate-400" />
                <span className="text-sm text-slate-300 truncate">{file.name}</span>
                <button
                  type="button"
                  onClick={() => setFile(null)}
                  className="text-slate-500 hover:text-slate-300"
                >
                  Remove
                </button>
              </div>
            )}
          </form>
        </CardContent>
        <CardFooter>
          <Button type="submit" className="w-full bg-blue-600 hover:bg-blue-700" disabled={!file || uploading}>
            {uploading ? "Processing..." : "Upload Resume"}
          </Button>
          <Button variant="outline" asChild className="w-full mt-2">
            <Link href="/resumes">Cancel</Link>
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
