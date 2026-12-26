"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Clock,
  AlertCircle,
  CheckCircle2,
  ChevronRight,
  Play,
  Loader2,
} from "lucide-react";
import apiFetch from "@/lib/api";
import type {
  InterviewDetailResponse,
  InterviewQuestionResponse,
  InterviewAnswerResponse,
  EvaluationResponse,
  InterviewReportResponse,
} from "@/types/api";

function cn(...classes: (string | undefined | null | boolean)[]): string {
  return classes.filter(Boolean).join(" ");
}

type View = "questions" | "evaluation" | "report";

export default function InterviewWorkspacePage() {
  const params = useParams();
  const router = useRouter();
  const interviewId = params.interviewId as string;

  const [interview, setInterview] = useState<InterviewDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [answerText, setAnswerText] = useState("");
  const [view, setView] = useState<View>("questions");
  const [errorMessage, setErrorMessage] = useState("");
  const submittedQuestionRef = useRef<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      try {
        const data = await apiFetch<InterviewDetailResponse>(
          `/api/v1/interviews/${interviewId}`
        );
        if (!cancelled) setInterview(data);
      } catch {
        toast.error("Failed to load interview");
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
        <Loader2 className="h-8 w-8 animate-spin text-blue-400" />
      </div>
    );
  }
  if (!interview) {
    return (
      <div className="flex items-center justify-center min-h-[500px] text-center">
        <div>
          <AlertCircle className="h-10 w-10 mx-auto text-slate-600 mb-3" />
          <h3 className="font-medium text-slate-200">Interview not found</h3>
        </div>
      </div>
    );
  }

  const currentQuestion = interview.current_question;
  const answeredIds = new Set(interview.answers.map((a) => a.question_id));
  const isCompleted = interview.status === "completed" || interview.has_report;
  const progress =
    interview.max_questions > 0
      ? Math.round((interview.questions_answered / interview.max_questions) * 100)
      : 0;

  const handleSubmitAnswer = async () => {
    if (!currentQuestion || submitting || !answerText.trim()) return;
    if (submittedQuestionRef.current === currentQuestion.id) return;

    submittedQuestionRef.current = currentQuestion.id;
    setSubmitting(true);
    setErrorMessage("");

    try {
      const data = await apiFetch<{
        answer: InterviewAnswerResponse;
        evaluation: EvaluationResponse;
        action: string;
        decision_reason: string;
        interview_status: string;
        next_question: InterviewQuestionResponse | null;
        report: InterviewReportResponse | null;
      }>(
        `/api/v1/interviews/${interviewId}/answer`,
        {
          method: "POST",
          body: JSON.stringify({
            question_id: currentQuestion.id,
            answer_text: answerText.trim(),
          }),
        }
      );

      setAnswerText("");
      submittedQuestionRef.current = null;

      if (data.interview_status === "completed" || data.report) {
        setView("report");
        setInterview((prev) =>
          prev ? { ...prev, status: "completed", has_report: true } : prev
        );
        toast.success("Interview completed");
      } else if (data.next_question) {
        const nextQ = data.next_question;
        setInterview((prev) => {
          if (!prev || !nextQ) return prev;
          return {
            ...prev,
            current_question: nextQ,
            questions_answered: prev.questions_answered + 1,
            questions: [...prev.questions, nextQ],
            answers: [...prev.answers, data.answer],
          };
        });
      } else {
        setView("evaluation");
      }
    } catch (err: any) {
      setSubmitting(false);
      submittedQuestionRef.current = null;
      if (err.status === 409) {
        setErrorMessage("You have already answered this question.");
      } else {
        toast.error("Failed to submit answer");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleComplete = async () => {
    setSubmitting(true);
    try {
      await apiFetch<InterviewReportResponse>(
        `/api/v1/interviews/${interviewId}/complete`,
        { method: "POST" }
      );
      setInterview((prev) =>
        prev ? { ...prev, status: "completed", has_report: true } : prev
      );
      setView("report");
      toast.success("Interview completed");
    } catch {
      toast.error("Failed to complete interview");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex flex-col h-screen bg-slate-950 overflow-hidden">
      <header className="h-16 border-b border-slate-800 bg-slate-900/95 backdrop-blur px-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/interviews"
            className="text-sm font-medium text-slate-400 hover:text-slate-200"
          >
            ← Interview History
          </Link>
          <div className="h-4 w-4 rounded-full bg-slate-700" />
        </div>
        <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
          <span>{interview.category}</span>
          <span>·</span>
          <span>{interview.difficulty}</span>
        </div>
      </header>

      <div className="flex-1 overflow-y-auto p-6 lg:p-8">
        {view === "questions" && (
          <QuestionsView
            interview={interview}
            currentQuestion={currentQuestion!}
            answeredIds={answeredIds}
            progress={progress}
            isCompleted={isCompleted}
            answerText={answerText}
            setAnswerText={setAnswerText}
            loading={submitting}
            errorMessage={errorMessage}
            onSubmitAnswer={handleSubmitAnswer}
            onComplete={handleComplete}
          />
        )}
        {view === "evaluation" && (
          <EvaluationView
            interview={interview}
            onBackToQuestions={() => setView("questions")}
          />
        )}
        {view === "report" && (
          <ReportView
            interview={interview}
            onBackToHistory={() => router.push("/interviews")}
          />
        )}
      </div>
    </div>
  );
}

function QuestionsView({
  interview,
  currentQuestion,
  answeredIds,
  progress,
  isCompleted,
  answerText,
  setAnswerText,
  loading,
  errorMessage,
  onSubmitAnswer,
  onComplete,
}: {
  interview: InterviewDetailResponse;
  currentQuestion: InterviewQuestionResponse | null;
  answeredIds: Set<string>;
  progress: number;
  isCompleted: boolean;
  answerText: string;
  setAnswerText: (v: string) => void;
  loading: boolean;
  errorMessage: string;
  onSubmitAnswer: () => void;
  onComplete: () => void;
}) {
  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
        <div>
          <CardTitle className="text-xl">{interview.title}</CardTitle>
          <p className="text-sm text-slate-500">
            Question {interview.questions_answered + 1} of {interview.max_questions}
          </p>
        </div>
        <div className="flex items-end gap-2">
          <div className="w-24">
            <div className="w-full bg-slate-800 rounded-full h-2">
              <div
                className="bg-blue-600 h-2 rounded-full transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-xs text-slate-500 mt-1 text-center">
              {progress}%
            </p>
          </div>
        </div>
      </div>

      {errorMessage && (
        <div className="rounded-md bg-red-900/20 border border-red-500/30 p-3 text-red-400 text-sm">
          {errorMessage}
        </div>
      )}

      {currentQuestion && (
        <Card className="border-slate-800">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-slate-500" />
              <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">
                {currentQuestion.question_type}
              </span>
              {currentQuestion.is_follow_up && (
                <span className="text-xs font-medium text-blue-400 uppercase tracking-wider">
                  Follow-up
                </span>
              )}
            </div>
            <CardTitle className="text-lg">{currentQuestion.topic}</CardTitle>
          </CardHeader>
          <CardContent className="pt-6">
            <p className="text-lg text-slate-200 leading-relaxed mb-6">
              {currentQuestion.question_text}
            </p>
            <div className="space-y-3">
              <label className="text-sm font-medium text-slate-300 block">
                Your Answer
              </label>
              <Textarea
                value={answerText}
                onChange={(e) => setAnswerText(e.target.value)}
                placeholder="Type your answer here..."
                rows={6}
                disabled={loading || isCompleted}
                className="disabled:opacity-60"
              />
              <p className="text-xs text-slate-500">
                {answerText.length} characters
              </p>
            </div>
          </CardContent>
          <CardFooter className="pt-4">
            <div className="flex items-center justify-between">
              <span className="text-xs text-slate-500">
                {interview.questions_answered} of {interview.max_questions} answered
              </span>
              <div className="flex items-center gap-2">
                {!isCompleted && (
                  <Button
                    onClick={onSubmitAnswer}
                    disabled={loading || !answerText.trim() || isCompleted}
                    className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50"
                  >
                    {loading ? (
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    ) : (
                      <Play className="h-4 w-4 mr-2" />
                    )}
                    Submit Answer
                  </Button>
                )}
                {isCompleted && (
                  <Button onClick={onComplete} disabled={loading} className="h-9">
                    Complete Interview
                  </Button>
                )}
              </div>
            </div>
          </CardFooter>
        </Card>
      )}

      {interview.answers.length > 0 && (
        <Card className="border-slate-800">
          <CardHeader>
            <CardTitle>Your Answers</CardTitle>
          </CardHeader>
          <CardContent className="p-4">
            <div className="space-y-3 max-h-80 overflow-y-auto">
              {interview.answers.map((a) => {
                const q = interview.questions.find((x) => x.id === a.question_id);
                return (
                  <div key={a.id} className="p-3 rounded bg-slate-900/50 border border-slate-800/50">
                    {q && (
                      <p className="text-xs text-slate-400 truncate mb-1">
                        Q: {q.question_text}
                      </p>
                    )}
                    <p className="text-sm text-slate-200">{a.answer_text}</p>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function EvaluationView({
  interview,
  onBackToQuestions,
}: {
  interview: InterviewDetailResponse;
  onBackToQuestions: () => void;
}) {
  return (
    <div className="space-y-6">
      <Card className="border-slate-800">
        <CardHeader>
          <CardTitle>Evaluation Complete</CardTitle>
          <p className="text-sm text-slate-500">
            You&apos;ve answered all questions. Review your results below.
          </p>
        </CardHeader>
        <CardContent className="pt-6">
          <div className="flex items-center justify-between gap-4">
            <div className="text-center">
              <div className="text-3xl font-bold text-slate-100">
                {interview.questions_answered}/{interview.max_questions}
              </div>
              <p className="text-xs text-slate-500">Questions Answered</p>
            </div>
            <div className="w-px h-16 bg-slate-800" />
            <div className="text-center">
              <div className="text-3xl font-bold text-blue-400">
                {interview.status}
              </div>
              <p className="text-xs text-slate-500">Status</p>
            </div>
          </div>
        </CardContent>
        <CardFooter>
          <div className="flex items-center gap-2">
            <Button variant="outline" onClick={onBackToQuestions} className="h-9">
              Review Answers
            </Button>
          </div>
        </CardFooter>
      </Card>
    </div>
  );
}

function ReportView({
  interview,
  onBackToHistory,
}: {
  interview: InterviewDetailResponse;
  onBackToHistory: () => void;
}) {
  return (
    <div className="space-y-6">
      <Card className="border-slate-800">
        <CardHeader>
          <CardTitle>Interview Report</CardTitle>
          <p className="text-sm text-slate-500">
            Your interview has been completed. View the full report.
          </p>
        </CardHeader>
        <CardContent className="pt-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="text-center">
              <div className="text-4xl font-bold text-blue-400">
                {interview.has_report ? "Available" : "Pending"}
              </div>
              <p className="text-xs text-slate-500 mt-1">Report Status</p>
            </div>
            <div className="text-center">
              <div className="text-4xl font-bold text-slate-100">
                {interview.questions_answered}/{interview.max_questions}
              </div>
              <p className="text-xs text-slate-500 mt-1">Questions</p>
            </div>
          </div>
        </CardContent>
        <CardFooter>
          <div className="flex items-center gap-2">
            <Button variant="outline" onClick={onBackToHistory} className="h-9">
              Back to History
            </Button>
          </div>
        </CardFooter>
      </Card>
    </div>
  );
}
