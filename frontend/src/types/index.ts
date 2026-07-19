/**
 * Patshala AI — Shared Type Definitions
 *
 * Core domain types used across the frontend.
 * These mirror the backend Pydantic schemas for type safety.
 */

// ---- Document Status ----
export type DocumentStatus =
  | "uploading"
  | "uploaded"
  | "extracting"
  | "cleaning"
  | "chunking"
  | "embedding"
  | "generating"
  | "completed"
  | "failed";

// ---- User ----
export interface UserProfile {
  id: string;
  email: string;
  full_name: string | null;
  avatar_url: string | null;
  created_at: string;
}

// ---- Document ----
export interface UploadedDocument {
  id: string;
  user_id: string;
  filename: string;
  file_size: number;
  page_count: number;
  status: DocumentStatus;
  storage_path: string;
  created_at: string;
  updated_at: string;
}

// ---- Course ----
export interface Course {
  id: string;
  document_id: string;
  user_id: string;
  title: string;
  description: string;
  difficulty: "beginner" | "intermediate" | "advanced";
  estimated_hours: number;
  learning_objectives: string[];
  prerequisites: string[];
  structure: CourseStructure;
  created_at: string;
  updated_at: string;
}

export interface CourseStructure {
  chapters: Chapter[];
}

export interface Chapter {
  id: string;
  title: string;
  order: number;
  summary: string;
  lessons: Lesson[];
}

export interface Lesson {
  id: string;
  title: string;
  order: number;
  content: string;
  key_concepts: string[];
  examples: string[];
  key_takeaways: string[];
}

// ---- API Responses ----
export interface ApiResponse<T> {
  data: T;
  message?: string;
}

export interface ApiError {
  error: true;
  message: string;
  status_code: number;
}

// ---- Processing Status ----
export interface ProcessingStatus {
  document_id: string;
  status: DocumentStatus;
  progress: number;
  current_step: string;
  error_message?: string;
}

// ---- Progress (Day 2) ----
export interface ProgressEntry {
  id: string;
  lesson_id: string | null;
  chapter_id: string | null;
  status: string;
  completed_at: string | null;
}

export interface ProgressSummary {
  course_id: string;
  total_lessons: number;
  completed_lessons: number;
  completion_percent: number;
  last_chapter_index: number | null;
  last_lesson_index: number | null;
}

export interface SavePositionRequest {
  chapter_index: number;
  lesson_index: number;
}

// ---- Study Sessions (Day 2) ----
export interface SessionResponse {
  id: string;
  course_id: string;
  started_at: string;
  ended_at: string | null;
  duration_minutes: number | null;
}

export interface StudyStats {
  total_minutes: number;
  session_count: number;
}


// ---- Quiz (Phase 3) ----
export interface QuizQuestion {
  id: string;
  question: string;
  options: string[];
  correct_answer: number;
  explanation: string;
  order: number;
}

export interface Quiz {
  id: string;
  course_id: string;
  chapter_id: string | null;
  title: string;
  questions: QuizQuestion[];
  created_at: string;
}

export interface QuizAttempt {
  id: string;
  user_id: string;
  quiz_id: string;
  score: number;
  total_questions: number;
  correct_answers: number;
  answers: Record<string, string | number>;
  created_at: string;
}

// ---- Chat / Tutor (Phase 3) ----
export interface ChatMessage {
  id: string;
  course_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

// ---- Search (Phase 3) ----
export interface SearchHit {
  type: "chapter" | "lesson";
  id: string;
  title: string;
  chapter_title: string | null;
  chapter_index: number;
  lesson_index: number | null;
  snippet: string;
  score: number;
}

export interface SearchResponse {
  query: string;
  results: SearchHit[];
}

// ---- Dashboard (Phase 3) ----
export interface ActivityListItem {
  id: string;
  type: "upload" | "course_create" | "lesson_complete" | "quiz_attempt" | "study_session";
  title: string;
  description: string;
  timestamp: string;
}

export interface ContinueLearningInfo {
  course_id: string;
  course_title: string;
  chapter_index: number;
  lesson_index: number;
  chapter_title: string;
  lesson_title: string;
  progress_percent: number;
}

export interface DashboardSummaryResponse {
  total_courses: number;
  total_study_minutes: number;
  average_quiz_score: number;
  recent_activity: ActivityListItem[];
  continue_learning: ContinueLearningInfo | null;
}


