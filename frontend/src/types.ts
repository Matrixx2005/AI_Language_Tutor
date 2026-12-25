export interface Profile {
  user_id: string
  email: string
  display_name: string | null
  language_code: string
  current_level_code: string
  native_language_code: string
  learning_goal: string | null
  /** Mục tiêu số bài mỗi ngày (Tuần 6A; 1–50). */
  daily_goal?: number
  /** Giới hạn số thẻ từ vựng mới mỗi ngày (Tuần 10 C5; 1–20). */
  vocab_daily_new_limit?: number
  /** Bạn đồng hành (Tuần 11; chỉ hiển thị giao diện, không gửi LLM). */
  buddy_kind?: 'dino' | 'turtle' | 'bunny'
  buddy_color?: 'cam' | 'xanh_la' | 'xanh_duong' | 'hong' | 'tim' | 'vang'
  buddy_name?: string
  /** Nhóm tuổi tự chọn (Tuần 12; không hỏi ngày sinh). */
  age_group?: 'child' | 'teen' | 'adult'
  created_at: string
  updated_at: string
}

export interface ProfileUpdate {
  display_name?: string | null
  learning_goal?: string | null
  current_level_code?: string
  daily_goal?: number
  vocab_daily_new_limit?: number
  age_group?: 'child' | 'teen' | 'adult'
}

export interface LevelOption {
  code: string
  display_name: string
  display_name_vi: string
}

/** Cấu hình ngôn ngữ từ languages/<code>.yaml (qua GET /languages/{code}). */
export interface Language {
  language_code: string
  display_name: string
  display_name_vi: string
  levels: LevelOption[]
  /** Bảng phân loại lỗi và tiêu đề bài học (công khai, Tuần 7A). */
  error_types?: ErrorTypeInfo[]
  lessons?: LessonInfo[]
}

export interface ErrorTypeInfo {
  id: string
  name_vi: string
  description_vi: string
  topics: string[]
  example_wrong: string
  example_right: string
}

export interface LessonInfo { document_id: string; title: string; level: string }

// ---------- Chat (khớp backend/app/schemas/chat.py) ----------

export interface ChatSession {
  session_id: string
  language_code: string
  level_code: string | null
  retrieval_mode: string
  title: string | null
  created_at: string
  updated_at: string
}

export interface ChatMessage {
  message_id: string
  role: 'user' | 'assistant'
  content: string
  status: 'ok' | 'error'
  error_code: string | null
  truncated: boolean
  created_at: string
  /** Chế độ THỰC SỰ dùng cho câu trả lời (llm_only khi hạ cấp); null ở tin người dùng / dữ liệu cũ. */
  rag_mode?: UsedRagMode | null
  rag_fallback?: boolean
  /** Tài liệu không đủ tin cậy (RAG_MIN_CONFIDENCE) → trả lời không dựa vào bài học. */
  rag_low_confidence?: boolean
  invalid_citations?: number[]
  sources?: ChatSource[] | null
}

export type RagMode = 'llm_only' | 'dense' | 'hybrid'
/** Cách đã dùng thật cho một câu trả lời; 'jev' = Jev chọn bài học (không chọn tay được). */
export type UsedRagMode = RagMode | 'jev'
export type TutorMode = 'explain' | 'analyze_text' | 'vocab' | 'compare' | 'check_translation' | 'explain_attempt'

export interface SentenceErrorItem {
  wrong_span: string
  error_type: string
  correction: string
  explanation_vi: string
}

export interface SentenceAnalysis {
  sentence: string
  is_correct: boolean
  errors: SentenceErrorItem[]
  corrected_sentence: string | null
  note_vi: string
}

export interface CefrEstimate {
  level: 'A1' | 'A2' | 'B1' | 'B2' | 'unknown'
  confidence: 'low' | 'medium' | 'high'
  disclaimer_vi: string
}

export interface TextAnalysisResult {
  sentences: SentenceAnalysis[]
  strengths_vi: string[]
  cefr_estimate: CefrEstimate
  related_lesson_citations: number[]
  self_check_question: string
}

export interface VocabExampleItem {
  id: string
  en: string
  vi: string
  level: string
  source: string
  review_status: string
}

/** Tài liệu đã truy xuất (khớp SourceRead); `n` là số dùng trong trích dẫn [n]. */
export interface ChatSource {
  n: number
  document_id: string
  title: string
  level: string
  rank: number
  score: number
  text: string
  cited: boolean
}

