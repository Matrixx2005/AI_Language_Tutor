import { tr } from '../i18n.ts'
/**
 * Tuần 13 (B4 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm): kiểu dữ liệu + hàm thuần cho Giáo viên ảo (bản chữ).
 * Nhãn lỗi là "gợi ý" vì danh mục lỗi chưa duyệt.
 */
export type AgeGroup = 'child' | 'teen' | 'adult'

export interface TeacherGoal { kind: 'vocab' | 'structure' | string; label_vi: string; words: string[]; code: string }
export interface TeacherScenario { scenario_id: string; title_vi: string; emoji: string; levels: string[]; suitable: boolean; goals: TeacherGoal[] }
export interface TeacherScenarioList {
  scenarios: TeacherScenario[]
  age_group: AgeGroup
  level_code: string
  max_turns: number
  max_sessions_per_day: number
  sessions_today: number
  max_message_chars: number
}
export interface TeacherCorrection { wrong: string; right: string; code: string; explain_vi?: string }
export interface TeacherTurnView { role: 'user' | 'teacher'; content: string; corrections: TeacherCorrection[] }
export interface TeacherSummaryError {
  code: string
  count: number
  label: string
  example: { wrong: string; right: string; explain_vi?: string } | null
  practice: { method: 'POST'; path: string; body: { target_error_type: string; size: number } }
}
export interface TeacherSummary {
  turns: number
  max_turns: number
  status: string
  top_errors: TeacherSummaryError[]
  goals: { label_vi: string; kind: string; words: string[]; used_words: string[]; achieved: boolean | null }[]
  taxonomy_note: string
}
export interface TeacherSessionState {
  session_id: string
  scenario_id: string
  scenario_title_vi: string
  status: 'open' | 'ended' | 'expired'
  goals: TeacherGoal[]
  turn_count: number
  max_turns: number
  locked: boolean
  turns: TeacherTurnView[]
  summary: TeacherSummary | null
}
export interface TeacherTurnResult {
  reply: string
  corrections: TeacherCorrection[]
  turn_count: number
  max_turns: number
  locked: boolean
  pii_redacted: boolean
  structured: boolean
}

/** Bộ đếm lượt "3/12". */
export function turnCounterText(count: number, max: number): string {
  const safeMax = Math.max(0, Math.floor(max || 0))
  return `${Math.max(0, Math.min(Math.floor(count || 0), safeMax))}/${safeMax}`
}

export function isInputLocked(state: Pick<TeacherSessionState, 'status' | 'turn_count' | 'max_turns'> | null): boolean {
  if (!state) return true
  return state.status !== 'open' || state.turn_count >= state.max_turns
}

/** Chip sửa lỗi nhẹ nhàng (không dùng chữ "sai"). */
export function correctionChipText(c: TeacherCorrection): string {
  return tr('Nói tự nhiên hơn: “{0}”', c.right)
}

/** Nút "Luyện 5 câu" → phiên luyện đã có (/practice gọi POST /practice/sets). */
export function practiceLink(code: string, size = 5): string {
  return `/practice?error=${encodeURIComponent(code)}&size=${size}`
}

/** Cỡ nút tối thiểu: child ≥ 48 px, còn lại ≥ 44 px. */
export function touchClass(age: AgeGroup | undefined): string {
  return age === 'child' ? 'min-h-12 min-w-12' : 'min-h-11 min-w-11'
}

/** Phòng thủ phía giao diện: KHÔNG BAO GIỜ hiện chuỗi trông như JSON thô (backend đã chặn; đây là lớp thứ hai). */
export function safeTeacherText(text: string): string {
  const t = (text || '').trim()
  if (!t || /[{}[\]]|"\s*:\s*|"(reply|corrections|wrong|right|code)"/.test(t)) return tr('Mình chưa nghe rõ, bạn nói lại giúp mình nhé!')
  return t
}
