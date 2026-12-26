"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import apiFetch from "@/lib/api";
import { toast, error } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  FileText,
  AlertCircle,
  Clock,
  CheckCircle2,
  ArrowUpRight,
  TrendingUp,
} from "lucide-react";
import type { InterviewReportResponse, EvaluationResponse } from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

export default function InterviewReportPage() {
  const params = useParams();
  const router = useRouter();
  const interviewId = params.interviewId as string;

  const [report, setReport] = useState<InterviewReportResponse | null>(null);
  const [evaluations, setEvaluations] = useState<EvaluationResponse[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const [reportData, evalData] = await Promise.all([
          apiFetch<InterviewReportResponse>(
            `/api/v1/interviews/${interviewId}/report`
          ),
          apiFetch<EvaluationResponse[]>(
            `/api/v1/interviews/${interviewId}/evaluations`
          ),
        ]);
        if (!cancelled) {
          setReport(reportData);
          setEvaluations(evalData);
        }
      } catch {
        error("Failed to load report");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [interviewId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[500px]">
        <div className="flex flex-col items-center gap-3 animate-pulse">
          <div className="h-8 w-24 rounded bg-slate-800" />
          <div className="h-4 w-12 rounded bg-slate-800" />
        </div>
      </div>
    );
  }
  if (!report) {
    return (
      <div className="flex items-center justify-center min-h-[500px] text-center">
        <AlertCircle className="h-10 w-10 mx-auto text-slate-600 mb-3" />
        <h3 className="font-medium text-slate-200">No report available</h3>
        <p className="text-sm text-slate-500 mt-1">
          This interview has not been evaluated yet.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <Link
          href="/interviews"
          className="text-sm font-medium text-blue-400 hover:underline"
        >
          ← Back to Interview History
        </Link>
        <div className="flex items-center gap-2">
          <Link
            href={`/interviews/${interviewId}`}
            className="text-sm font-medium text-slate-400 hover:text-slate-200"
          >
            Back to Interview <ArrowUpRight className="h-3 w-3 ml-1" />
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <StatCard
          title="Overall Score"
          value={report.overall_score.toFixed(1)}
          icon={CheckCircle2}
          variant="success"
        />
        <StatCard
          title="Questions"
          value={evaluations.length}
          icon={FileText}
        />
        <StatCard
          title="Completed"
          value={new Date(report.generated_at).toLocaleDateString()}
          icon={Clock}
        />
      </div>

      <Tabs defaultValue="summary" className="mt-4">
        <TabsList className="grid w-full grid-cols-1 lg:grid-cols-3 gap-4 p-1 border border-slate-800 rounded-xl bg-slate-900">
          <TabsTrigger value="summary" className="data-[state=active]:bg-blue-600/10 data-[state=active]:text-blue-400">
            Summary
          </TabsTrigger>
          <TabsTrigger value="details" className="data-[state=active]:bg-blue-600/10 data-[state=active]:text-blue-400">
            Question Details
          </TabsTrigger>
          <TabsTrigger value="recommendations" className="data-[state=active]:bg-blue-600/10 data-[state=active]:text-blue-400">
            Recommendations
          </TabsTrigger>
        </TabsList>

        <TabsContent value="summary" className="mt-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <Card className="border-slate-800">
              <CardHeader>
                <CardTitle>Strengths</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                {report.strengths && report.strengths.length > 0 ? (
                  <ul className="space-y-2 text-sm text-slate-300">
                    {report.strengths.map((s, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <CheckCircle2 className="h-3 w-3 text-green-400 shrink-0 mt-0.5" />
                        <span>{String(s)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No strengths recorded.</p>
                )}
              </CardContent>
            </Card>
            <Card className="border-slate-800">
              <CardHeader>
                <CardTitle>Weak Areas</CardTitle>
              </CardHeader>
              <CardContent className="p-4">
                {report.weak_areas && report.weak_areas.length > 0 ? (
                  <ul className="space-y-2 text-sm text-slate-300">
                    {report.weak_areas.map((w, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span className="h-3 w-3 text-amber-400 shrink-0 mt-0.5">!</span>
                        <span>{String(w)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No weak areas recorded.</p>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="details" className="mt-6">
          {evaluations.length === 0 ? (
            <Card className="border-slate-800">
              <CardContent className="p-8 text-center">
                <p className="text-sm text-slate-500">No evaluation details available.</p>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-4">
              {evaluations.map((ev, i) => (
                <Card key={i} className="border-slate-800">
                  <CardContent className="p-4">
                    <div className="flex items-center justify-between mb-3">
                      <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">
                        Question {i + 1}
                      </span>
                      <Badge className="text-xs">
                        {Math.round(ev.overall_score * 10) / 10}
                      </Badge>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-5 gap-2 mb-3">
                      <MetricChip label="Correctness" value={ev.correctness_score} />
                      <MetricChip label="Conceptual" value={ev.conceptual_understanding_score} />
                      <MetricChip label="Completeness" value={ev.completeness_score} />
                      <MetricChip label="Depth" value={ev.depth_score} />
                      <MetricChip label="Communication" value={ev.communication_score} />
                    </div>
                    {ev.strengths && ev.strengths.length > 0 && (
                      <div className="mb-3">
                        <p className="text-xs font-medium text-slate-400 mb-1">Strengths</p>
                        <ul className="space-y-1 text-sm text-slate-300">
                          {ev.strengths.map((s, j) => (
                            <li key={j} className="flex items-start gap-1">
                              <span className="h-2 w-2 text-green-400 shrink-0 mt-0.5">•</span>
                              <span>{String(s)}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {ev.missing_concepts && ev.missing_concepts.length > 0 && (
                      <div>
                        <p className="text-xs font-medium text-slate-400 mb-1">Missing Concepts</p>
                        <ul className="space-y-1 text-sm text-slate-300">
                          {ev.missing_concepts.map((c, j) => (
                            <li key={j} className="flex items-start gap-1">
                              <span className="h-2 w-2 text-amber-400 shrink-0 mt-0.5">•</span>
                              <span>{String(c)}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="recommendations" className="mt-6">
          <Card className="border-slate-800">
            <CardHeader>
              <CardTitle>Study Plan</CardTitle>
            </CardHeader>
            <CardContent className="p-4">
              {report.study_plan && report.study_plan.length > 0 ? (
                <ol className="space-y-3 text-sm text-slate-300 list-decimal list-inside">
                  {report.study_plan.map((item, i) => (
                    <li key={i}>{String(item)}</li>
                  ))}
                </ol>
              ) : (
                <p className="text-sm text-slate-500">No study plan available.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}

function StatCard({
  title,
  value,
  icon: Icon,
  variant = "default",
}: {
  title: string;
  value: string | number;
  icon: React.ComponentType<{ className?: string }>;
  variant?: "default" | "success" | "warning";
}) {
  const variantColors = {
    default: "text-slate-300 border-slate-800",
    success: "text-green-400 border-green-500/20",
    warning: "text-amber-400 border-amber-500/20",
  };
  return (
    <Card className={cn("border-slate-800", variantColors[variant])}>
      <CardHeader className="flex flex-row items-center justify-between py-4">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>
        <Icon className="h-4 w-4" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold text-slate-100">{value}</div>
      </CardContent>
    </Card>
  );
}

function MetricChip({ label, value }: { label: string; value: number }) {
  const score = Math.round(value * 10) / 10;
  const color =
    score >= 7
      ? "text-green-400 border-green-500/20 bg-green-500/10"
      : score >= 4
      ? "text-amber-400 border-amber-500/20 bg-amber-500/10"
      : "text-red-400 border-red-500/20 bg-red-500/10";
  return (
    <div className={cn("flex flex-col items-center gap-1 p-2 rounded border text-xs", color)}>
      <span className="font-bold text-slate-100">{score}</span>
      <span className="text-slate-500">{label}</span>
    </div>
  );
}