/** GET /chat/quota. `limit`/`remaining` = null khi máy chủ tắt giới hạn ngày. */
export interface ChatQuota {
  used: number
  limit: number | null
  remaining: number | null
  resets_at: string
}

export interface RagConfig {
  default_mode: RagMode
  modes: RagMode[]
  top_k: number
  /** Chỉ bật khi demo (RAG_MODE_PICKER): hiện ô chọn chế độ; bình thường máy tự chọn. */
  show_picker?: boolean
}

export interface ChatTurn {
  user_message: ChatMessage
  assistant_message: ChatMessage
  has_citations: boolean
  pii_redacted?: boolean
  output_filtered?: boolean
  tutor_mode?: TutorMode
  analysis?: TextAnalysisResult | null
  analysis_unstructured?: boolean
  vocab_examples?: VocabExampleItem[] | null
  /** Từ vừa hỏi ở chế độ Từ vựng (để lưu lại). */
  vocab_word?: string | null
}

// ---------- Placement (khớp backend/app/schemas/placement.py) ----------

/** Câu hỏi khi đang làm bài: máy chủ KHÔNG gửi đáp án, giải thích, trình độ hay chủ đề. */
export interface PlacementQuestion {
  question_id: string
  position: number
  category: string
  prompt: string
  options: string[]
}

export interface PlacementGroup {
  level_code: string
  category: string
  correct: number
  total: number
  percent: number
  weak: boolean
}

/** Chỉ có SAU khi nộp bài. */
export interface PlacementReviewItem {
  question_id: string
  prompt: string
  options: string[]
  selected: string | null
  correct_answer: string
  is_correct: boolean
  explanation: string | null
}

export interface PlacementOutcome {
  score: number
  max_score: number
  percent: number
  suggested_level_code: string
  suggested_level_name_vi: string
  groups: PlacementGroup[]
  weak_groups: PlacementGroup[]
  missed_topics: string[]
  review: PlacementReviewItem[]
  applied_at: string | null
  disclaimer: string
}

export interface PlacementAttempt {
  attempt_id: string
  status: 'in_progress' | 'completed'
  language_code: string
  started_at: string
  completed_at: string | null
  questions: PlacementQuestion[] | null
  result: PlacementOutcome | null
}

export interface PlacementAttemptSummary {
  attempt_id: string
  status: 'in_progress' | 'completed'
  language_code: string
  started_at: string
  completed_at: string | null
  suggested_level_code: string | null
  score: number | null
  max_score: number | null
  applied_at: string | null
}

export interface ApiError {
  code: string
  message: string
  /** Lỗi kiểm tra dữ liệu: {field, type, message}; lỗi chấm bài AI: [{attempt_id}] (bài làm vẫn được lưu). */
  details?: Array<Record<string, string>>
}

// ---------- Bài tập, ôn tập, tiến bộ (khớp backend/app/schemas/exercise.py, services/learning.py) ----------

export type ExerciseType =
  | 'mcq'
  | 'cloze'
  | 'error_correction'
  | 'reorder'
  | 'translate_vi_en'
  | 'true_false'
  | 'match_pairs'
  | 'listen_choose'
  | 'word_order_kids'
  | 'fix_the_sentence'
export type ReasonCode = 'review_due' | 'weak_topic' | 'new_topic' | 'practice'

/** Đề bài: KHÔNG có đáp án. Trường có mặt tùy dạng bài. */
export interface ExercisePrompt {
  question?: string
  options?: string[]
  sentence?: string
  tokens?: string[]
  source_vi?: string
  [key: string]: unknown
}

export interface Exercise {
  exercise_id: string
  language_code: string
  level_code: string
  exercise_type: ExerciseType
  document_id: string
  topic: string
  prompt: ExercisePrompt
  review_status: string
  reason?: { code: string; message: string } | null
}

export interface Solution {
  correct_answers: string[]
  explanation: string
  source: Record<string, string>
}

export interface ReviewResult {
  box_before: number | null
  box: number
  due_at: string | null
  completed: boolean
  lapses: number
}

export interface Attempt {
  attempt_id: string
  exercise_id: string
  grading_status: string
  graded_by: string
  is_correct: boolean | null
  score: number | null
  feedback: { verdict?: string; feedback_vi?: string; errors?: Array<{ error_type?: string; span?: string; correction?: string }>; [key: string]: unknown }
  error_types: string[]
  answer: { text?: string }
  created_at: string
  /** CHỈ có khi grading_status = 'graded'. */
  solution?: Solution | null
  exercise_type?: ExerciseType | null
  document_id?: string | null
  prompt?: ExercisePrompt | null
  stars_earned?: number | null
  review?: ReviewResult | null
}

