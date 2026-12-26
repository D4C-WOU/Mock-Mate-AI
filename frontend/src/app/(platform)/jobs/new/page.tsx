"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { toast, success, error } from "@/lib/toast";
import apiFetch from "@/lib/api";
import type { JobDescriptionCreateRequest } from "@/types/api";

const createSchema = z.object({
  title: z.string().min(1, "Title is required").max(255),
  company_name: z.string().max(255).optional(),
  raw_text: z.string().min(10, "Job description must be at least 10 characters").max(50000),
  experience_requirement: z.string().max(120).optional(),
});

export default function NewJobPage() {
  const router = useRouter();
  const [creating, setCreating] = useState(false);

  const form = useForm<z.infer<typeof createSchema>>({
    resolver: zodResolver(createSchema),
    defaultValues: { title: "", company_name: "", raw_text: "", experience_requirement: "" },
  });

  const onSubmit = async (values: z.infer<typeof createSchema>) => {
    setCreating(true);
    try {
      const data = await apiFetch<JobDescriptionCreateRequest & { id: string }>(
        "/api/v1/job-descriptions",
        { method: "POST", body: JSON.stringify(values) }
      );
      success("Job description created");
      router.push(`/jobs/${data.id}`);
    } catch {
      error("Failed to create job description");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <Card className="w-full max-w-2xl">
        <CardHeader>
          <CardTitle>Add Job Description</CardTitle>
          <CardDescription>Paste a job description to extract required and preferred skills.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="title">Job Title</Label>
              <Input id="title" placeholder="e.g. Senior Backend Engineer" {...form.register("title")} />
              {form.formState.errors.title && (
                <p className="text-xs text-red-400">{form.formState.errors.title.message}</p>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="company_name">Company Name (optional)</Label>
              <Input id="company_name" placeholder="e.g. Acme Corp" {...form.register("company_name")} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="raw_text">Job Description</Label>
              <Textarea
                id="raw_text"
                rows={10}
                placeholder="Paste the full job description text here..."
                {...form.register("raw_text")}
              />
              {form.formState.errors.raw_text && (
                <p className="text-xs text-red-400">{form.formState.errors.raw_text.message}</p>
              )}
              <p className="text-xs text-slate-500">Minimum 10 characters</p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="experience_requirement">Experience Requirement (optional)</Label>
              <Input id="experience_requirement" placeholder="e.g. 3+ years" {...form.register("experience_requirement")} />
            </div>
          </form>
        </CardContent>
        <CardFooter className="flex justify-between">
          <Button variant="outline" asChild className="h-9">
            <Link href="/jobs">Cancel</Link>
          </Button>
          <Button type="submit" className="bg-blue-600 hover:bg-blue-700 h-9" disabled={creating}>
            {creating ? "Creating..." : "Create Job Description"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
