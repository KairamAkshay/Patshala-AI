/**
 * Patshala AI — Dashboard Page
 *
 * Premium dashboard featuring uploading, generated courses list,
 * analytics overview, active continue learning, and recent activity list.
 */

"use client";

import { useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import {
  useUploadPDF,
  useProcessDocument,
  useCourses,
  useDocumentStatus,
  useDashboardSummary,
} from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import {
  BookOpen,
  Calendar,
  Clock,
  GraduationCap,
  Play,
  FileText,
  CheckCircle,
  PlusCircle,
  Trophy,
  Loader2,
} from "lucide-react";

export default function DashboardPage() {
  const { user } = useAuth();
  const router = useRouter();
  const [isDragging, setIsDragging] = useState(false);
  const [processingDocId, setProcessingDocId] = useState<string | null>(null);

  const uploadMutation = useUploadPDF();
  const processMutation = useProcessDocument();
  const { data: courses, isLoading: coursesLoading } = useCourses();
  const { data: status } = useDocumentStatus(processingDocId);
  const { data: summary, isLoading: summaryLoading, refetch: refetchSummary } = useDashboardSummary();

  const handleDrop = useCallback(
    async (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const file = e.dataTransfer.files[0];
      if (file && file.type === "application/pdf") {
        await handleUpload(file);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  );

  const handleFileSelect = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) {
        await handleUpload(file);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  );

  const handleUpload = async (file: File) => {
    try {
      const result = await uploadMutation.mutateAsync(file);
      setProcessingDocId(result.document_id);
      await processMutation.mutateAsync(result.document_id);
      setProcessingDocId(null);
      refetchSummary();
    } catch {
      setProcessingDocId(null);
    }
  };

  const isProcessing =
    uploadMutation.isPending ||
    processMutation.isPending ||
    (processingDocId !== null &&
      status?.status !== "completed" &&
      status?.status !== "failed");

  const firstName = user?.user_metadata?.full_name?.split(" ")[0] || "there";

  const getActivityIcon = (type: string) => {
    switch (type) {
      case "upload":
        return <FileText className="h-4 w-4 text-sky-400" />;
      case "course_create":
        return <PlusCircle className="h-4 w-4 text-violet-400" />;
      case "lesson_complete":
        return <CheckCircle className="h-4 w-4 text-emerald-400" />;
      case "quiz_attempt":
        return <Trophy className="h-4 w-4 text-amber-400" />;
      default:
        return <BookOpen className="h-4 w-4 text-muted-foreground" />;
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-6 py-10">
      {/* Welcome & Analytics Grid */}
      <div className="grid gap-6 md:grid-cols-12">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="md:col-span-12"
        >
          <h1 className="text-3xl font-bold text-foreground">
            Welcome back, {firstName} 👋
          </h1>
          <p className="mt-1 text-muted-foreground">
            Upload a PDF to generate your personalized AI course.
          </p>
        </motion.div>

        {/* Metric Cards */}
        <div className="md:col-span-12 grid gap-4 sm:grid-cols-3">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.05 }}
            className="rounded-xl border border-border bg-card/40 p-5 glass"
          >
            <div className="flex items-center gap-3">
              <div className="rounded-lg bg-violet-500/10 p-2 text-violet-400">
                <BookOpen className="h-5 w-5" />
              </div>
              <div>
                <span className="text-xs text-muted-foreground">Courses Generated</span>
                <h3 className="text-2xl font-bold text-foreground mt-0.5">
                  {summaryLoading ? "--" : summary?.total_courses ?? 0}
                </h3>
              </div>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="rounded-xl border border-border bg-card/40 p-5 glass"
          >
            <div className="flex items-center gap-3">
              <div className="rounded-lg bg-emerald-500/10 p-2 text-emerald-400">
                <Clock className="h-5 w-5" />
              </div>
              <div>
                <span className="text-xs text-muted-foreground">Study Time</span>
                <h3 className="text-2xl font-bold text-foreground mt-0.5">
                  {summaryLoading ? "--" : summary?.total_study_minutes ?? 0} mins
                </h3>
              </div>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15 }}
            className="rounded-xl border border-border bg-card/40 p-5 glass"
          >
            <div className="flex items-center gap-3">
              <div className="rounded-lg bg-amber-500/10 p-2 text-amber-400">
                <Trophy className="h-5 w-5" />
              </div>
              <div>
                <span className="text-xs text-muted-foreground">Avg. Quiz Score</span>
                <h3 className="text-2xl font-bold text-foreground mt-0.5">
                  {summaryLoading ? "--" : `${summary?.average_quiz_score ?? 0}%`}
                </h3>
              </div>
            </div>
          </motion.div>
        </div>

        {/* Continue Learning Banner */}
        {summary?.continue_learning && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="md:col-span-12 rounded-xl border border-primary/20 bg-primary/5 p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4"
          >
            <div>
              <span className="inline-flex rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-semibold text-primary uppercase">
                Continue Learning
              </span>
              <h2 className="text-lg font-bold text-foreground mt-2">
                {summary.continue_learning.course_title}
              </h2>
              <p className="text-sm text-muted-foreground mt-1">
                Last viewed: Chapter {summary.continue_learning.chapter_index + 1} • {summary.continue_learning.lesson_title}
              </p>
            </div>
            <div className="flex items-center gap-4 w-full sm:w-auto">
              <div className="flex-1 sm:w-28 text-right">
                <div className="text-xs text-muted-foreground mb-1">
                  {Math.round(summary.continue_learning.progress_percent)}% Complete
                </div>
                <div className="h-1.5 w-full bg-secondary rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full"
                    style={{ width: `${summary.continue_learning.progress_percent}%` }}
                  />
                </div>
              </div>
              <button
                onClick={() => router.push(`/courses/${summary.continue_learning?.course_id}`)}
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground hover:opacity-90 transition-opacity"
              >
                <Play className="h-4 w-4 fill-current" />
                Resume
              </button>
            </div>
          </motion.div>
        )}

        {/* Main Work Column & Side Column */}
        <div className="md:col-span-8 space-y-8">
          {/* Upload Zone */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.25 }}
          >
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={`relative overflow-hidden rounded-xl border-2 border-dashed p-10 text-center transition-all duration-300 ${
                isDragging
                  ? "border-primary bg-primary/5 scale-[1.01]"
                  : "border-border hover:border-primary/50 hover:bg-card/50"
              } ${isProcessing ? "pointer-events-none" : ""}`}
            >
              <AnimatePresence mode="wait">
                {isProcessing ? (
                  <motion.div
                    key="processing"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="flex flex-col items-center gap-4"
                  >
                    {/* Progress Bar */}
                    <div className="w-full max-w-md">
                      <div className="mb-3 flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">
                          {status?.current_step || "Uploading..."}
                        </span>
                        <span className="font-medium text-primary">
                          {status?.progress || 0}%
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
                        <motion.div
                          className="h-full rounded-full"
                          style={{ background: "var(--gradient-primary)" }}
                          initial={{ width: 0 }}
                          animate={{
                            width: `${status?.progress || 5}%`,
                          }}
                          transition={{ duration: 0.5, ease: "easeOut" }}
                        />
                      </div>
                    </div>

                    {/* Step Animation */}
                    <div className="flex items-center gap-3">
                      <Loader2 className="h-5 w-5 animate-spin text-primary" />
                      <p className="text-sm text-muted-foreground">
                        {status?.status === "generating"
                          ? "AI is studying your document and creating your course..."
                          : "Processing your PDF..."}
                      </p>
                    </div>
                  </motion.div>
                ) : (
                  <motion.div
                    key="upload"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="flex flex-col items-center gap-4"
                  >
                    {/* Upload Icon */}
                    <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10">
                      <svg
                        className="h-7 w-7 text-primary"
                        fill="none"
                        viewBox="0 0 24 24"
                        stroke="currentColor"
                        strokeWidth={1.5}
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          d="M19.5 14.25v-2.625a3.375 3.375 0 0 0-3.375-3.375h-1.5A1.125 1.125 0 0 1 13.5 7.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H8.25m6.75 12-3-3m0 0-3 3m3-3v6m-1.5-15H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 0 0-9-9Z"
                        />
                      </svg>
                    </div>

                    <div>
                      <p className="text-base font-semibold text-foreground">
                        Drop your PDF here
                      </p>
                      <p className="mt-1 text-sm text-muted-foreground">
                        or{" "}
                        <label className="cursor-pointer font-medium text-primary hover:underline">
                          browse files
                          <input
                            type="file"
                            accept=".pdf,application/pdf"
                            onChange={handleFileSelect}
                            className="hidden"
                          />
                        </label>
                      </p>
                    </div>

                    <p className="text-xs text-muted-foreground/60">
                      PDF up to 50MB
                    </p>
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Error State */}
              {(uploadMutation.isError || processMutation.isError || status?.status === "failed") && (
                <motion.div
                  initial={{ opacity: 0, y: 5 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="mt-4 rounded-lg bg-destructive/10 border border-destructive/20 px-4 py-3 text-sm text-destructive"
                >
                  {status?.error_message ||
                    uploadMutation.error?.message ||
                    processMutation.error?.message ||
                    "Something went wrong. Please try again."}
                </motion.div>
              )}
            </div>
          </motion.div>

          {/* Courses Grid */}
          <div>
            <h2 className="mb-6 text-xl font-bold text-foreground">
              Your Courses
            </h2>

            {coursesLoading ? (
              <div className="grid gap-4 sm:grid-cols-2">
                {[1, 2].map((i) => (
                  <div key={i} className="rounded-xl border border-border bg-card p-6">
                    <div className="skeleton mb-3 h-5 w-3/4" />
                    <div className="skeleton mb-2 h-4 w-full" />
                    <div className="skeleton h-4 w-2/3" />
                  </div>
                ))}
              </div>
            ) : courses && courses.length > 0 ? (
              <div className="grid gap-4 sm:grid-cols-2">
                {courses.map((course, index) => (
                  <motion.button
                    key={course.id}
                    onClick={() => router.push(`/courses/${course.id}`)}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.05 * index }}
                    className="group relative overflow-hidden rounded-xl border border-border bg-card p-6 text-left transition-all duration-300 hover:border-primary/30 hover:shadow-lg hover:shadow-primary/5"
                  >
                    {/* Glow effect on hover */}
                    <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-primary/5 to-transparent opacity-0 transition-opacity group-hover:opacity-100" />

                    <div className="relative">
                      {/* Difficulty badge */}
                      <span
                        className={`mb-3 inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                          course.difficulty === "beginner"
                            ? "bg-green-500/10 text-green-green-400"
                            : course.difficulty === "intermediate"
                            ? "bg-yellow-500/10 text-yellow-400"
                            : "bg-red-500/10 text-red-400"
                        }`}
                      >
                        {course.difficulty}
                      </span>

                      <h3 className="mb-2 text-base font-bold text-foreground line-clamp-2 group-hover:text-primary transition-colors">
                        {course.title}
                      </h3>
                      <p className="text-sm text-muted-foreground line-clamp-2">
                        {course.description}
                      </p>

                      <div className="mt-4 flex items-center gap-4 text-xs text-muted-foreground">
                        {course.estimated_hours && (
                          <span>~{course.estimated_hours}h</span>
                        )}
                        <span>
                          {new Date(course.created_at).toLocaleDateString()}
                        </span>
                      </div>
                    </div>
                  </motion.button>
                ))}
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border py-16 text-center">
                <div className="mb-4 text-4xl">📚</div>
                <h3 className="text-lg font-medium text-foreground">
                  No courses yet
                </h3>
                <p className="mt-1 max-w-sm text-sm text-muted-foreground">
                  Upload your first PDF above and our AI will generate a
                  personalized course for you.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Right activity Column */}
        <div className="md:col-span-4 space-y-6">
          <div className="rounded-xl border border-border bg-card/30 p-6 glass">
            <h3 className="text-lg font-bold text-foreground mb-4">Recent Activity</h3>
            {summaryLoading ? (
              <div className="space-y-4">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="flex gap-3">
                    <div className="h-8 w-8 animate-pulse rounded-lg bg-secondary" />
                    <div className="flex-1 space-y-2">
                      <div className="h-3 w-1/2 animate-pulse rounded bg-secondary" />
                      <div className="h-3 w-3/4 animate-pulse rounded bg-secondary" />
                    </div>
                  </div>
                ))}
              </div>
            ) : summary?.recent_activity && summary.recent_activity.length > 0 ? (
              <div className="space-y-4">
                {summary.recent_activity.map((activity) => (
                  <div key={activity.id} className="flex items-start gap-3 text-sm">
                    <div className="rounded-lg bg-secondary p-2 mt-0.5 flex-shrink-0">
                      {getActivityIcon(activity.type)}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="font-semibold text-foreground truncate">
                        {activity.title}
                      </div>
                      <div className="text-muted-foreground text-xs leading-normal mt-0.5">
                        {activity.description}
                      </div>
                      <div className="text-[10px] text-muted-foreground/60 mt-1 flex items-center gap-1">
                        <Calendar className="h-2.5 w-2.5" />
                        {new Date(activity.timestamp).toLocaleDateString(undefined, {
                          month: "short",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-6 text-sm text-muted-foreground">
                No recent activity. Keep learning!
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