export interface ReviewSummary {
  due_today: number
  due_tomorrow: number
  active: number
  completed: number
  daily_cap: number
  due_by_topic: Record<string, number>
  /** Số thẻ lỗi ở từng hộp Leitner và khoảng ngày của hộp (máy chủ cũ có thể chưa gửi). */
  box_counts?: number[]
  box_intervals_days?: number[]
}

export interface LevelSuggestion { from_level: string; to_level: string; strong_topics: number; attempts: number; status: string }

export interface Dashboard {
  streak_days: number
  daily_goal: number
  done_today: number
  goal_progress: number | null
  activity_14d: { date: string; attempts: number; correct: number }[]
  accuracy_by_topic: Record<string, number | null>
  accuracy_by_type: Record<string, number | null>
  first_attempts: number
  total_attempts: number
  stars: number
  mastery: MasteryItem[]
  top_errors: { error_type: string; name_vi: string; count: number }[]
  review: ReviewSummary
  level_suggestion: LevelSuggestion | null
  recent_attempts: { attempt_id: string; exercise_type: string; document_id: string; grading_status: string; is_correct: boolean | null; created_at: string }[]
}

/** Tuần 15 (C3): attempts/mastery_confidence/getting_familiar do máy chủ tính (máy chủ cũ có thể chưa gửi). */
export interface MasteryItem {
  document_id: string
  title: string
  level: string
  mastery: number
  attempts?: number
  mastery_confidence?: number
  getting_familiar?: boolean
}

export interface ErrorSummary {
  attempts: number
  graded: number
  correct: number
  top_error_types: { error_type: string; count: number }[]
  accuracy_by_topic: Record<string, number | null>
  accuracy_by_type: Record<string, number | null>
  needs_practice: { document_id: string; errors: number; wrong: number; attempts: number; error_rate: number | null }[]
}

// ---------- Tuần 10: Từ vựng, Chép chính tả, Bài hôm nay, Gói bài ngắn ----------

export interface VocabExample {
  id: string
  en: string
  vi: string
  source: string
  review_status: string
}

export interface VocabCard {
  word: string
  ngsl_rank: number
  level: string
  level_note: string
  pos: string
  meaning_vi: string
  common_mistake_vi: string
  examples: VocabExample[]
  review_status: string
  box: number
  due_at: string | null
  lapses: number
}

export interface VocabSummary {
  total_started: number
  mastered: number
  due_today: number
  daily_new_limit: number
  /** Số từ mới đã bắt đầu hôm nay (đủ daily_new_limit thì hôm nay không còn thẻ mới). */
  new_today?: number
}

/** Một bộ từ trên trang Từ vựng (tiến độ dùng chung giữa các bộ). */
export interface VocabSetSummary {
  id: string
  title_vi: string
  kind: 'topic' | 'common' | 'kids' | 'mine'
  icon: string
  level: string
  total: number
  started: number
  mastered: number
  /** Mức thuộc 0–100: mỗi hộp ôn được 20%. */
  percent: number
}

export interface VocabHome {
  summary: VocabSummary
  /** Trong số từ đến hạn: từ mới học hôm qua hoặc vừa quên. */
  recent_due: number
  hard: number
  sets: VocabSetSummary[]
}

export interface VocabWordRow {
  word: string
  pos: string
  level: string
  meaning_vi: string
  common_mistake_vi: string
  example: { en: string; vi: string; source: string } | null
  status: 'new' | 'learning' | 'mastered'
  hard: boolean
  own: boolean
  box: number
  due_at: string | null
  due_today: boolean
  lapses: number
}

export interface VocabSetDetail extends VocabSetSummary { words: VocabWordRow[] }

export type VocabQuizKind = 'due' | 'check' | 'set' | 'hard'

export interface VocabQuestion {
  id: string
  type: 'match' | 'en_vi' | 'vi_en' | 'cloze' | 'cloze_choice' | 'type' | 'listen_type' | 'listen_choose'
  text?: string
  sentence?: string
  sentence_vi?: string
  hint?: string
  speak?: string
  options?: { id: string; text: string }[]
  pairs?: { word: string; meaning_vi: string }[]
}

export interface VocabQuiz { quiz_id: string; kind: VocabQuizKind; questions: VocabQuestion[] }

