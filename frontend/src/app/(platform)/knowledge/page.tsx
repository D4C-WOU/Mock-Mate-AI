"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import apiFetch from "@/lib/api";
import { toast, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { BookOpen, Plus, AlertCircle, RefreshCw } from "lucide-react";
import type { KnowledgeDocumentResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function KnowledgePage() {
  const [documents, setDocuments] = useState<KnowledgeDocumentResponse[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await apiFetch<KnowledgeDocumentResponse[]>(
          "/api/v1/knowledge/documents?limit=100"
        );
        if (!cancelled) setDocuments(data);
      } catch {
        error("Failed to load knowledge documents");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3 animate-pulse">
          <div className="h-8 w-24 rounded bg-slate-800" />
          <div className="h-4 w-12 rounded bg-slate-800" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Knowledge Library</h1>
          <p className="text-slate-400">
            Manage your knowledge documents and training materials.
          </p>
        </div>
        <Link href="/knowledge/new">
          <Button className="bg-blue-600 hover:bg-blue-700">
            <Plus className="h-4 w-4 mr-2" /> Add Document
          </Button>
        </Link>
      </div>

      {documents.length === 0 ? (
        <Card className="border-slate-800">
          <CardContent className="p-8 text-center">
            <AlertCircle className="h-10 w-10 mx-auto text-slate-600 mb-3" />
            <h3 className="font-medium text-slate-200">No documents yet</h3>
            <p className="text-sm text-slate-500 mt-1">
              Add your first knowledge document to build your library.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {documents.map((d) => (
            <DocumentCard key={d.id} doc={d} />
          ))}
        </div>
      )}
    </div>
  );
}

function DocumentCard({ doc }: { doc: KnowledgeDocumentResponse }) {
  const statusColor =
    doc.status === "completed"
      ? "bg-green-500/10 text-green-400 border-green-500/20"
      : doc.status === "failed"
      ? "bg-red-500/10 text-red-400 border-red-500/20"
      : "bg-amber-500/10 text-amber-400 border-amber-500/20";

  return (
    <Card key={doc.id} className="border-slate-800 hover:border-slate-700 transition-border">
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1">
            <Link
              href={`/knowledge/${doc.id}`}
              className="font-medium text-slate-200 hover:text-blue-400"
            >
              {doc.title}
            </Link>
            <p className="text-xs text-slate-500 mt-1">
              {doc.document_type} · {doc.source}
            </p>
          </div>
          <Badge variant={doc.status === "completed" ? "success" : "default"} className={cn(statusColor, "text-xs")}>
            {doc.status}
          </Badge>
        </div>
      </CardContent>
      <CardFooter className="p-3 pt-2 flex items-center justify-between">
        <span className="text-xs text-slate-500">
          {new Date(doc.created_at).toLocaleDateString()}
        </span>
        <div className="flex items-center gap-1">
          {doc.status === "failed" && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {}}
              className="h-8 px-2 text-xs"
            >
              <RefreshCw className="h-3 w-3 mr-1" /> Reprocess
            </Button>
          )}
          <Link
            href={`/knowledge/${doc.id}`}
            className="text-xs font-medium text-blue-400 hover:text-blue-300"
          >
            View
          </Link>
        </div>
      </CardFooter>
    </Card>
  );
}
