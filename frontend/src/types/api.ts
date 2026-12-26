import type { PaginatedResponse } from "./pagination";

export interface UserResponse {
  id: string;
  email: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  candidate_profile: CandidateProfileResponse | null;
}

export interface CandidateProfileResponse {
  id: string;
  full_name: string;
  experience_level: string | null;
  professional_summary: string | null;
  extracted_data: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserResponse;
}

export interface ErrorResponse {
  detail: string;
  code: string;
}

export interface SkillSummaryResponse {
  id: string;
  name: string;
  normalized_name: string;
  category: string | null;
}

export interface CandidateSkillResponse {
  id: string;
  skill_id: string;
  skill: SkillSummaryResponse;
  evidence_text: string | null;
  proficiency_estimate: string | null;
  evidence_status: string;
  source_resume_id: string | null;
}

export interface ResumeResponse {
  id: string;
  original_filename: string;
  storage_key: string;
  file_type: string;
  file_size: number;
  parse_status: string;
  uploaded_at: string;
}

export interface ResumeDetailResponse extends ResumeResponse {
  extracted_text: string | null;
  extracted_skills: CandidateSkillResponse[];
}

export interface ResumeListResponse extends PaginatedResponse<ResumeResponse> {}

export interface JobDescriptionCreateRequest {
  title: string;
  company_name?: string;
  raw_text: string;
  experience_requirement?: string;
}

export interface JobDescriptionUpdateRequest {
  title?: string;
  company_name?: string;
  raw_text?: string;
  experience_requirement?: string;
}

export interface SkillRequirementResponse {
  id: string;
  skill_id: string | null;
  skill_name: string;
  requirement_type: string;
  priority: string;
  evidence_text: string | null;
}

export interface JobDescriptionResponse {
  id: string;
  title: string;
  company_name: string | null;
  experience_requirement: string | null;
  created_at: string;
}

export interface JobDescriptionDetailResponse extends JobDescriptionResponse {
  raw_text: string;
  skill_requirements: SkillRequirementResponse[];
}

export interface JobDescriptionListResponse extends PaginatedResponse<JobDescriptionResponse> {}

export interface SkillGapItemResponse {
  skill_name: string;
  normalized_name: string;
  requirement_type: string;
  priority: string;
  evidence_text: string | null;
}

export interface SkillGapResponse {
  job_description_id: string;
  candidate_skill_count: number;
  required_count: number;
  preferred_count: number;
  matched_skills: SkillGapItemResponse[];
  missing_required_skills: SkillGapItemResponse[];
  missing_preferred_skills: SkillGapItemResponse[];
  match_percentage: number;
  method: string;
}

export interface InterviewStartRequest {
  resume_id?: string;
  job_description_id?: string;
  title?: string;
  category: string;
  difficulty?: string;
  max_questions?: number;
}

export interface InterviewQuestionResponse {
  id: string;
  session_id: string;
  sequence_number: number;
  question_text: string;
  topic: string;
  skill_id: string | null;
  difficulty: string;
  question_type: string;
  is_follow_up: boolean;
  parent_question_id: string | null;
}

export interface InterviewAnswerResponse {
  id: string;
  session_id: string;
  question_id: string;
  answer_text: string;
  submitted_at: string;
}

export interface InterviewAnswerSubmitRequest {
  question_id?: string;
  answer_text: string;
}

export interface EvaluationResponse {
  id: string;
  answer_id: string;
  correctness_score: number;
  conceptual_understanding_score: number;
  completeness_score: number;
  depth_score: number;
  communication_score: number;
  overall_score: number;
  strengths: unknown[];
  missing_concepts: unknown[];
  incorrect_statements: unknown[];
  evidence: unknown[];
  ideal_answer: string | null;
  follow_up_recommended: boolean;
  model_name: string;
  created_at: string;
}

export interface InterviewAnswerProgressionResponse {
  answer: InterviewAnswerResponse;
  evaluation: EvaluationResponse;
  action: string;
  decision_reason: string;
  interview_status: string;
  next_question: InterviewQuestionResponse | null;
  report: InterviewReportResponse | null;
}

export interface InterviewSessionResponse {
  id: string;
  resume_id: string | null;
  job_description_id: string | null;
  title: string;
  category: string;
  difficulty: string;
  status: string;
  current_question_index: number;
  max_questions: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface InterviewDetailResponse extends InterviewSessionResponse {
  questions_answered: number;
  current_question: InterviewQuestionResponse | null;
  questions: InterviewQuestionResponse[];
  answers: InterviewAnswerResponse[];
  has_report: boolean;
}

export interface InterviewListResponse extends PaginatedResponse<InterviewSessionResponse> {}

export interface InterviewReportResponse {
  id: string;
  session_id: string;
  overall_score: number;
  topic_performance: Record<string, unknown>;
  strengths: unknown[];
  weak_areas: unknown[];
  missed_concepts: unknown[];
  study_plan: unknown[];
  generated_at: string;
}

export interface KnowledgeDocumentCreateRequest {
  title: string;
  source?: string;
  document_type?: "resume" | "job_description" | "knowledge";
  raw_text?: string;
  source_resume_id?: string;
  source_job_description_id?: string;
  is_global?: boolean;
}

export interface KnowledgeDocumentResponse {
  id: string;
  user_id: string | null;
  document_type: string;
  title: string;
  source: string;
  status: string;
  is_global: boolean;
  created_at: string;
}

export interface KnowledgeDocumentDetailResponse extends KnowledgeDocumentResponse {
  chunk_count: number;
}

export interface KnowledgeDocumentListResponse extends PaginatedResponse<KnowledgeDocumentResponse> {}

export interface KnowledgeSearchRequest {
  query: string;
  top_k?: number;
  document_types?: string[];
  mode?: "semantic" | "keyword" | "hybrid";
}

export interface KnowledgeSearchResult {
  chunk_id: string;
  document_id: string;
  document_title: string;
  document_type: string;
  source: string;
  is_global: boolean;
  chunk_index: number;
  similarity: number | null;
  keyword_score: number | null;
  method: string;
  content: string;
  metadata: Record<string, unknown>;
}

export interface KnowledgeSearchResponse {
  query: string;
  results: KnowledgeSearchResult[];
  total: number;
  insufficient_context: boolean;
}

export interface KnowledgeReprocessResponse {
  id: string;
  status: string;
  message: string;
}

export interface UpdateCandidateProfileRequest {
  full_name?: string;
  experience_level?: string;
  professional_summary?: string;
}
