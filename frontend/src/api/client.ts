import { extractInviteRequired, healthUrlFromApiBase, readCookie } from '../lib/auth'
import { parseRetryAfter } from '../lib/time'
import type {
  ApiError,
  Attempt,
  Dashboard,
  ErrorSummary,
  Exercise,
  ReviewSummary,
  ChatMessage,
  ChatSession,
  ChatTurn,
  Language,
  PlacementAttempt,
  PlacementAttemptSummary,
  Profile,
  ProfileUpdate,
  RagConfig,
  RagMode,
} from '../types'
import { tr, UI_LANGUAGE_HEADER, uiLanguage } from '../i18n.ts'

const CSRF_COOKIE_NAME = 'alt_csrf'
const CSRF_HEADER_NAME = 'X-CSRF-Token'
const MUTATING_METHODS = new Set(['POST', 'PATCH', 'PUT', 'DELETE'])
// Tuần 8 (A4): mặc định đường dẫn tương đối /api/v1 để hoạt động cùng nguồn qua Vite proxy (dev) và Vercel rewrite → tunnel.
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')

export class ApiRequestError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code: string,
    public readonly details?: ApiError['details'],
    /** Giây cần chờ từ header Retry-After (429); undefined nếu máy chủ không gửi. */
    public readonly retryAfterSeconds?: number,
  ) {
    super(message)
    this.name = 'ApiRequestError'
  }
}

/**
 * Lớp duy nhất giao tiếp với backend (Tuần 8 A4):
 * - Dùng cookie HttpOnly (`credentials: 'include'`) + header CSRF (`X-CSRF-Token` đọc từ cookie `alt_csrf`).
 * - KHÔNG lưu token hay mật khẩu ở localStorage hoặc sessionStorage.
 */
class ApiClient {
  private authenticated = false

  get hasToken() {
    if (this.authenticated) return true
    if (typeof document !== 'undefined' && readCookie(document.cookie, CSRF_COOKIE_NAME)) return true
    return false
  }

  markAuthenticated() {
    this.authenticated = true
  }

  clearToken() {
    this.authenticated = false
    // Xóa cookie đánh dấu alt_csrf phía trình duyệt để tránh vòng lặp chuyển hướng 401 khi alt_session đã hết hạn.
    if (typeof document !== 'undefined') {
      document.cookie = `${CSRF_COOKIE_NAME}=; Max-Age=0; path=/; SameSite=Lax`
    }
  }

