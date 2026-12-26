"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import apiFetch from "@/lib/api";
import { toast, success, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { BookOpen, Trash2, RefreshCw } from "lucide-react";
import type { KnowledgeDocumentDetailResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function KnowledgeDetailPage() {
  const params = useParams();
  const router = useRouter();
  const documentId = params.documentId as string;
  const [document, setDocument] = useState<KnowledgeDocumentDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await apiFetch<KnowledgeDocumentDetailResponse>(
          `/api/v1/knowledge/documents/${documentId}`
        );
        if (!cancelled) setDocument(data);
      } catch {
        error("Failed to load document");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [documentId]);

  if (loading) return <div className="flex items-center justify-center min-h-[300px]">Loading...</div>;
  if (!document) return <div className="flex items-center justify-center min-h-[300px]">Document not found.</div>;

  const statusColor =
    document.status === "completed"
      ? "bg-green-500/10 text-green-400 border-green-500/20"
      : document.status === "failed"
      ? "bg-red-500/10 text-red-400 border-red-500/20"
      : "bg-amber-500/10 text-amber-400 border-amber-500/20";

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <Link href="/knowledge" className="text-sm font-medium text-blue-400 hover:underline">
          ← Back to Knowledge Library
        </Link>
        <div className="flex items-center gap-2">
          <Button onClick={() => window.location.reload()} variant="outline" size="icon" className="h-9 w-9">
            <RefreshCw className="h-4 w-4" />
          </Button>
          {document.status === "failed" && (
            <Button onClick={handleReprocess} variant="outline" className="h-9">
              <RefreshCw className="h-4 w-4 mr-1" /> Reprocess
            </Button>
          )}
          <Button onClick={handleDelete} variant="destructive" className="h-9">
            <Trash2 className="h-4 w-4 mr-1" /> Delete
          </Button>
        </div>
      </div>

      <Card className="border-slate-800">
        <CardHeader>
          <div className="flex items-start justify-between gap-2">
            <div>
              <CardTitle>{document.title}</CardTitle>
              <p className="text-sm text-slate-500">
                {document.document_type} · {document.source} ·
                {document.is_global ? "Global" : "Private"}
              </p>
            </div>
            <Badge variant={document.status === "completed" ? "success" : "default"} className={cn(statusColor, "text-xs")}>
              {document.status}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="py-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="bg-slate-900/50 rounded-lg border border-slate-800 p-4">
              <p className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1">Chunk Count</p>
              <p className="text-lg font-bold text-slate-100">{document.chunk_count}</p>
            </div>
            <div className="bg-slate-900/50 rounded-lg border border-slate-800 p-4">
              <p className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1">Created</p>
              <p className="text-sm text-slate-300">{new Date(document.created_at).toLocaleDateString()}</p>
            </div>
            <div className="bg-slate-900/50 rounded-lg border border-slate-800 p-4">
              <p className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1">Visibility</p>
              <p className="text-sm text-slate-300">{document.is_global ? "Global" : "Private"}</p>
            </div>
          </div>
        </CardContent>
        <CardFooter className="p-4">
          <p className="text-sm text-slate-500">
            Document ID: {document.id}
          </p>
        </CardFooter>
      </Card>
    </div>
  );

  async function handleReprocess() {
    try {
      await apiFetch(
        `/api/v1/knowledge/documents/${documentId}/reprocess`,
        { method: "POST" }
      );
      success("Document reprocessed");
      window.location.reload();
    } catch {
      error("Failed to reprocess document");
    }
  }

  async function handleDelete() {
    if (!confirm("Delete this document? This cannot be undone.")) return;
    try {
      await apiFetch(`/api/v1/knowledge/documents/${documentId}`, { method: "DELETE" });
      success("Document deleted");
      router.push("/knowledge");
    } catch {
      error("Failed to delete document");
    }
  }
}