export interface VocabAnswerResult {
  status: 'correct' | 'near' | 'wrong'
  /** false = gõ sai một lỗi nhỏ, được gõ lại một lần. */
  final: boolean
  /** true = lần trả lời này đã đổi lịch ôn của từ. */
  counted: boolean
  answer?: string
  answer_id?: string | null
  word?: VocabWordRow | null
}

export interface DictationItem {
  pair_id: string
  level: string
  vi_hint: string
  speak_text: string
  word_count: number
  source: string
  review_status: string
  client_note: string
}

export interface DictationDiffToken {
  status: 'ok' | 'wrong' | 'missing' | 'extra'
  expected: string | null
  actual: string | null
}

export interface DictationResult {
  attempt_id: string
  pair_id: string
  expected_text: string
  vi_translation: string
  source: string
  score: number
  is_correct: boolean
  diff: DictationDiffToken[]
  error_types: string[]
}

export interface DailyPlanStep {
  step_id: string
  kind: 'review' | 'dictation' | 'vocab' | 'exercise'
  ref_id: string
  title: string
  estimated_minutes: number
  target_path: string
  completed: boolean
}

export interface DailyPlan {
  plan_date: string
  completed_today: boolean
  actual_actions_today: number
  steps: DailyPlanStep[]
  estimated_minutes: number
  min_steps_to_complete: number
  completed_steps: number
  total_steps: number
}

export interface StoryPackSummary {
  id: string
  level: string
  title: string
  word_count: number
  new_words_count: number
  review_status: string
  label: string
}

export interface StoryPackDetail {
  id: string
  level: string
  title: string
  sentences: { en: string; vi: string }[]
  new_words: { word: string; meaning_vi: string }[]
  quizzes: { id: string; question: string; options: string[] }[]
  review_status: string
  label: string
}

export interface StoryQuizResult {
  attempt_id: string
  pack_id: string
  score: number
  correct_count: number
  total_questions: number
  results: {
    question_id: string
    is_correct: boolean
    selected: string | null
    correct_answer: string
    explanation_vi: string
    suggested_error_type: string | null
  }[]
}

// ---------- Tuần 12: Gợi ý học, thẻ học nhanh, bộ luyện tập & gia sư ----------

export interface LessonRecommendationItem {
  lesson_id: string
  title: string
  level: string
  reason_code: 'review_due' | 'weak_topic' | 'next_unlocked'
  reason_vi: string
  mastery: number
  due_count: number
}

export interface LessonRecommendationsResponse {
  level: string
  recommendations: LessonRecommendationItem[]
  lesson_statuses: Record<string, 'mastered' | 'unlocked' | 'locked'>
}

export interface QuickLessonCard {
  lesson_id: string
  level: string
  title: string
  explanation_vi: string
  examples: { en: string; vi: string }[]
  memory_tip_vi: string
  estimated_minutes: number
}

export interface PracticeSetResponse {
  target_error_type: string | null
  target_lesson_id: string | null
  requested: number
  total: number
  notice_vi: string | null
  exercises: {
    exercise_id: string
    language_code: string
    level_code: string
    document_id: string
    exercise_type: string
    error_type: string
    prompt: ExercisePrompt
  }[]
}

export interface QuickReplyItem {
  id: string
  label_vi: string
  action: string
}

export interface NotUnderstoodResponse {
  tier: number
  next_tier: number | null
  fallback_used: boolean
  source: string
  message_vi: string
  examples: { en: string; vi: string }[]
  lesson_card: QuickLessonCard | null
}

export interface RetryAttemptResponse {
  attempt_id: string
  exercise_id: string
  document_id?: string
  topic?: string
  attempt_index: number
  max_retries?: number
  retries_left?: number
  is_correct: boolean
  score: number
  is_final: boolean
  can_retry: boolean
  hint_level: number
  hint_vi: string
  explain_vi: string
  error_type: string | null
  lesson_card_path: string
  solution: Solution | null
}

export interface KidsTopicItem {
  id: string
  slug: string
  title_vi: string
  title_en: string
  level: string
  words: { word: string; meaning_vi: string; example_en: string; icon_key?: string }[]
}

// ---------- Tuần 13 – Lượt 2: Báo cáo điểm cần luyện, Thư tuần, Bài học nhỏ (sau đăng ký) ----------

export interface WeaknessItem {
  error_code: string
  name_vi: string
  group_id: string
  group_name_vi: string
  label_tag: string
  status_vi: string
  reason_vi: string
  count_14d: number
  related_mastery: number | null
  progress_percent: number
  related_lesson_ids: string[]
  primary_lesson_id: string | null
  practice_path: string
  minilesson_path: string
}

