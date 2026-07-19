/**
 * Patshala AI — API Service Hooks
 *
 * React Query hooks for all API operations.
 * Provides type-safe data fetching, caching, and mutations.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";
import { useAuth } from "@/hooks/use-auth";
import type {
  UploadedDocument,
  Course,
  ProcessingStatus,
  ProgressEntry,
  ProgressSummary,
  SessionResponse,
  StudyStats,
  Quiz,
  QuizAttempt,
  ChatMessage,
  SearchResponse,
  DashboardSummaryResponse,
} from "@/types";

// ---- Keys ----
export const queryKeys = {
  documents: ["documents"] as const,
  document: (id: string) => ["documents", id] as const,
  documentStatus: (id: string) => ["documents", id, "status"] as const,
  courses: ["courses"] as const,
  course: (id: string) => ["courses", id] as const,
  progress: (courseId: string) => ["progress", courseId] as const,
  progressSummary: (courseId: string) => ["progress", courseId, "summary"] as const,
  studyStats: (courseId: string) => ["sessions", courseId, "stats"] as const,
  dashboardSummary: ["dashboard", "summary"] as const,
  quizzes: (courseId: string) => ["courses", courseId, "quizzes"] as const,
  quiz: (id: string) => ["quizzes", id] as const,
  quizAttempts: (quizId: string) => ["quizzes", quizId, "attempts"] as const,
  chatHistory: (courseId: string) => ["courses", courseId, "chat"] as const,
  search: (courseId: string, q: string) => ["courses", courseId, "search", q] as const,
};

// ---- Documents ----
export function useDocuments() {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.documents,
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<UploadedDocument[]>("/pdf/", { token: token ?? undefined });
    },
  });
}

export function useDocumentStatus(documentId: string | null) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.documentStatus(documentId ?? ""),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<ProcessingStatus>(`/pdf/${documentId}/status`, {
        token: token ?? undefined,
      });
    },
    enabled: !!documentId,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status === "completed" || status === "failed") return false;
      return 2000; // Poll every 2 seconds while processing
    },
  });
}

export function useUploadPDF() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (file: File) => {
      const token = await getToken();
      const formData = new FormData();
      formData.append("file", file);
      return apiClient.upload<{ document_id: string; filename: string }>(
        "/pdf/upload",
        formData,
        token ?? undefined
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}

export function useProcessDocument() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (documentId: string) => {
      const token = await getToken();
      return apiClient.post<UploadedDocument>(
        `/pdf/${documentId}/process`,
        undefined,
        { token: token ?? undefined }
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.documents });
      queryClient.invalidateQueries({ queryKey: queryKeys.courses });
    },
  });
}

// ---- Courses ----
export function useCourses() {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.courses,
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<Course[]>("/courses/", { token: token ?? undefined });
    },
  });
}

export function useCourse(courseId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.course(courseId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<Course>(`/courses/${courseId}`, {
        token: token ?? undefined,
      });
    },
    enabled: !!courseId,
  });
}

// ---- Progress (Day 2) ----
export function useCourseProgress(courseId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.progress(courseId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<ProgressEntry[]>(`/progress/${courseId}`, {
        token: token ?? undefined,
      });
    },
    enabled: !!courseId,
  });
}

export function useProgressSummary(courseId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.progressSummary(courseId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<ProgressSummary>(`/progress/${courseId}/summary`, {
        token: token ?? undefined,
      });
    },
    enabled: !!courseId,
  });
}

export function useMarkLessonComplete() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ courseId, lessonId }: { courseId: string; lessonId: string }) => {
      const token = await getToken();
      return apiClient.post<ProgressEntry>(
        `/progress/${courseId}/lessons/${lessonId}/complete`,
        undefined,
        { token: token ?? undefined }
      );
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.progress(variables.courseId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.progressSummary(variables.courseId) });
    },
  });
}

export function useUnmarkLessonComplete() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ courseId, lessonId }: { courseId: string; lessonId: string }) => {
      const token = await getToken();
      return apiClient.delete<{ message: string }>(
        `/progress/${courseId}/lessons/${lessonId}/complete`,
        { token: token ?? undefined }
      );
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.progress(variables.courseId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.progressSummary(variables.courseId) });
    },
  });
}

export function useSavePosition() {
  const { getToken } = useAuth();

  return useMutation({
    mutationFn: async ({
      courseId,
      chapterIndex,
      lessonIndex,
    }: {
      courseId: string;
      chapterIndex: number;
      lessonIndex: number;
    }) => {
      const token = await getToken();
      return apiClient.post<{ message: string }>(
        `/progress/${courseId}/position`,
        { chapter_index: chapterIndex, lesson_index: lessonIndex },
        { token: token ?? undefined }
      );
    },
  });
}

// ---- Study Sessions (Day 2) ----
export function useStartSession() {
  const { getToken } = useAuth();

  return useMutation({
    mutationFn: async (courseId: string) => {
      const token = await getToken();
      return apiClient.post<SessionResponse>(
        "/sessions/start",
        { course_id: courseId },
        { token: token ?? undefined }
      );
    },
  });
}

export function useSessionHeartbeat() {
  const { getToken } = useAuth();

  return useMutation({
    mutationFn: async (sessionId: string) => {
      const token = await getToken();
      return apiClient.post<{ message: string }>(
        `/sessions/${sessionId}/heartbeat`,
        undefined,
        { token: token ?? undefined }
      );
    },
  });
}

export function useEndSession() {
  const { getToken } = useAuth();

  return useMutation({
    mutationFn: async (sessionId: string) => {
      const token = await getToken();
      return apiClient.post<SessionResponse>(
        `/sessions/${sessionId}/end`,
        undefined,
        { token: token ?? undefined }
      );
    },
  });
}

export function useStudyStats(courseId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.studyStats(courseId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<StudyStats>(`/sessions/${courseId}/stats`, {
        token: token ?? undefined,
      });
    },
    enabled: !!courseId,
  });
}

// ---- Dashboard (Phase 3) ----
export function useDashboardSummary() {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.dashboardSummary,
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<DashboardSummaryResponse>("/dashboard/summary", {
        token: token ?? undefined,
      });
    },
  });
}

// ---- Quizzes (Phase 3) ----
export function useQuizzes(courseId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.quizzes(courseId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<Quiz[]>(`/courses/${courseId}/quizzes`, {
        token: token ?? undefined,
      });
    },
    enabled: !!courseId,
  });
}

export function useQuiz(quizId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.quiz(quizId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<Quiz>(`/quizzes/${quizId}`, {
        token: token ?? undefined,
      });
    },
    enabled: !!quizId,
  });
}

export function useGenerateQuiz() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      courseId,
      chapterId,
    }: {
      courseId: string;
      chapterId?: string;
    }) => {
      const token = await getToken();
      return apiClient.post<Quiz>(
        `/courses/${courseId}/quizzes`,
        { chapter_id: chapterId || null },
        { token: token ?? undefined }
      );
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.quizzes(variables.courseId) });
    },
  });
}

export function useSubmitQuizAttempt() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      quizId,
      answers,
    }: {
      quizId: string;
      answers: Record<string, string | number>;
    }) => {
      const token = await getToken();
      return apiClient.post<QuizAttempt>(
        `/quizzes/${quizId}/attempts`,
        { answers },
        { token: token ?? undefined }
      );
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.quizAttempts(variables.quizId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboardSummary });
    },
  });
}

export function useQuizAttempts(quizId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.quizAttempts(quizId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<QuizAttempt[]>(`/quizzes/${quizId}/attempts`, {
        token: token ?? undefined,
      });
    },
    enabled: !!quizId,
  });
}

// ---- Chat / Tutor (Phase 3) ----
export function useChatHistory(courseId: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.chatHistory(courseId),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<ChatMessage[]>(`/courses/${courseId}/chat`, {
        token: token ?? undefined,
      });
    },
    enabled: !!courseId,
  });
}

export function useClearChatHistory() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (courseId: string) => {
      const token = await getToken();
      return apiClient.delete<{ success: boolean; message: string }>(
        `/courses/${courseId}/chat`,
        { token: token ?? undefined }
      );
    },
    onSuccess: (_data, courseId) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.chatHistory(courseId) });
    },
  });
}

// ---- Search (Phase 3) ----
export function useSearchCourse(courseId: string, query: string) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: queryKeys.search(courseId, query),
    queryFn: async () => {
      const token = await getToken();
      return apiClient.get<SearchResponse>(
        `/courses/${courseId}/search?q=${encodeURIComponent(query)}`,
        { token: token ?? undefined }
      );
    },
    enabled: !!courseId && query.length >= 2,
  });
}

