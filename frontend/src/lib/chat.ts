/** Logic thuần cho trang chat. Không phụ thuộc React. */
import type { ChatQuota, TutorMode } from '../types'
import { tr } from '../i18n.ts'

export interface MessageLike {
  role: string
  content: string
  status: string
}

/**
 * Ẩn các lượt lỗi ĐÃ ĐƯỢC THỬ LẠI để không nhân đôi tin hiển thị.
 * Lượt lỗi = tin người dùng + ngay sau là tin trợ lý status="error". Nếu tin người dùng KẾ TIẾP có cùng
 * nội dung thì lượt lỗi đó đã được gửi lại → ẩn. Lượt lỗi chưa thử lại vẫn hiện (kèm nút "Thử lại").
 */
export function collapseRetriedTurns<T extends MessageLike>(messages: readonly T[]): T[] {
  const hidden = new Set<number>()
  for (let i = 0; i + 1 < messages.length; i += 1) {
    const user = messages[i]
    const reply = messages[i + 1]
    if (user.role !== 'user' || reply.role !== 'assistant' || reply.status !== 'error') continue
    const nextUser = messages.slice(i + 2).find((m) => m.role === 'user')
    if (nextUser && nextUser.content === user.content) {
      hidden.add(i)
      hidden.add(i + 1)
    }
  }
  return messages.filter((_, index) => !hidden.has(index))
}

/** Nội dung tin người dùng ngay trước tin trợ lý ở vị trí `index` (để "Thử lại" gửi đúng nội dung). */
export function precedingUserContent(messages: readonly MessageLike[], index: number): string | null {
  for (let i = index - 1; i >= 0; i -= 1) {
    if (messages[i].role === 'user') return messages[i].content
  }
  return null
}

/** Chọn phiên: phiên đang chọn nếu còn tồn tại, nếu không thì phiên mới nhất (đầu danh sách), hoặc null. */
export function pickSession(sessions: readonly { session_id: string }[], preferredId: string | null): string | null {
  if (preferredId && sessions.some((s) => s.session_id === preferredId)) return preferredId
  return sessions[0]?.session_id ?? null
}

/** Trạng thái bộ đếm ký tự (chỉ để hiển thị; máy chủ mới là nơi quyết định giới hạn). */
export function charCount(length: number, max: number): { label: string; over: boolean } {
  return { label: `${length}/${max}`, over: length > max }
}

/**
 * Kết quả của một yêu cầu gắn với phiên `requestSessionId` (gửi tin, tải lịch sử) chỉ được áp dụng vào
 * khung chat khi phiên đó VẪN đang được chọn; nếu người dùng đã chuyển phiên, kết quả đến muộn bị bỏ qua
 * để tin của phiên này không lẫn sang phiên khác.
 */
export function isForCurrentSession(requestSessionId: string | null, currentSessionId: string | null): boolean {
  return requestSessionId !== null && requestSessionId === currentSessionId
}

/** Chỉ nhận hạn mức có số thật, hợp lý; ngược lại null (thẻ "Còn N lượt" ẩn, không đoán số). */
export function validQuota(raw: unknown): ChatQuota | null {
  const q = raw as ChatQuota | null
  if (!q || typeof q !== 'object') return null
  const count = (n: unknown): n is number => typeof n === 'number' && Number.isInteger(n) && n >= 0
  if (!count(q.used) || !count(q.limit) || !count(q.remaining) || q.limit === 0 || q.remaining > q.limit) return null
  return Number.isNaN(Date.parse(q.resets_at)) ? null : q
}

/** Lý do khóa nút đổi phiên/tạo phiên mới khi đang chờ trả lời (dùng cho title/aria). */
export const SESSION_SWITCH_LOCKED_REASON = tr('Đang chờ gia sư trả lời — đổi cuộc trò chuyện sau khi có câu trả lời.')

export const COMPOSER_MAX_ROWS = 3

/** Số dòng hiển thị của ô soạn tin Chat (G7):
 * - Trống và chưa focus → gọn 1 dòng (cao >= 48 px).
 * - Khi focus hoặc đang gõ → mở rộng theo số dòng nội dung, tối đa 3 dòng.
 */
