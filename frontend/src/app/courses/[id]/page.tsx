/**
 * Patshala AI - Lesson Viewer Page
 *
 * Immersive reading experience with progress tracking, study-session heartbeats,
 * floating AI Tutor drawer (RAG chat), search bar, and quiz player tab.
 */

"use client";

import { useCallback, useEffect, useMemo, useRef, useState, use } from "react";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Circle,
  Clock3,
  Loader2,
  MessageSquare,
  Send,
  Trash2,
  Search,
  Sparkles,
  X,
  History,
  HelpCircle,
  ChevronRight,
  FileText,
  Play,
  Trophy,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import {
  useCourse,
  useCourseProgress,
  useEndSession,
  useMarkLessonComplete,
  useProgressSummary,
  useSavePosition,
  useSessionHeartbeat,
  useStartSession,
  useStudyStats,
  useUnmarkLessonComplete,
  useQuizzes,
  useGenerateQuiz,
  useSubmitQuizAttempt,
  useChatHistory,
  useClearChatHistory,
  useSearchCourse,
} from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import type { Lesson, Quiz, ChatMessage } from "@/types";

interface CourseViewerProps {
  params: Promise<{ id: string }>;
}

type LessonTab = "content" | "concepts" | "examples" | "takeaways" | "quizzes";
type LessonPosition = { chapterIndex: number; lessonIndex: number };

const tabs: { id: LessonTab; label: string }[] = [
  { id: "content", label: "Lesson Body" },
  { id: "concepts", label: "Key Concepts" },
  { id: "examples", label: "Examples" },
  { id: "takeaways", label: "Takeaways" },
  { id: "quizzes", label: "Quizzes" },
];

function getLessonBody(lesson: Lesson | undefined): string {
  if (!lesson) return "";

  const content = lesson.content as unknown;
  if (typeof content === "string") return content;
  if (content && typeof content === "object" && "body" in content) {
    return String((content as { body?: unknown }).body ?? "");
  }

  return "";
}

function getLessonListField(
  lesson: Lesson | undefined,
  field: "key_concepts" | "examples" | "key_takeaways"
): string[] {
  if (!lesson) return [];

  const content = lesson.content as unknown;
  if (content && typeof content === "object" && field in content) {
    const value = (content as Record<string, unknown>)[field];
    return Array.isArray(value) ? value.map(String) : [];
  }

  const value = lesson[field];
  return Array.isArray(value) ? value : [];
}

