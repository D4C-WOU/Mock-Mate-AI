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
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { toast, success, error } from "@/lib/toast";
import apiFetch from "@/lib/api";
import type { InterviewStartRequest } from "@/types/api";

const setupSchema = z.object({
  resume_id: z.string().optional(),
  job_description_id: z.string().optional(),
  title: z.string().max(255).optional(),
  category: z.string().min(1, "Category is required"),
  difficulty: z.string().default("intermediate"),
  max_questions: z.coerce.number().min(1).max(20).optional(),
});

const CATEGORIES = [
  "Python",
  "JavaScript",
  "SQL",
  "Data Structures and Algorithms",
  "Backend Development",
  "Databases",
  "Machine Learning",
  "Generative AI and LLM Engineering",
  "System Design",
];

const DIFFICULTIES = ["beginner", "intermediate", "advanced"];

export default function InterviewSetupPage() {
  const router = useRouter();
  const [creating, setCreating] = useState(false);

  const form = useForm<z.infer<typeof setupSchema>>({
    resolver: zodResolver(setupSchema) as any,
    defaultValues: {
      resume_id: "",
      job_description_id: "",
      title: "",
      category: "backend",
      difficulty: "intermediate",
      max_questions: undefined,
    },
  });

  const onSubmit = async (values: any) => {
    setCreating(true);
    try {
      const payload: InterviewStartRequest = {
        category: values.category,
        difficulty: values.difficulty,
      };
      if (values.resume_id) payload.resume_id = values.resume_id;
      if (values.job_description_id) payload.job_description_id = values.job_description_id;
      if (values.title) payload.title = values.title;
      if (values.max_questions) payload.max_questions = Number(values.max_questions);

      const data = await apiFetch<InterviewStartRequest & { id: string }>(
        "/api/v1/interviews",
        { method: "POST", body: JSON.stringify(payload) }
      );
      success("Interview created");
      router.push(`/interviews/${data.id}`);
    } catch {
      error("Failed to create interview");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <Card className="w-full max-w-2xl">
        <CardHeader>
          <CardTitle>Create Interview</CardTitle>
          <CardDescription>
            Configure your adaptive technical interview session.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="title">Interview Title (optional)</Label>
                <Input
                  id="title"
                  placeholder="e.g. Backend Engineer - Python"
                  {...form.register("title")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="category">Technical Category</Label>
                <Select
                  onValueChange={(value) => form.setValue("category", value)}
                  defaultValue={form.getValues("category")}
                >
                  <SelectTrigger id="category-trigger">
                    <SelectValue placeholder="Select category" />
                  </SelectTrigger>
                  <SelectContent>
                    {CATEGORIES.map((c) => (
                      <SelectItem key={c} value={c}>
                        {c.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {form.formState.errors.category && (
                  <p className="text-xs text-red-400">{form.formState.errors.category.message}</p>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="difficulty">Difficulty</Label>
                <Select
                  onValueChange={(value) => form.setValue("difficulty", value)}
                  defaultValue={form.getValues("difficulty")}
                >
                  <SelectTrigger id="difficulty-trigger">
                    <SelectValue placeholder="Select difficulty" />
                  </SelectTrigger>
                  <SelectContent>
                    {DIFFICULTIES.map((d) => (
                      <SelectItem key={d} value={d}>
                        {d.charAt(0).toUpperCase() + d.slice(1)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="max_questions">Max Questions (optional)</Label>
                <Input
                  id="max_questions"
                  type="number"
                  placeholder="e.g. 5"
                  {...form.register("max_questions")}
                />
                <p className="text-xs text-slate-500">Between 1 and 20 questions</p>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="resume_id">Resume (optional)</Label>
              <Input
                id="resume_id"
                placeholder="Resume ID to base interview on"
                {...form.register("resume_id")}
              />
              <p className="text-xs text-slate-500">
                Leave blank for a general interview without resume context.
              </p>
            </div>

            <div className="space-y-2">
              <Label htmlFor="job_description_id">Job Description (optional)</Label>
              <Input
                id="job_description_id"
                placeholder="Job description ID to target"
                {...form.register("job_description_id")}
              />
              <p className="text-xs text-slate-500">
                Tailor questions to a specific job description.
              </p>
            </div>
          </form>
        </CardContent>
        <CardFooter className="flex justify-between">
          <Button variant="outline" asChild className="h-9">
            <Link href="/interviews">Cancel</Link>
          </Button>
          <Button type="submit" className="bg-blue-600 hover:bg-blue-700 h-9" disabled={creating}>
            {creating ? "Creating..." : "Start Interview"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