export interface RadarAxisItem {
  group_id: string
  group_name_vi: string
  label_tag: string
  score: number | null
  covered_lessons: number
  total_lessons: number
}

export interface WeaknessReportResponse {
  age_group: 'child' | 'teen' | 'adult'
  level_code: string
  is_empty: boolean
  empty_message_vi: string | null
  taxonomy_note: string
  weaknesses: WeaknessItem[]
  strengths: { document_id: string; title: string; mastery: number; reason_vi: string }[]
  trend_14d: {
    status: 'improving' | 'steady' | 'needs_attention' | 'insufficient_data'
    label_vi: string
    recent_14d_events: number
    previous_14d_events: number
  }
  radar_axes: RadarAxisItem[]
}

export interface WeeklyLetterResponse {
  buddy_kind: 'dino' | 'turtle' | 'bunny'
  buddy_name: string
  age_group: 'child' | 'teen' | 'adult'
  iso_year: number
  iso_week: number
  iso_week_key: string
  local_date: string
  template_index: number
  has_activity: boolean
  active_days_7d: number
  total_exercises_7d: number
  trend_status: string
  trend_label_vi: string
  title_vi: string
  body_vi: string
  word_count: number
  next_label_vi: string
  next_path: string
}

export interface ErrorMiniLessonResponse {
  error_code: string
  title_vi: string
  group_id: string
  group_name_vi: string
  label_tag: string
  taxonomy_note: string
  age_group: 'child' | 'teen' | 'adult'
  rule_vi: string
  lesson_card: {
    lesson_id: string
    title: string
    level: string
    explanation: string
  } | null
  tip_vi: string
  examples: { wrong: string; right: string; label_tag: string }[]
  practice_path: string
}

// ---------- Đề luyện ----------

export interface ExamPaper {
  paper_id: string
  title: string
  level_code: string
  source: string
  duration_minutes: number | null
  question_count: number
  best_score: number | null
  times_done: number
  in_progress_attempt_id: string | null
  /** Lượt đang dở: làm cả đề hay làm lại các câu chưa đúng. */
  in_progress_kind?: ExamAttemptKind | null
  /** Lượt đang dở là thi thử có giờ: mốc phải nộp. */
  in_progress_deadline_at?: string | null
}

/** full = cả đề; review = chỉ làm lại các câu chưa đúng của một lần trước (không tính giờ, không tính điểm cao nhất). */
export type ExamAttemptKind = 'full' | 'review'

export interface ExamQuestion {
  question_id: string
  position: number
  question_type: 'mcq' | 'fill'
  prompt: string
  options: string[]
}

export interface ExamResult {
  score: number
  max_score: number
  percent: number
  /** lesson_id: bài học cùng tên trong app (mở /lesson?topic=lesson_id), null khi chủ đề không khớp bài nào. */
  review_topics: { topic: string; correct: number; total: number; percent: number; lesson_id?: string | null; lesson_name?: string | null }[]
  review: {
    question_id: string
    position: number
    prompt: string
    options: string[]
    answer: string | null
    correct_answers: string[]
    is_correct: boolean
    explanation: string
    topic: string
  }[]
}

export interface ExamAttempt {
  attempt_id: string
  paper_id: string
  title: string
  level_code: string
  duration_minutes: number | null
  status: 'in_progress' | 'completed'
  kind: ExamAttemptKind
  started_at: string
  completed_at: string | null
  /** Thi thử có giờ: mốc phải nộp; null = luyện tự do. */
  deadline_at: string | null
  /** Giờ máy chủ lúc trả lời, để bù chênh lệch đồng hồ khi đếm ngược. */
  server_now: string
  can_retry: boolean
  /** Bài được nộp lúc hết giờ. */
  time_up: boolean
  /** Từ lúc bắt đầu đến lúc nộp; null khi bỏ dở quá lâu nên không đo được. */
  elapsed_seconds: number | null
  /** Lần làm cả đề gần nhất trước lượt này. */
  previous: { score: number; max_score: number; completed_at: string } | null
  questions: ExamQuestion[] | null
  answers: Record<string, string>
  result: ExamResult | null
}

export interface ExamHistoryItem {
  attempt_id: string
  paper_id: string
  title: string
  level_code: string
  kind: ExamAttemptKind
  score: number
  max_score: number
  completed_at: string
}