function estimateReadingMinutes(markdown: string): number {
  const words = markdown
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/[#>*_`[\]()~-]/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);

  return Math.max(1, Math.ceil(words.length / 200));
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return (
    target.tagName === "INPUT" ||
    target.tagName === "TEXTAREA" ||
    target.tagName === "SELECT" ||
    target.isContentEditable
  );
}

export default function CourseViewerPage({ params }: CourseViewerProps) {
  const { id } = use(params);
  const { getToken } = useAuth();

  const { data: course, isLoading, error } = useCourse(id);
  const {
    data: progressEntries = [],
    isLoading: isProgressLoading,
    refetch: refetchProgress,
  } = useCourseProgress(id);
  const {
    data: progressSummary,
    isLoading: isSummaryLoading,
    refetch: refetchSummary,
  } = useProgressSummary(id);
  const { data: studyStats, refetch: refetchStats } = useStudyStats(id);

  const markLessonComplete = useMarkLessonComplete();
  const unmarkLessonComplete = useUnmarkLessonComplete();
  const { mutate: saveLessonPosition } = useSavePosition();
  const { mutateAsync: startStudySession } = useStartSession();
  const { mutate: sendHeartbeat } = useSessionHeartbeat();
  const { mutate: endStudySession } = useEndSession();

  // Search, Quiz & Chat API hooks
  const { data: quizzes = [], refetch: refetchQuizzes } = useQuizzes(id);
  const generateQuizMutation = useGenerateQuiz();
  const submitQuizAttemptMutation = useSubmitQuizAttempt();
  const { data: chatHistory = [], refetch: refetchChatHistory } = useChatHistory(id);
  const clearChatMutation = useClearChatHistory();

  // UI States
  const [manualPosition, setManualPosition] = useState<LessonPosition | null>(null);
  const [activeTab, setActiveTab] = useState<LessonTab>("content");
  
  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const { data: searchResults, isFetching: isSearching } = useSearchCourse(id, searchQuery);

  // Chat state
  const [isTutorOpen, setIsTutorOpen] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [localMessages, setLocalMessages] = useState<ChatMessage[]>([]);
  const [isTutorTyping, setIsTutorTyping] = useState(false);

  // Quiz Player State
  const [selectedQuiz, setSelectedQuiz] = useState<Quiz | null>(null);
  const [quizAnswers, setQuizAnswers] = useState<Record<string, string>>({});
  const [quizResult, setQuizResult] = useState<any | null>(null);

  const sessionIdRef = useRef<string | null>(null);
  const chatBottomRef = useRef<HTMLDivElement>(null);

  const chapters = useMemo(() => course?.structure?.chapters ?? [], [course]);
  const resumedPosition = useMemo<LessonPosition>(() => {
    const chapterIndex = progressSummary?.last_chapter_index ?? 0;
    const safeChapterIndex = chapters[chapterIndex] ? chapterIndex : 0;
    const lessonIndex = progressSummary?.last_lesson_index ?? 0;
    const safeLessonIndex = chapters[safeChapterIndex]?.lessons?.[lessonIndex]
      ? lessonIndex
      : 0;

    return { chapterIndex: safeChapterIndex, lessonIndex: safeLessonIndex };
  }, [chapters, progressSummary]);
  const activePosition = manualPosition ?? resumedPosition;
  const activeChapterIndex = activePosition.chapterIndex;
  const activeLessonIndex = activePosition.lessonIndex;
  const currentChapter = chapters[activeChapterIndex];
  const currentLesson = currentChapter?.lessons?.[activeLessonIndex];
  const lessonBody = useMemo(() => getLessonBody(currentLesson), [currentLesson]);
  const readingMinutes = useMemo(
    () => estimateReadingMinutes(lessonBody),
    [lessonBody]
  );

  const completedLessonIds = useMemo(() => {
    return new Set(
      progressEntries
        .filter((entry) => entry.status === "completed" && entry.lesson_id)
        .map((entry) => entry.lesson_id as string)
    );
  }, [progressEntries]);

  const totalLessons =
    progressSummary?.total_lessons ??
    chapters.reduce((acc, chapter) => acc + (chapter.lessons?.length || 0), 0);
  const loadedCourseId = course?.id;
  const completedCount = progressSummary?.completed_lessons ?? completedLessonIds.size;
  const progressPercent =
    progressSummary?.completion_percent ??
    (totalLessons > 0 ? Math.round((completedCount / totalLessons) * 100) : 0);
  const isProgressBusy = isProgressLoading || isSummaryLoading;
  const isCompletionPending =
    markLessonComplete.isPending || unmarkLessonComplete.isPending;
  const isCurrentLessonCompleted = currentLesson
    ? completedLessonIds.has(currentLesson.id)
    : false;

  // Auto-scroll chat to bottom
  useEffect(() => {
    if (chatBottomRef.current) {
      chatBottomRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [localMessages, isTutorTyping, isTutorOpen]);

  // Load backend chat history into local state
  useEffect(() => {
    if (chatHistory && chatHistory.length > 0) {
      setLocalMessages(chatHistory);
    } else {
      setLocalMessages([]);
    }
  }, [chatHistory]);

  // Save lesson view position
  useEffect(() => {
    if (!course || !currentLesson || !manualPosition) return;

    const timeoutId = window.setTimeout(() => {
      saveLessonPosition({
        courseId: id,
        chapterIndex: activeChapterIndex,
        lessonIndex: activeLessonIndex,
      });
    }, 700);

    return () => window.clearTimeout(timeoutId);
  }, [
    activeChapterIndex,
    activeLessonIndex,
    course,
    currentLesson,
    id,
    manualPosition,
    saveLessonPosition,
  ]);

  // Start study session
  useEffect(() => {
    if (!loadedCourseId) return;

    let disposed = false;

    startStudySession(loadedCourseId)
      .then((session) => {
        if (disposed) {
          endStudySession(session.id);
          return;
        }
        sessionIdRef.current = session.id;
      })
      .catch(() => {
        sessionIdRef.current = null;
      });

    return () => {
      disposed = true;
      const sessionId = sessionIdRef.current;
      if (sessionId) {
        endStudySession(sessionId);
        sessionIdRef.current = null;
      }
    };
  }, [endStudySession, loadedCourseId, startStudySession]);

  // Send heartbeat
  useEffect(() => {
    const intervalId = window.setInterval(() => {
      if (sessionIdRef.current) {
        sendHeartbeat(sessionIdRef.current);
        refetchStats();
      }
    }, 60000);

    return () => window.clearInterval(intervalId);
  }, [sendHeartbeat, refetchStats]);

  const handleLessonSelect = useCallback((chapterIdx: number, lessonIdx: number) => {
    setManualPosition({ chapterIndex: chapterIdx, lessonIndex: lessonIdx });
    setActiveTab("content");
  }, []);

  const handleNextLesson = useCallback(() => {
    if (!currentChapter) return;

    if (activeLessonIndex < (currentChapter.lessons?.length || 0) - 1) {
      setManualPosition({
        chapterIndex: activeChapterIndex,
        lessonIndex: activeLessonIndex + 1,
      });
      setActiveTab("content");
    } else if (activeChapterIndex < chapters.length - 1) {
      setManualPosition({
        chapterIndex: activeChapterIndex + 1,
        lessonIndex: 0,
      });
      setActiveTab("content");
    }
  }, [activeChapterIndex, activeLessonIndex, chapters.length, currentChapter]);

  const handlePrevLesson = useCallback(() => {
    if (activeLessonIndex > 0) {
      setManualPosition({
        chapterIndex: activeChapterIndex,
        lessonIndex: activeLessonIndex - 1,
      });
      setActiveTab("content");
    } else if (activeChapterIndex > 0) {
      const prevChapterIdx = activeChapterIndex - 1;
      const prevChapterLessonsCount = chapters[prevChapterIdx]?.lessons?.length || 0;
      setManualPosition({
        chapterIndex: prevChapterIdx,
        lessonIndex: prevChapterLessonsCount > 0 ? prevChapterLessonsCount - 1 : 0,
      });
      setActiveTab("content");
    }
  }, [activeChapterIndex, activeLessonIndex, chapters]);

  // Keyboard navigation
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (isEditableTarget(event.target) || event.altKey || event.ctrlKey || event.metaKey) {
        return;
      }

      if (event.key === "ArrowRight") {
        event.preventDefault();
        handleNextLesson();
      }

      if (event.key === "ArrowLeft") {
        event.preventDefault();
        handlePrevLesson();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleNextLesson, handlePrevLesson]);

  const handleToggleLessonCompletion = () => {
    if (!currentLesson?.id || isCompletionPending) return;

    const variables = { courseId: id, lessonId: currentLesson.id };
    if (isCurrentLessonCompleted) {
      unmarkLessonComplete.mutate(variables, {
        onSuccess: () => {
          refetchProgress();
          refetchSummary();
        }
      });
    } else {
      markLessonComplete.mutate(variables, {
        onSuccess: () => {
          refetchProgress();
          refetchSummary();
        }
      });
    }
  };

  // AI Tutor Streaming send handler
  const handleSendChatMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim() || isTutorTyping) return;

    const messageContent = chatInput.trim();
    setChatInput("");

    // Append user message locally
    const userMsg: ChatMessage = {
      id: Math.random().toString(),
      course_id: id,
      role: "user",
      content: messageContent,
      created_at: new Date().toISOString(),
    };
    setLocalMessages((prev) => [...prev, userMsg]);
    setIsTutorTyping(true);

    const token = await getToken();
    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"}/courses/${id}/chat`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({ content: messageContent }),
        }
      );

      if (!response.ok) {
        throw new Error("Tutor chat failed");
      }

      // Add placeholder assistant message
      const assistantMsgId = Math.random().toString();
      const assistantMsg: ChatMessage = {
        id: assistantMsgId,
        course_id: id,
        role: "assistant",
        content: "",
        created_at: new Date().toISOString(),
      };
      setLocalMessages((prev) => [...prev, assistantMsg]);

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      let done = false;
      let streamedContent = "";

      while (!done && reader) {
        const { value, done: readDone } = await reader.read();
        done = readDone;
        if (value) {
          const chunk = decoder.decode(value, { stream: true });
          streamedContent += chunk;
          setLocalMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantMsgId ? { ...msg, content: streamedContent } : msg
            )
          );
        }
      }
      // Re-align with DB records
      refetchChatHistory();
    } catch (error) {
      console.error(error);
      const errorMsg: ChatMessage = {
        id: Math.random().toString(),
        course_id: id,
        role: "assistant",
        content: "Sorry, I encountered an error. Please try sending your question again.",
        created_at: new Date().toISOString(),
      };
      setLocalMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsTutorTyping(false);
    }
  };

  const handleClearChatHistory = () => {
    if (confirm("Are you sure you want to clear chat history with the tutor?")) {
      clearChatMutation.mutate(id, {
        onSuccess: () => {
          setLocalMessages([]);
        },
      });
    }
  };

  // Quiz handlers
  const handleGenerateQuiz = () => {
    generateQuizMutation.mutate(
      { courseId: id },
      {
        onSuccess: () => {
          refetchQuizzes();
        },
      }
    );
  };

  const handleStartQuiz = (quiz: Quiz) => {
    setSelectedQuiz(quiz);
    setQuizAnswers({});
    setQuizResult(null);
  };

  const handleQuizAnswerSelect = (questionId: string, optionIndex: number | string) => {
    setQuizAnswers((prev) => ({
      ...prev,
      [questionId]: String(optionIndex),
    }));
  };

  const handleQuizSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedQuiz) return;

    submitQuizAttemptMutation.mutate(
      {
        quizId: selectedQuiz.id,
        answers: quizAnswers,
      },
      {
        onSuccess: (attemptData) => {
          setQuizResult(attemptData);
        },
      }
    );
  };

  if (isLoading) {
    return <LessonViewerSkeleton />;
  }

  if (error || !course) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4 text-center">
        <div className="mb-4 text-4xl">!</div>
        <h2 className="text-xl font-semibold text-foreground">Failed to load course</h2>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          {error?.message ||
            "The course you are looking for could not be found or has not been generated yet."}
        </p>
        <Link
          href="/dashboard"
          className="mt-6 inline-flex h-10 items-center justify-center rounded-lg border border-border bg-secondary/50 px-6 text-sm font-medium text-foreground transition-colors hover:bg-secondary"
        >
          Back to Dashboard
        </Link>
      </div>
    );
  }

  const isLastLesson = Boolean(
    currentChapter &&
    activeChapterIndex === chapters.length - 1 &&
    activeLessonIndex === (currentChapter.lessons?.length || 0) - 1
  );
  const isFirstLesson = activeChapterIndex === 0 && activeLessonIndex === 0;

  return (
    <div className="flex h-[calc(100vh-3.5rem)] overflow-hidden bg-background relative">
      
      {/* Left Sidebar */}
      <aside className="hidden h-full w-80 flex-col border-r border-border/50 bg-card/30 md:flex">
        <div className="border-b border-border/50 p-6 space-y-4">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 text-xs text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="h-3 w-3" aria-hidden="true" />
            Back to Dashboard
          </Link>

          {/* Search Widget */}
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
            <input
              type="text"
              placeholder="Semantic search..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-8 pr-7 py-1.5 rounded-lg border border-input bg-background/50 text-xs text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-primary"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery("")}
                className="absolute right-2 top-2 text-muted-foreground hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div>
            <span className="mb-1 inline-flex rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-medium uppercase text-primary">
              {course.difficulty}
            </span>
            <h2 className="line-clamp-2 text-sm font-bold leading-snug text-foreground">
              {course.title}
            </h2>
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="text-muted-foreground">Course Progress</span>
              <span className="font-medium text-foreground">
                {isProgressBusy ? "--" : Math.round(progressPercent)}%
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-secondary">
              <div
                className="h-full rounded-full bg-primary transition-all duration-500"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 text-[10px]">
            <div className="rounded-lg border border-border/60 bg-background/40 p-2">
              <div className="text-muted-foreground">Lessons</div>
              <div className="mt-0.5 font-medium text-foreground">
                {completedCount}/{totalLessons}
              </div>
            </div>
            <div className="rounded-lg border border-border/60 bg-background/40 p-2">
              <div className="text-muted-foreground">Study Time</div>
              <div className="mt-0.5 font-medium text-foreground">
                {studyStats?.total_minutes ?? 0} mins
              </div>
            </div>
          </div>
        </div>

        {/* Chapters & Lessons Menu */}
        <div className="flex-1 space-y-4 overflow-y-auto p-4 relative">
          <AnimatePresence>
            {searchQuery.length >= 2 ? (
              // Search Hits Panel
              <motion.div
                initial={{ opacity: 0, y: 5 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 5 }}
                className="absolute inset-0 bg-background p-4 z-10 space-y-3"
              >
                <div className="flex justify-between items-center text-xs font-semibold text-muted-foreground border-b pb-2">
                  <span>SEARCH RESULTS</span>
                  {isSearching && <Loader2 className="h-3 w-3 animate-spin text-primary" />}
                </div>

                {searchResults && searchResults.results.length > 0 ? (
                  <div className="space-y-2 overflow-y-auto max-h-[85%]">
                    {searchResults.results.map((hit) => (
                      <button
                        key={hit.id}
                        onClick={() => {
                          if (hit.type === "lesson" && hit.lesson_index !== null) {
                            handleLessonSelect(hit.chapter_index, hit.lesson_index);
                          } else {
                            handleLessonSelect(hit.chapter_index, 0);
                          }
                          setSearchQuery("");
                        }}
                        className="w-full text-left p-2.5 rounded-lg border border-border bg-card/50 hover:border-primary/30 hover:bg-secondary/20 transition-all text-xs space-y-1 block"
                      >
                        <div className="flex justify-between font-bold text-foreground">
                          <span className="truncate pr-2">{hit.title}</span>
                          <span className="text-[10px] text-primary/70">{hit.type}</span>
                        </div>
                        {hit.chapter_title && (
                          <div className="text-[10px] text-muted-foreground">
                            Ch {hit.chapter_index + 1}: {hit.chapter_title}
                          </div>
                        )}
                        <p className="text-[10px] text-muted-foreground/80 leading-normal line-clamp-2 mt-1">
                          {hit.snippet}
                        </p>
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-10 text-xs text-muted-foreground">
                    No results found for &quot;{searchQuery}&quot;
                  </div>
                )}
              </motion.div>
            ) : null}
          </AnimatePresence>

          {chapters.map((chapter, chIdx) => (
            <div key={chapter.id || chIdx} className="space-y-1">
              <h3 className="px-3 py-1.5 text-xs font-semibold uppercase text-muted-foreground">
                Chapter {chapter.order || chIdx + 1}: {chapter.title}
              </h3>
              <div className="space-y-0.5">
                {chapter.lessons?.map((lesson, lIdx) => {
                  const isActive = activeChapterIndex === chIdx && activeLessonIndex === lIdx && activeTab !== "quizzes";
                  const isCompleted = completedLessonIds.has(lesson.id);

                  return (
                    <button
                      key={lesson.id || `${chIdx}-${lIdx}`}
                      onClick={() => handleLessonSelect(chIdx, lIdx)}
                      className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition-all duration-150 ${
                        isActive
                          ? "border-l-2 border-primary bg-primary/10 font-medium text-primary"
                          : "text-muted-foreground hover:bg-secondary/40 hover:text-foreground"
                      }`}
                    >
                      <span className="line-clamp-1 flex-1 pr-2">
                        {lesson.order || lIdx + 1}. {lesson.title}
                      </span>
                      {isCompleted ? (
                        <CheckCircle2
                          className="h-4 w-4 flex-shrink-0 text-emerald-500"
                          aria-hidden="true"
                        />
                      ) : (
                        <Circle
                          className="h-3.5 w-3.5 flex-shrink-0 text-muted-foreground/50"
                          aria-hidden="true"
                        />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </aside>

      {/* Main Lesson Viewer Pane */}
      <section className="flex h-full flex-1 flex-col overflow-hidden bg-background">
        <div className="flex items-center justify-between border-b border-border/50 bg-card/20 p-4 md:hidden">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3 w-3" aria-hidden="true" />
            Dashboard
          </Link>
          <span className="text-xs font-semibold text-foreground">
            Chapter {activeChapterIndex + 1} / Lesson {activeLessonIndex + 1}
          </span>
          <div className="h-1.5 w-16 overflow-hidden rounded-full bg-secondary">
            <div className="h-full bg-primary" style={{ width: `${progressPercent}%` }} />
          </div>
        </div>

        {/* Tab Headers */}
        <div className="flex flex-shrink-0 items-center justify-between gap-4 overflow-x-auto border-b border-border/50 bg-card/10 px-6 py-2">
          <div className="flex gap-2">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => {
                  setActiveTab(tab.id);
                  if (tab.id !== "quizzes") {
                    setSelectedQuiz(null);
                  }
                }}
                className={`relative rounded-lg px-4 py-2 text-xs font-medium transition-all ${
                  activeTab === tab.id
                    ? "bg-secondary text-foreground"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {activeTab !== "quizzes" && (
            <button
              onClick={handleToggleLessonCompletion}
              disabled={!currentLesson || isCompletionPending}
              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors disabled:pointer-events-none disabled:opacity-60 ${
                isCurrentLessonCompleted
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                  : "border-border hover:bg-secondary"
              }`}
            >
              {isCompletionPending ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <CheckCircle2
                  className={`h-4 w-4 ${
                    isCurrentLessonCompleted ? "text-emerald-500" : "text-muted-foreground"
                  }`}
                  aria-hidden="true"
                />
              )}
              {isCurrentLessonCompleted ? "Completed" : "Mark Complete"}
            </button>
          )}
        </div>

        {/* Main Content Area */}
        <div className="flex-1 overflow-y-auto p-6 md:p-10">
          <div className="mx-auto max-w-3xl">
            <AnimatePresence mode="wait">
              {activeTab === "quizzes" ? (
                // QUIZ MODE PANE
                <motion.div
                  key="quizzes-pane"
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -10 }}
                  className="space-y-6"
                >
                  {!selectedQuiz ? (
                    // Quiz Selection List
                    <div className="space-y-6">
                      <div className="flex justify-between items-center border-b pb-4">
                        <div>
                          <h2 className="text-xl font-bold text-foreground">Course Quizzes</h2>
                          <p className="text-sm text-muted-foreground mt-1">
                            Generate structured AI quizzes to review your course understanding.
                          </p>
                        </div>
                        <button
                          onClick={handleGenerateQuiz}
                          disabled={generateQuizMutation.isPending}
                          className="inline-flex h-9 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-xs font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50 transition-all"
                        >
                          {generateQuizMutation.isPending ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Sparkles className="h-4 w-4" />
                          )}
                          Generate Quiz
                        </button>
                      </div>

                      {quizzes && quizzes.length > 0 ? (
                        <div className="grid gap-4">
                          {quizzes.map((quiz, quizIdx) => (
                            <div
                              key={quiz.id}
                              className="rounded-xl border border-border bg-card/40 p-5 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 hover:border-primary/20 transition-all"
                            >
                              <div className="space-y-1">
                                <h3 className="font-bold text-foreground">{quiz.title}</h3>
                                <p className="text-xs text-muted-foreground">
                                  Quiz {quizIdx + 1} • {quiz.questions?.length ?? 0} questions
                                </p>
                              </div>
                              <button
                                onClick={() => handleStartQuiz(quiz)}
                                className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-border bg-background px-4 text-xs font-medium hover:bg-secondary transition-all"
                              >
                                <Play className="h-3 w-3 fill-current" />
                                Start Quiz
                              </button>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="text-center py-20 rounded-xl border border-dashed border-border bg-card/10">
                          <HelpCircle className="h-10 w-10 text-muted-foreground/60 mx-auto mb-3" />
                          <h3 className="font-bold text-foreground">No quizzes generated yet</h3>
                          <p className="text-sm text-muted-foreground mt-1 max-w-sm mx-auto">
                            Click &quot;Generate Quiz&quot; above to create a review quiz for this course.
                          </p>
                        </div>
                      )}
                    </div>
                  ) : quizResult ? (
                    // Quiz Scoring Results Panel
                    <div className="space-y-6">
                      <div className="rounded-xl border border-border bg-card/30 p-6 text-center space-y-4">
                        <Trophy className="h-12 w-12 text-amber-400 mx-auto animate-bounce" />
                        <div>
                          <h2 className="text-2xl font-bold text-foreground">Quiz Submitted!</h2>
                          <p className="text-sm text-muted-foreground mt-1">
                            Review your score and detailed answer explanations below.
                          </p>
                        </div>
                        <div className="text-4xl font-extrabold text-primary">
                          {Math.round(quizResult.score)}%
                        </div>
                        <p className="text-xs text-muted-foreground">
                          Scored {quizResult.correct_answers} out of {quizResult.total_questions} questions correctly
                        </p>
                        <button
                          onClick={() => setSelectedQuiz(null)}
                          className="inline-flex h-9 items-center justify-center rounded-lg border border-border px-5 text-xs font-semibold hover:bg-secondary transition-all"
                        >
                          Back to Quiz List
                        </button>
                      </div>

                      {/* Question Corrections */}
                      <div className="space-y-4 mt-6">
                        <h3 className="font-bold text-foreground">Question Review</h3>
                        {selectedQuiz.questions.map((q, idx) => {
                          const userAnswer = quizAnswers[q.id];
                          const isCorrect = (q.options.length === 2 && q.options[1] === "short_answer")
                            ? String(userAnswer).trim().toLowerCase() === q.options[0].trim().toLowerCase()
                            : String(userAnswer) === String(q.correct_answer);

                          return (
                            <div
                              key={q.id}
                              className={`rounded-xl border p-5 space-y-3 bg-card/25 ${
                                isCorrect ? "border-emerald-500/20" : "border-destructive/20"
                              }`}
                            >
                              <div className="flex gap-2.5 items-start">
                                <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${
                                  isCorrect ? "bg-emerald-500/20 text-emerald-400" : "bg-destructive/20 text-destructive-foreground"
                                }`}>
                                  {idx + 1}
                                </span>
                                <h4 className="font-bold text-sm text-foreground">{q.question}</h4>
                              </div>

                              <div className="pl-7 space-y-2 text-xs">
                                {(q.options.length === 2 && q.options[1] === "short_answer") ? (
                                  <div className="space-y-1">
                                    <div className="text-muted-foreground">
                                      Your Answer:{" "}
                                      <span className={isCorrect ? "text-emerald-400 font-bold" : "text-destructive font-bold"}>
                                        {userAnswer || "(None)"}
                                      </span>
                                    </div>
                                    <div className="text-emerald-400">
                                      Correct Answer: <span className="font-bold">{q.options[0]}</span>
                                    </div>
                                  </div>
                                ) : (
                                  <div className="grid gap-2 sm:grid-cols-2">
                                    {q.options.map((opt, optIdx) => {
                                      const isSelected = String(userAnswer) === String(optIdx);
                                      const isCorrectOpt = String(q.correct_answer) === String(optIdx);
                                      return (
                                        <div
                                          key={optIdx}
                                          className={`p-2 rounded-lg border text-left ${
                                            isCorrectOpt
                                              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                                              : isSelected
                                              ? "border-destructive/30 bg-destructive/10 text-destructive-foreground"
                                              : "border-border/60 text-muted-foreground"
                                          }`}
                                        >
                                          {optIdx + 1}. {opt}
                                        </div>
                                      );
                                    })}
                                  </div>
                                )}

                                {q.explanation && (
                                  <div className="mt-3 p-3 rounded-lg bg-secondary/35 text-muted-foreground text-xs italic leading-relaxed">
                                    <strong>Explanation:</strong> {q.explanation}
                                  </div>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ) : (
                    // Quiz Playing Screen
                    <form onSubmit={handleQuizSubmit} className="space-y-6">
                      <div className="flex justify-between items-center border-b pb-4">
                        <div>
                          <h2 className="text-lg font-bold text-foreground">{selectedQuiz.title}</h2>
                          <p className="text-xs text-muted-foreground mt-0.5">
                            Answer all questions and submit to view explanations.
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => setSelectedQuiz(null)}
                          className="text-xs text-muted-foreground hover:text-foreground"
                        >
                          Cancel
                        </button>
                      </div>

                      <div className="space-y-6">
                        {selectedQuiz.questions?.map((q, idx) => (
                          <div key={q.id} className="rounded-xl border border-border/80 bg-card/20 p-5 space-y-3">
                            <h3 className="font-bold text-sm text-foreground flex gap-2">
                              <span>{idx + 1}.</span>
                              <span>{q.question}</span>
                            </h3>

                            {/* Options area */}
                            <div className="pl-5 text-xs">
                              {q.options.length === 2 && q.options[1] === "short_answer" ? (
                                // Short Answer Field
                                <input
                                  type="text"
                                  placeholder="Type your answer here..."
                                  value={quizAnswers[q.id] || ""}
                                  onChange={(e) => handleQuizAnswerSelect(q.id, e.target.value)}
                                  className="w-full max-w-md px-3 py-2 rounded-lg border border-input bg-background text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-primary"
                                />
                              ) : (
                                // MCQ or True/False
                                <div className="grid gap-2 sm:grid-cols-2">
                                  {q.options.map((option, optIdx) => {
                                    const isSelected = quizAnswers[q.id] === String(optIdx);
                                    return (
                                      <button
                                        type="button"
                                        key={optIdx}
                                        onClick={() => handleQuizAnswerSelect(q.id, optIdx)}
                                        className={`w-full text-left p-2.5 rounded-lg border transition-all ${
                                          isSelected
                                            ? "border-primary bg-primary/10 text-primary font-bold"
                                            : "border-border hover:bg-secondary/40 text-muted-foreground"
                                        }`}
                                      >
                                        {optIdx + 1}. {option}
                                      </button>
                                    );
                                  })}
                                </div>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>

                      <button
                        type="submit"
                        disabled={submitQuizAttemptMutation.isPending}
                        className="w-full py-3 rounded-lg bg-primary text-primary-foreground font-bold text-sm hover:opacity-90 disabled:opacity-50 transition-all flex justify-center items-center gap-2"
                      >
                        {submitQuizAttemptMutation.isPending && (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        )}
                        Submit Quiz
                      </button>
                    </form>
                  )}
                </motion.div>
              ) : currentLesson ? (
                // STANDARD LESSON DETAIL PANE
                <motion.div
                  key={`${activeChapterIndex}-${activeLessonIndex}-${activeTab}`}
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -15 }}
                  transition={{ duration: 0.25 }}
                  className="space-y-6"
                >
                  {activeTab === "content" && (
                    <article className="prose prose-invert max-w-none">
                      <div className="flex flex-wrap items-center gap-3 text-xs font-medium uppercase text-primary/80">
                        <span>
                          Chapter {activeChapterIndex + 1} / Lesson {activeLessonIndex + 1}
                        </span>
                        <span className="inline-flex items-center gap-1 normal-case text-muted-foreground">
                          <Clock3 className="h-3.5 w-3.5" aria-hidden="true" />
                          {readingMinutes} min read
                        </span>
                      </div>
                      <h1 className="mb-6 mt-2 text-3xl font-bold text-foreground">
                        {currentLesson.title}
                      </h1>
                      <div className="space-y-4 leading-relaxed text-muted-foreground">
                        <ReactMarkdown>{lessonBody}</ReactMarkdown>
                      </div>
                    </article>
                  )}

                  {activeTab === "concepts" && (
                    <LessonList
                      title="Key Concepts"
                      itemTitle="Concept"
                      items={getLessonListField(currentLesson, "key_concepts")}
                    />
                  )}

                  {activeTab === "examples" && (
                    <LessonList
                      title="Illustrative Examples"
                      itemTitle="Example"
                      items={getLessonListField(currentLesson, "examples")}
                      variant="secondary"
                    />
                  )}

                  {activeTab === "takeaways" && (
                    <TakeawayList items={getLessonListField(currentLesson, "key_takeaways")} />
                  )}
                </motion.div>
              ) : (
                <div className="py-20 text-center text-muted-foreground">
                  No lesson content found.
                </div>
              )}
            </AnimatePresence>
          </div>
        </div>

        {/* Footer controls */}
        {activeTab !== "quizzes" && (
          <div className="flex flex-shrink-0 items-center justify-between border-t border-border/50 bg-card/10 px-6 py-4">
            <button
              onClick={handlePrevLesson}
              disabled={isFirstLesson}
              className="inline-flex h-9 items-center justify-center gap-2 rounded-lg border border-border px-4 text-xs font-medium text-foreground transition-colors hover:bg-secondary disabled:pointer-events-none disabled:opacity-30"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Previous
            </button>

            <span className="hidden items-center gap-2 text-xs text-muted-foreground sm:inline-flex">
              <BookOpen className="h-4 w-4" aria-hidden="true" />
              Chapter {activeChapterIndex + 1} of {chapters.length} / Lesson{" "}
              {activeLessonIndex + 1} of {currentChapter?.lessons?.length || 0}
            </span>

            <button
              onClick={handleNextLesson}
              disabled={isLastLesson}
              className="inline-flex h-9 items-center justify-center gap-2 rounded-lg border border-border px-4 text-xs font-medium text-foreground transition-colors hover:bg-secondary disabled:pointer-events-none disabled:opacity-30"
            >
              Next
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}
      </section>

      {/* Floating AI Tutor Toggle button */}
      <button
        onClick={() => setIsTutorOpen(!isTutorOpen)}
        className="fixed bottom-6 right-6 h-12 w-12 rounded-full shadow-lg bg-primary hover:scale-105 transition-transform flex items-center justify-center text-primary-foreground z-40 border border-primary/25 cursor-pointer"
        style={{
          boxShadow: "0 0 15px rgba(var(--primary-rgb), 0.3)",
        }}
      >
        <MessageSquare className="h-5 w-5 fill-current" />
      </button>

      {/* AI Tutor Chat Drawer Panel */}
      <AnimatePresence>
        {isTutorOpen && (
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 25, stiffness: 220 }}
            className="fixed inset-y-0 right-0 w-80 md:w-96 border-l border-border bg-card/95 backdrop-blur-md shadow-2xl flex flex-col z-50 overflow-hidden"
          >
            {/* Drawer Header */}
            <div className="p-4 border-b border-border/50 flex justify-between items-center bg-card">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-primary animate-pulse" />
                <span className="font-bold text-sm text-foreground">AI Tutor Assistant</span>
              </div>
              <div className="flex items-center gap-2">
                {localMessages.length > 0 && (
                  <button
                    onClick={handleClearChatHistory}
                    className="p-1.5 rounded-lg text-muted-foreground hover:text-destructive transition-colors"
                    title="Clear History"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
                <button
                  onClick={() => setIsTutorOpen(false)}
                  className="p-1.5 rounded-lg text-muted-foreground hover:text-foreground transition-colors"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            {/* Chat Messages Log */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-background/30">
              {localMessages.length > 0 ? (
                localMessages.map((msg) => {
                  const isUser = msg.role === "user";
                  return (
                    <div
                      key={msg.id}
                      className={`flex ${isUser ? "justify-end" : "justify-start"}`}
                    >
                      <div
                        className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-xs leading-normal leading-relaxed ${
                          isUser
                            ? "bg-primary text-primary-foreground font-medium rounded-tr-none"
                            : "bg-secondary text-foreground rounded-tl-none prose prose-invert max-w-none"
                        }`}
                      >
                        {isUser ? (
                          msg.content
                        ) : (
                          <ReactMarkdown>{msg.content}</ReactMarkdown>
                        )}
                      </div>
                    </div>
                  );
                })
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-center text-muted-foreground space-y-2 p-6">
                  <Sparkles className="h-8 w-8 text-primary/40" />
                  <h4 className="font-bold text-sm text-foreground">Ask anything about the PDF</h4>
                  <p className="text-xs">
                    I will answer questions directly using the text chunks extracted from your uploaded file.
                  </p>
                </div>
              )}
              {isTutorTyping && (
                <div className="flex justify-start">
                  <div className="rounded-2xl rounded-tl-none bg-secondary px-4 py-2.5 text-xs text-muted-foreground flex items-center gap-1">
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
                    Tutor is thinking...
                  </div>
                </div>
              )}
              <div ref={chatBottomRef} />
            </div>

            {/* Chat Input form */}
            <form onSubmit={handleSendChatMessage} className="p-4 border-t border-border bg-card">
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Ask a question..."
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  className="flex-1 px-3 py-2 rounded-lg border border-input bg-background text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-primary"
                />
                <button
                  type="submit"
                  disabled={!chatInput.trim() || isTutorTyping}
                  className="h-8 w-8 rounded-lg bg-primary hover:opacity-90 disabled:opacity-50 flex items-center justify-center text-primary-foreground flex-shrink-0 cursor-pointer"
                >
                  <Send className="h-3.5 w-3.5 fill-current" />
                </button>
              </div>
            </form>
          </motion.aside>
        )}
      </AnimatePresence>

    </div>
  );
}

function LessonList({
  title,
  itemTitle,
  items,
  variant = "card",
}: {
  title: string;
  itemTitle: string;
  items: string[];
  variant?: "card" | "secondary";
}) {
  return (
    <div className="space-y-4">
      <h2 className="mb-4 text-xl font-semibold text-foreground">{title}</h2>
      {items.length > 0 ? (
        <div className="grid gap-3">
          {items.map((item, idx) => (
            <div
              key={`${itemTitle}-${idx}`}
              className={`rounded-lg border border-border p-5 ${
                variant === "secondary" ? "bg-secondary/20" : "bg-card/40 glass"
              }`}
            >
              <h3 className="mb-1 font-semibold text-primary">
                {itemTitle} {idx + 1}
              </h3>
              <p className="text-sm leading-relaxed text-muted-foreground">{item}</p>
            </div>
          ))}
        </div>
      ) : (
        <p className="rounded-lg border border-border bg-card/40 p-5 text-sm text-muted-foreground">
          Nothing added for this lesson yet.
        </p>
      )}
    </div>
  );
}

function TakeawayList({ items }: { items: string[] }) {
  return (
    <div className="space-y-4">
      <h2 className="mb-4 text-xl font-semibold text-foreground">Key Takeaways</h2>
      <div className="rounded-lg border border-border bg-card p-6">
        {items.length > 0 ? (
          <ul className="space-y-3">
            {items.map((takeaway, idx) => (
              <li key={`takeaway-${idx}`} className="flex items-start gap-3">
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                  aria-hidden="true"
                />
                <span className="text-sm leading-relaxed text-muted-foreground">
                  {takeaway}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            Nothing added for this lesson yet.
          </p>
        )}
      </div>
    </div>
  );
}

function LessonViewerSkeleton() {
  return (
    <div className="flex h-[calc(100vh-3.5rem)] overflow-hidden bg-background">
      <aside className="hidden h-full w-80 flex-col border-r border-border/50 bg-card/30 md:flex">
        <div className="space-y-4 border-b border-border/50 p-6">
          <div className="h-3 w-28 animate-pulse rounded bg-secondary" />
          <div className="h-4 w-20 animate-pulse rounded-full bg-secondary" />
          <div className="h-5 w-56 animate-pulse rounded bg-secondary" />
          <div className="h-2 w-full animate-pulse rounded-full bg-secondary" />
        </div>
        <div className="flex-1 space-y-5 p-4">
          {Array.from({ length: 4 }).map((_, chapterIndex) => (
            <div key={`chapter-skeleton-${chapterIndex}`} className="space-y-2">
              <div className="h-3 w-44 animate-pulse rounded bg-secondary" />
              {Array.from({ length: 3 }).map((__, lessonIndex) => (
                <div
                  key={`lesson-skeleton-${chapterIndex}-${lessonIndex}`}
                  className="h-9 animate-pulse rounded-lg bg-secondary/70"
                />
              ))}
            </div>
          ))}
        </div>
      </aside>
      <section className="flex flex-1 flex-col overflow-hidden">
        <div className="flex gap-2 border-b border-border/50 bg-card/10 px-6 py-3">
          {Array.from({ length: 4 }).map((_, index) => (
            <div key={`tab-skeleton-${index}`} className="h-8 w-24 animate-pulse rounded-lg bg-secondary" />
          ))}
        </div>
        <div className="flex-1 p-6 md:p-10">
          <div className="mx-auto max-w-3xl space-y-6">
            <div className="h-4 w-40 animate-pulse rounded bg-secondary" />
            <div className="h-10 w-3/4 animate-pulse rounded bg-secondary" />
            <div className="space-y-3">
              {Array.from({ length: 8 }).map((_, index) => (
                <div
                  key={`body-skeleton-${index}`}
                  className="h-4 animate-pulse rounded bg-secondary"
                  style={{ width: `${index % 3 === 0 ? 88 : 100}%` }}
                />
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
