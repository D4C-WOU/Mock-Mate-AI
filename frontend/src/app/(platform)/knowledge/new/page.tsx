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
import type { KnowledgeDocumentCreateRequest } from "@/types/api";

const createSchema = z.object({
  title: z.string().min(1, "Title is required").max(255),
  source: z.string().max(512).optional(),
  document_type: z.enum(["resume", "job_description", "knowledge"]).default("knowledge"),
  raw_text: z.string().min(1, "Text content is required").max(50000),
  is_global: z.boolean().default(false),
});

const DOCUMENT_TYPES = [
  { value: "knowledge", label: "Knowledge" },
  { value: "resume", label: "Resume" },
  { value: "job_description", label: "Job Description" },
];

export default function NewKnowledgePage() {
  const router = useRouter();
  const [creating, setCreating] = useState(false);

  const form = useForm<z.infer<typeof createSchema>>({
    resolver: zodResolver(createSchema) as any,
    defaultValues: {
      title: "",
      source: "",
      document_type: "knowledge",
      raw_text: "",
      is_global: false,
    },
  });

  const onSubmit = async (values: z.infer<typeof createSchema>) => {
    setCreating(true);
    try {
      const payload: KnowledgeDocumentCreateRequest = {
        title: values.title,
        source: values.source || undefined,
        document_type: values.document_type,
        raw_text: values.raw_text,
        is_global: values.is_global,
      };
      const data = await apiFetch<KnowledgeDocumentCreateRequest & { id: string }>(
        "/api/v1/knowledge/documents",
        { method: "POST", body: JSON.stringify(payload) }
      );
      success("Knowledge document created");
      router.push(`/knowledge/${data.id}`);
    } catch {
      error("Failed to create knowledge document");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <Card className="w-full max-w-2xl">
        <CardHeader>
          <CardTitle>Add Knowledge Document</CardTitle>
          <CardDescription>
            Add a document to your knowledge library for retrieval-augmented interviews.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="title">Title</Label>
              <Input id="title" placeholder="Document title" {...form.register("title")} />
              {form.formState.errors.title && (
                <p className="text-xs text-red-400">{form.formState.errors.title.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="source">Source (optional)</Label>
              <Input id="source" placeholder="e.g. URL, file path, or reference" {...form.register("source")} />
              {form.formState.errors.source && (
                <p className="text-xs text-red-400">{form.formState.errors.source.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="document_type">Document Type</Label>
              <Select
                onValueChange={(value) => form.setValue("document_type", value as any)}
                defaultValue={form.getValues("document_type")}
              >
                <SelectTrigger id="document_type-trigger">
                  <SelectValue placeholder="Select type" />
                </SelectTrigger>
                <SelectContent>
                  {DOCUMENT_TYPES.map((t) => (
                    <SelectItem key={t.value} value={t.value}>
                      {t.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {form.formState.errors.document_type && (
                <p className="text-xs text-red-400">{form.formState.errors.document_type.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="raw_text">Content</Label>
              <Textarea
                id="raw_text"
                rows={10}
                placeholder="Paste the document text content here..."
                {...form.register("raw_text")}
              />
              {form.formState.errors.raw_text && (
                <p className="text-xs text-red-400">{form.formState.errors.raw_text.message}</p>
              )}
              <p className="text-xs text-slate-500">Minimum 1 character</p>
            </div>

            <div className="flex items-center gap-2">
              <input
                id="is_global"
                type="checkbox"
                className="rounded-slate-700 bg-slate-900 border-slate-700 text-blue-600 focus:ring-blue-500"
                {...form.register("is_global")}
              />
              <Label htmlFor="is_global" className="text-sm text-slate-300">
                Make globally accessible
              </Label>
            </div>
          </form>
        </CardContent>
        <CardFooter className="flex justify-between">
          <Button variant="outline" asChild className="h-9">
            <Link href="/knowledge">Cancel</Link>
          </Button>
          <Button type="submit" className="bg-blue-600 hover:bg-blue-700 h-9" disabled={creating}>
            {creating ? "Creating..." : "Create Document"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