export function composerRows(text: string, focused: boolean): 1 | 2 | 3 {
  if (!focused && text.length === 0) return 1
  const lineBreaks = text.split('\n').length
  const approxWrap = Math.ceil(Math.max(1, text.length) / 36)
  const needed = Math.max(focused ? 2 : 1, lineBreaks, approxWrap)
  return Math.min(COMPOSER_MAX_ROWS, needed) as 1 | 2 | 3
}

export type FollowUpChip = 'examples' | 'check' | 'practice'

/**
 * 2–3 chip sau câu trả lời, chọn theo chế độ gia sư và chủ điểm. Tất định: không gọi LLM để tạo chip,
 * chỉ trả mã chip nên không bao giờ chứa chữ người học gõ. `practiceId`: bài/lỗi luyện được; thiếu thì bỏ chip làm bài.
 */
export function followUpChips(mode: TutorMode | undefined, practiceId: string | null | undefined): FollowUpChip[] {
  const order: FollowUpChip[] = mode === 'analyze_text' || mode === 'check_translation' || mode === 'explain_attempt'
    ? ['practice', 'check', 'examples']
    : ['examples', 'check', 'practice']
  return practiceId ? order : order.filter((c) => c !== 'practice')
}

export type NotUnderstoodStep = { kind: 'card'; tier: 1 | 2 | 3; lessonId: string } | { kind: 'ask'; tier: 1 | 2 } | { kind: 'quota_card' } | null

/**
 * "Chưa hiểu" 3 tầng, đếm riêng từng câu trả lời (`count` = số lần đã bấm ở câu đó).
 * Có bài học: thẻ soạn sẵn (0 LLM). Không có bài: tầng 1–2 hỏi gia sư; hết lượt thì đường tất định. Không còn gì → null (ẩn nút).
 */
export function notUnderstoodStep(count: number, lessonId: string | null | undefined, exhausted: boolean): NotUnderstoodStep {
  const tier = Math.min(3, count + 1) as 1 | 2 | 3
  if (lessonId) return { kind: 'card', tier, lessonId }
  if (exhausted) return { kind: 'quota_card' }
  return tier === 3 ? null : { kind: 'ask', tier }
}

export interface PracticeTarget {
  errorType?: string
  lessonId?: string
}

/** Dòng lỗi trong bản phân tích do máy chủ dựng: `+ Lỗi (<mã lỗi>): ...` (tiếng Anh: `+ Mistake (...)`). */
const ANALYSIS_ERROR_LINE = /\+\s*(?:Lỗi|Mistake)\s*\(([a-z][a-z0-9_]*)\)\s*:/g

/** Mã lỗi trong bản phân tích dạng chữ, theo thứ tự xuất hiện (mã đã được máy chủ kiểm với bảng phân loại lỗi). */
export function analysisErrorTypes(content: string): string[] {
  return [...content.matchAll(ANALYSIS_ERROR_LINE)].map((m) => m[1])
}

/**
 * "Làm 5 câu luyện tập" luyện đúng điều người học vừa hỏi:
 * 1) câu vừa phân tích có lỗi → luyện loại lỗi gặp nhiều nhất (hòa thì lỗi xuất hiện trước);
 * 2) câu trả lời dựa trên một bài học → luyện bài đó;
 * 3) không biết luyện gì → null (ẩn nút, thay vì đưa bộ câu ngẫu nhiên).
 */
export function practiceTarget(input: { errorTypes: readonly string[]; lessonId?: string | null }): PracticeTarget | null {
  const counts = new Map<string, number>()
  for (const code of input.errorTypes) counts.set(code, (counts.get(code) ?? 0) + 1)
  let best: string | null = null
  for (const [code, n] of counts) if (best === null || n > (counts.get(best) ?? 0)) best = code
  if (best) return { errorType: best }
  if (input.lessonId) return { lessonId: input.lessonId }
  return null
}

export function practiceUrl(target: PracticeTarget, size = 5): string {
  const q = new URLSearchParams()
  if (target.errorType) q.set('error', target.errorType)
  if (target.lessonId) q.set('topic', target.lessonId)
  q.set('size', String(size))
  return `/practice?${q.toString()}`
}