  async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers)
    headers.set('Accept', 'application/json')
    headers.set(UI_LANGUAGE_HEADER, uiLanguage)
    if (init.body) headers.set('Content-Type', 'application/json')
    const method = (init.method || 'GET').toUpperCase()
    if (MUTATING_METHODS.has(method) && typeof document !== 'undefined') {
      const csrf = readCookie(document.cookie, CSRF_COOKIE_NAME)
      if (csrf) headers.set(CSRF_HEADER_NAME, csrf)
    }

    let response: Response
    try {
      response = await fetch(`${API_BASE_URL}${path}`, { ...init, credentials: 'include', headers })
    } catch {
      throw new ApiRequestError(tr('Không thể kết nối máy chủ. Vui lòng thử lại.'), 0, 'network_error')
    }

    if (response.status === 401) {
      this.clearToken()
      if (window.location.pathname !== '/login' && window.location.pathname !== '/register') window.location.assign('/login')
    }

    if (!response.ok) {
      const payload = (await response.json().catch(() => null)) as { error?: ApiError } | null
      const error = payload?.error
      throw new ApiRequestError(
        error?.message || tr('Yêu cầu chưa thành công. Vui lòng thử lại.'),
        response.status,
        error?.code || 'http_error',
        error?.details,
        parseRetryAfter(response.headers.get('Retry-After')),
      )
    }

    if (response.status === 204) return undefined as T
    return (await response.json()) as T
  }

  register(data: { email: string; password: string; age_group: 'adult' | 'child'; display_name?: string; invite_code?: string }) {
    return this.request<Profile>('/auth/register', { method: 'POST', body: JSON.stringify(data) })
  }

  /** Kiểm tra /health (không cần đăng nhập) để phát hiện máy chủ demo đang tắt. */
  async checkHealth(): Promise<boolean> {
    try {
      const response = await fetch(healthUrlFromApiBase(API_BASE_URL), { headers: { Accept: 'application/json' } })
      return response.ok
    } catch {
      return false
    }
  }

  /** Đọc cờ chế độ mã mời từ cấu hình công khai (/system/status); mặc định tắt nếu máy chủ chưa có cờ. */
  async getPublicAuthConfig(): Promise<{ serverOnline: boolean; inviteRequired: boolean }> {
    const healthy = await this.checkHealth()
    if (!healthy) return { serverOnline: false, inviteRequired: false }
    try {
      const response = await fetch(`${API_BASE_URL}/system/status`, { headers: { Accept: 'application/json' } })
      if (!response.ok) return { serverOnline: true, inviteRequired: false }
      const payload = (await response.json().catch(() => null)) as unknown
      return { serverOnline: true, inviteRequired: extractInviteRequired(payload) }
    } catch {
      return { serverOnline: true, inviteRequired: false }
    }
  }

  async login(data: { email: string; password: string }) {
    const result = await this.request<{ access_token: string; token_type: string; expires_in: number }>(
      '/auth/login', { method: 'POST', body: JSON.stringify(data) },
    )
    this.markAuthenticated()
    return result
  }

  async logout() {
    try {
      await this.request<void>('/auth/logout', { method: 'POST' })
    } catch {
      // Vẫn xóa trạng thái phiên phía trình duyệt kể cả khi mạng lỗi.
    } finally {
      this.clearToken()
    }
  }

  exportAccount() {
    return this.request<Record<string, unknown>>('/account/export')
  }

  getMyProfile() {
    return this.request<Profile>('/profile/me')
  }

  updateMyProfile(data: ProfileUpdate) {
    return this.request<Profile>('/profile/me', { method: 'PATCH', body: JSON.stringify(data) })
  }

  getMe() {
    return this.request<Profile>('/me')
  }

  updateBuddy(data: {
    buddy_kind: 'dino' | 'turtle' | 'bunny'
    buddy_color: 'cam' | 'xanh_la' | 'xanh_duong' | 'hong' | 'tim' | 'vang'
    buddy_name?: string
  }) {
    return this.request<Profile>('/me/buddy', { method: 'PATCH', body: JSON.stringify(data) })
  }

  /** Danh sách trình độ hợp lệ; không hardcode A1/A2/B1 ở frontend. */
  getLanguage(languageCode: string) {
    return this.request<Language>(`/languages/${encodeURIComponent(languageCode)}`)
  }

  // ---------- Chat ----------

  listChatSessions() {
    return this.request<ChatSession[]>('/chat/sessions')
  }

  createChatSession() {
    return this.request<ChatSession>('/chat/sessions', { method: 'POST' })
  }

  listChatMessages(sessionId: string) {
    return this.request<ChatMessage[]>(`/chat/sessions/${encodeURIComponent(sessionId)}/messages`)
  }

  /** `ragMode` bỏ trống = chế độ mặc định của máy chủ (RAG_MODE). */
  /** `attemptId`: hỏi gia sư về một bài làm ĐÃ CHẤM của chính mình (máy chủ kiểm tra quyền sở hữu). */
  /** `tutorMode`: Tuần 9 A1 — chế độ gia sư (mặc định 'explain' = hành vi cũ). */
  sendChatMessage(sessionId: string, content: string, ragMode?: RagMode, attemptId?: string, tutorMode?: string) {
    const body: Record<string, string> = { content }
    if (ragMode) body.rag_mode = ragMode
    if (attemptId) body.attempt_id = attemptId
    if (tutorMode && tutorMode !== 'explain') body.tutor_mode = tutorMode
    return this.request<ChatTurn>(`/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
      method: 'POST', body: JSON.stringify(body),
    })
  }

  /** Tuần 9 (A5): người học CHỦ ĐỘNG bấm lưu một lỗi từ phân tích chat vào sổ lỗi (`source='chat_analysis'`). */
  saveAnalysisError(data: { error_type: string; document_id?: string | null }) {
    return this.request<{ event_id: string; error_type: string; source: string }>('/errors/from-analysis', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  getRagConfig() {
    return this.request<RagConfig>('/chat/rag-config')
  }

  // ---------- Placement ----------

  /** Bắt đầu, hoặc nhận lại lượt đang làm. Câu hỏi KHÔNG kèm đáp án. */
  startPlacement() {
    return this.request<PlacementAttempt>('/placement/attempts', { method: 'POST' })
  }

  listPlacementAttempts() {
    return this.request<PlacementAttemptSummary[]>('/placement/attempts')
  }

  getPlacementAttempt(attemptId: string) {
    return this.request<PlacementAttempt>(`/placement/attempts/${encodeURIComponent(attemptId)}`)
  }

  /** Câu bỏ trống không cần gửi (máy chủ tính là sai). */
  submitPlacement(attemptId: string, answers: Record<string, string>) {
    return this.request<PlacementAttempt>(`/placement/attempts/${encodeURIComponent(attemptId)}/submit`, {
      method: 'POST', body: JSON.stringify({ answers }),
    })
  }

  applyPlacement(attemptId: string) {
    return this.request<Profile>(`/placement/attempts/${encodeURIComponent(attemptId)}/apply`, { method: 'POST' })
  }

  // ---------- Bài tập, ôn tập, tiến bộ (Tuần 7A) ----------

  /** Bài tiếp theo (không kèm đáp án) + lý do đề xuất. */
  nextExercise(filter: { topic?: string | null; type?: string | null; exclude?: string[] } = {}) {
    const params = new URLSearchParams()
    if (filter.topic) params.set('topic', filter.topic)
    if (filter.type) params.set('type', filter.type)
    // Tuần 14: bài đã làm trong lượt /lesson — máy chủ không chọn lại.
    for (const id of filter.exclude ?? []) params.append('exclude', id)
    const query = params.toString()
    return this.request<Exercise>(`/exercises/next${query ? `?${query}` : ''}`)
  }

  /** Đúng một bài (mở từ bước "Bài hôm nay"); máy chủ chỉ trả bài được phép hiện, không kèm đáp án. */
  getExercise(exerciseId: string) {
    return this.request<Exercise>(`/exercises/${encodeURIComponent(exerciseId)}`)
  }

  submitAttempt(exerciseId: string, text: string) {
    return this.request<Attempt>(`/exercises/${encodeURIComponent(exerciseId)}/attempts`, {
      method: 'POST', body: JSON.stringify({ answer: { text } }),
    })
  }

  /** Chấm lại bài pending; idempotent (đã chấm thì trả nguyên kết quả, không tốn lượt). */
  regradeAttempt(attemptId: string) {
    return this.request<Attempt>(`/exercises/attempts/${encodeURIComponent(attemptId)}/regrade`, { method: 'POST' })
  }

  exerciseHistory() {
    return this.request<Attempt[]>('/exercises/history')
  }

  reviewDue() {
    return this.request<Exercise[]>('/review/due')
  }

  reviewSummary() {
    return this.request<ReviewSummary>('/review/summary')
  }

  dashboard() {
    return this.request<Dashboard>('/dashboard')
  }

  errorSummary() {
    return this.request<ErrorSummary>('/errors/summary')
  }

  /** Tuần 7B: phản hồi 👍/👎 cho câu trả lời gia sư hoặc bài làm của chính mình (gửi lại = cập nhật). */
  sendFeedback(data: { target_type: 'chat_message' | 'exercise_attempt'; target_id: string; rating: 'up' | 'down'; comment: string | null }) {
    return this.request<{ feedback_id: string }>('/feedback', { method: 'POST', body: JSON.stringify(data) })
  }

  /** Người học XÁC NHẬN đề xuất lên cấp (máy chủ chỉ cho khi đủ điều kiện). */
  levelUp() {
    return this.request<{ current_level_code: string }>('/learning/level-up', { method: 'POST' })
  }

  /** Tuần 8: xóa vĩnh viễn tài khoản và toàn bộ dữ liệu học tập (xác nhận bằng mật khẩu; sai → 403). */
  deleteAccount(password: string) {
    return this.request<void>('/account/delete', { method: 'POST', body: JSON.stringify({ password }) })
  }

  // ---------- Tuần 10: Từ vựng, Chép chính tả, Bài hôm nay, Gói bài ngắn ----------

  vocabNew(limit?: number, setId?: string) {
    const query = new URLSearchParams()
    if (limit) query.set('limit', String(limit))
    if (setId) query.set('set_id', setId)
    return this.request<import('../types').VocabCard[]>(`/vocab/new${query.size ? `?${query}` : ''}`)
  }

  vocabReview(data: { word: string; remembered: boolean; near?: boolean; submission_key?: string }) {
    return this.request<{ word: string; box: number; due_at: string | null; idempotent_replay: boolean }>('/vocab/review', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  /** Thẻ từ vựng đến hạn hôm nay (máy chủ cho tối đa 50 thẻ mỗi lượt). */
  vocabDue(limit = 50) {
    return this.request<import('../types').VocabCard[]>(`/vocab/due?limit=${limit}`)
  }

  vocabSummary() {
    return this.request<import('../types').VocabSummary>('/vocab/summary')
  }

  vocabHome() {
    return this.request<import('../types').VocabHome>('/vocab/home')
  }

  vocabSet(setId: string) {
    return this.request<import('../types').VocabSetDetail>(`/vocab/sets/${encodeURIComponent(setId)}`)
  }

  vocabWords() {
    return this.request<import('../types').VocabWordRow[]>('/vocab/words')
  }

  vocabAddWord(data: { word: string; meaning_vi?: string; example_en?: string }) {
    return this.request<import('../types').VocabWordRow>('/vocab/words', { method: 'POST', body: JSON.stringify(data) })
  }

  vocabRemoveWord(word: string) {
    return this.request<void>(`/vocab/words/${encodeURIComponent(word)}`, { method: 'DELETE' })
  }

  vocabStartQuiz(data: { kind: import('../types').VocabQuizKind; set_id?: string; words?: string[] }) {
    return this.request<import('../types').VocabQuiz>('/vocab/quiz', { method: 'POST', body: JSON.stringify(data) })
  }

  vocabAnswer(quizId: string, questionId: string, answer: string) {
    return this.request<import('../types').VocabAnswerResult>(`/vocab/quiz/${encodeURIComponent(quizId)}/answer`, {
      method: 'POST', body: JSON.stringify({ question_id: questionId, answer }),
    })
  }

  dictationNext(level?: string) {
    return this.request<import('../types').DictationItem>(`/dictation/next${level ? `?level=${encodeURIComponent(level)}` : ''}`)
  }

  dictationSubmit(data: { pair_id: string; user_text: string; listen_count: number }) {
    return this.request<import('../types').DictationResult>('/dictation/submit', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  dictationFlag(data: { pair_id: string; reason?: string }) {
    return this.request<{ pair_id: string; hidden_for_you: boolean; hidden_globally: boolean }>('/dictation/flag', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  todayPlan() {
    return this.request<import('../types').DailyPlan>('/today')
  }

  todayComplete() {
    return this.request<{ plan_date: string; completed: boolean; already_completed: boolean }>('/today/complete', {
      method: 'POST',
    })
  }

  listPacks(level?: string) {
    return this.request<import('../types').StoryPackSummary[]>(`/packs${level ? `?level=${encodeURIComponent(level)}` : ''}`)
  }

  getPack(packId: string) {
    return this.request<import('../types').StoryPackDetail>(`/packs/${encodeURIComponent(packId)}`)
  }

  submitPackQuiz(packId: string, answers: Record<string, string>) {
    return this.request<import('../types').StoryQuizResult>(`/packs/${encodeURIComponent(packId)}/quiz`, {
      method: 'POST',
      body: JSON.stringify({ answers }),
    })
  }

  // ---------- Tuần 12: Gợi ý học, thẻ học nhanh, bộ luyện tập & gia sư ----------

  learnRecommendations() {
    return this.request<import('../types').LessonRecommendationsResponse>('/learn/recommendations')
  }

  getLessonCard(lessonId: string) {
    return this.request<import('../types').QuickLessonCard>(`/lessons/${encodeURIComponent(lessonId)}/card`)
  }

  createPracticeSet(data: {
    target_error_type?: string | null
    target_lesson_id?: string | null
    missed_exercise_type?: string | null
    size?: number
  }) {
    return this.request<import('../types').PracticeSetResponse>('/practice/sets', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  // ---- Tuần 13 (sau đăng ký): Giáo viên ảo + Báo cáo điểm cần luyện + Thư tuần ----
  async getFeatures(): Promise<{ teacher: boolean; weakness_report?: boolean; weekly_letter?: boolean }> {
    try {
      const response = await fetch(`${API_BASE_URL}/system/status`, { headers: { Accept: 'application/json' } })
      if (!response.ok) return { teacher: false, weakness_report: false, weekly_letter: false }
      const data = (await response.json()) as {
        features?: { teacher?: boolean; weakness_report?: boolean; weekly_letter?: boolean }
      }
      return {
        teacher: data.features?.teacher === true,
        weakness_report: data.features?.weakness_report === true,
        weekly_letter: data.features?.weekly_letter === true,
      }
    } catch {
      return { teacher: false, weakness_report: false, weekly_letter: false }
    }
  }

  weaknessReport() {
    return this.request<import('../types').WeaknessReportResponse>('/learn/weakness-report')
  }

  weeklyLetter() {
    return this.request<import('../types').WeeklyLetterResponse>('/learn/weekly-letter')
  }

  errorMiniLesson(errorCode: string) {
    return this.request<import('../types').ErrorMiniLessonResponse>(
      `/learn/error-minilesson?error=${encodeURIComponent(errorCode)}`,
    )
  }

  teacherScenarios() {
    return this.request<import('../lib/teacher').TeacherScenarioList>('/teacher/scenarios')
  }

  createTeacherSession(scenarioId: string) {
    return this.request<import('../lib/teacher').TeacherSessionState>('/teacher/sessions', {
      method: 'POST',
      body: JSON.stringify({ scenario_id: scenarioId }),
    })
  }

  sendTeacherTurn(sessionId: string, content: string) {
    return this.request<import('../lib/teacher').TeacherTurnResult>(`/teacher/sessions/${encodeURIComponent(sessionId)}/turn`, {
      method: 'POST',
      body: JSON.stringify({ content }),
    })
  }

  endTeacherSession(sessionId: string) {
    return this.request<import('../lib/teacher').TeacherSessionState>(`/teacher/sessions/${encodeURIComponent(sessionId)}/end`, {
      method: 'POST',
    })
  }

  chatQuota() {
    return this.request<import('../types').ChatQuota>('/chat/quota')
  }

  chatQuickReplies(tutorMode: string = 'free_chat') {
    return this.request<{ tutor_mode: string; quick_replies: import('../types').QuickReplyItem[] }>(
      `/chat/quick-replies?tutor_mode=${encodeURIComponent(tutorMode)}`,
    )
  }

  chatNotUnderstood(data: { tier: number; lesson_id?: string | null; error_type?: string | null }) {
    return this.request<import('../types').NotUnderstoodResponse>('/chat/not-understood', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  submitRetryAttempt(exerciseId: string, answer: Record<string, unknown>, attemptIndex: number) {
    return this.request<import('../types').RetryAttemptResponse>(
      `/exercises/${encodeURIComponent(exerciseId)}/retry-attempt`,
      {
        method: 'POST',
        body: JSON.stringify({ answer, attempt_index: attemptIndex }),
      },
    )
  }

  listKidsTopics() {
    return this.request<{ items: import('../types').KidsTopicItem[] }>('/kids-topics')
  }

  // ---------- Đề luyện ----------

  listExams() {
    return this.request<import('../types').ExamPaper[]>('/exams/papers')
  }

  /** Bắt đầu làm đề (`timed`: thi thử có giờ); đang có bài dở thì máy chủ trả lại đúng bài đó. */
  startExam(paperId: string, timed = false) {
    return this.request<import('../types').ExamAttempt>(`/exams/papers/${encodeURIComponent(paperId)}/attempts${timed ? '?timed=true' : ''}`, { method: 'POST' })
  }

  /** Lượt mới chỉ gồm các câu chưa đúng của lượt đã nộp. */
  retryIncorrectExam(attemptId: string) {
    return this.request<import('../types').ExamAttempt>(`/exams/attempts/${encodeURIComponent(attemptId)}/retry-incorrect`, { method: 'POST' })
  }

  getExamAttempt(attemptId: string) {
    return this.request<import('../types').ExamAttempt>(`/exams/attempts/${encodeURIComponent(attemptId)}`)
  }

  saveExamAnswers(attemptId: string, answers: Record<string, string>) {
    return this.request<void>(`/exams/attempts/${encodeURIComponent(attemptId)}/answers`, { method: 'PATCH', body: JSON.stringify({ answers }) })
  }

  submitExam(attemptId: string, answers: Record<string, string>) {
    return this.request<import('../types').ExamAttempt>(`/exams/attempts/${encodeURIComponent(attemptId)}/submit`, { method: 'POST', body: JSON.stringify({ answers }) })
  }

  examHistory() {
    return this.request<import('../types').ExamHistoryItem[]>('/exams/attempts')
  }
}

export const api = new ApiClient()
