/** Logic thuần cho trang Tiến bộ và Lỗi của tôi (Tuần 7A). */
import type { Attempt, ErrorTypeInfo, LessonInfo } from '../types'
import { tr } from '../i18n.ts'

export function percent(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return '—'
  return `${Math.round(value * 100)}%`
}

/** Nhãn mức thành thạo hiển thị (không chỉ dựa vào màu). Ngưỡng hiển thị khớp cấu hình tạm thời của máy chủ (0,3 / 0,75). */
export function masteryLabel(m: number): { label: string; tone: 'wrong' | 'warning' | 'correct' } {
  if (m < 0.3) return { label: tr('Cần luyện'), tone: 'wrong' }
  if (m < 0.75) return { label: tr('Đang tiến bộ'), tone: 'warning' }
  return { label: tr('Vững'), tone: 'correct' }
}

/** Tuần 15 (C3): chủ đề làm quá ít bài → hiện "Đang làm quen" thay cho phần trăm. Máy chủ quyết định (ngưỡng ở cấu hình). */
export function isGettingFamiliar(item: { getting_familiar?: boolean } | null | undefined): boolean {
  return item?.getting_familiar === true
}

/** Chiều cao cột (0..max) cho biểu đồ hoạt động; cột có giá trị > 0 luôn cao ít nhất 2 đơn vị để còn thấy. */
export function barHeights(values: number[], max: number): number[] {
  const top = Math.max(1, ...values)
  return values.map((v) => (v <= 0 ? 0 : Math.max(2, Math.round((v / top) * max))))
}

/** "2026-11-30" → "30/11" (ngày địa phương do máy chủ đã tính). */
export function shortDate(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso)
  return m ? `${Number(m[3])}/${Number(m[2])}` : iso
}

export function streakText(days: number): string {
  if (days <= 0) return tr('Bắt đầu chuỗi ngày học hôm nay nhé!')
  if (days === 1) return tr('1 ngày — khởi đầu tốt!')
  return tr('{0} ngày liên tiếp', days)
}

export function goalText(done: number, goal: number): string {
  if (done >= goal) return tr('Đã đạt mục tiêu hôm nay ({0}/{1}) 🎉', done, goal)
  return tr('{0}/{1} bài hôm nay — còn {2} bài', done, goal, goal - done)
}

export function clampGoal(value: number): number {
  if (!Number.isFinite(value)) return 10
  return Math.min(50, Math.max(1, Math.round(value)))
}

export interface ErrorGroup {
  id: string
  name: string
  description: string
  count: number
  examples: { answer: string; correct: string | null; prompt: string; at: string }[]
  /** Chủ đề (document_id) để "Luyện lại": chủ đề người học hay sai nhất với loại lỗi này, nếu không có thì chủ đề đầu trong taxonomy. */
  practiceTopic: string | null
  example: { wrong: string; right: string } | null
}

function promptText(prompt: Record<string, unknown> | null | undefined): string {
  if (!prompt) return ''
  const p = prompt as { question?: string; sentence?: string; source_vi?: string; tokens?: string[] }
  return p.question || p.sentence || p.source_vi || (p.tokens ? p.tokens.join(' / ') : '')
}

/**
 * Nhóm lỗi theo loại (taxonomy) từ lịch sử bài làm ĐÃ CHẤM của chính người dùng. Bài pending bị bỏ qua
 * (chưa có đáp án). `counts` (từ /errors/summary, 30 ngày) quyết định thứ tự; thiếu thì đếm từ lịch sử.
 */
export function groupErrors(history: Attempt[], types: ErrorTypeInfo[], counts: { error_type: string; count: number }[], maxExamples = 3): ErrorGroup[] {
  const info = new Map(types.map((t) => [t.id, t]))
  const groups = new Map<string, ErrorGroup>()
  const topicHits = new Map<string, Map<string, number>>()
  const get = (id: string) => {
    let g = groups.get(id)
    if (!g) {
      const t = info.get(id)
      g = { id, name: t?.name_vi ?? errorLabel({}, id), description: t?.description_vi ?? '', count: 0, examples: [],
        practiceTopic: t?.topics[0] ?? null, example: t && hasText(t.example_wrong) && hasText(t.example_right) ? { wrong: t.example_wrong, right: t.example_right } : null }
      groups.set(id, g)
    }
    return g
  }
  // Mỗi BÀI chỉ tính một lần cho mỗi loại lỗi (lần thử lại sai tiếp không cộng thêm) — cùng cách đếm với trang Tiến bộ.
  const seen = new Set<string>()
  for (const a of history) {
    if (a.grading_status !== 'graded' || a.is_correct) continue
    for (const id of a.error_types) {
      const key = `${id}\u0000${a.exercise_id}`
      if (seen.has(key)) continue
      seen.add(key)
      const g = get(id)
      g.count += 1
      if (g.examples.length < maxExamples) {
        g.examples.push({ answer: String(a.answer?.text ?? ''), correct: a.solution?.correct_answers[0] ?? null, prompt: promptText(a.prompt), at: a.created_at })
      }
      if (a.document_id) {
        const hits = topicHits.get(id) ?? new Map<string, number>()
        hits.set(a.document_id, (hits.get(a.document_id) ?? 0) + 1)
        topicHits.set(id, hits)
      }
    }
  }
  // Có số của máy chủ (30 ngày, cùng nguồn với trang Tiến bộ) thì dùng đúng số đó để hai trang khớp nhau.
  for (const c of counts) get(c.error_type).count = c.count
  for (const [id, hits] of topicHits) {
    const best = [...hits.entries()].sort((x, y) => y[1] - x[1] || x[0].localeCompare(y[0]))[0]
    if (best) get(id).practiceTopic = best[0]
  }
  return [...groups.values()].sort((x, y) => y.count - x.count || x.name.localeCompare(y.name))
}

export function lessonTitle(lessons: LessonInfo[], documentId: string | null | undefined): string {
  if (!documentId) return ''
  // Không tìm thấy (hoặc danh sách bài chưa tải xong) → chuỗi rỗng để nơi gọi dùng tên khác; không bao giờ trả mã bài thô.
  return lessons.find((l) => l.document_id === documentId)?.title ?? ''
}

function hasText(value: string | null | undefined): boolean {
  return !!value && !/^[\s\-–—.]*$/.test(value)
}

/** Mã bài học dạng "gram-en-a1-be-001" (loại-ngôn ngữ-trình độ-…). */
const LESSON_CODE = String.raw`\b[a-z]{3,8}-[a-z]{2}-[a-c][12](?:-[a-z0-9]+)+\b`

/**
 * Thay mã bài học thô trong một đoạn chữ (lời giải, câu trả lời của gia sư) bằng tên bài.
 * Đoạn gắn thẻ "(Bài: mã)" bị bỏ hẳn khi `dropTagged` (nơi đã hiện "Bài học liên quan" riêng) hoặc khi không biết tên.
 */
export function humanizeLessonCodes(text: string, titles: Record<string, string>, dropTagged = false): string {
  if (!text) return text
  return text
    .replace(new RegExp(String.raw`\s*\((?:Bài|Bài học|Lesson)\s*:\s*(${LESSON_CODE})\s*\)`, 'gi'), (_m, code: string) =>
      !dropTagged && titles[code] ? tr(' (Bài: {0})', titles[code]) : '')
    .replace(new RegExp(LESSON_CODE, 'g'), (code) => titles[code] ?? tr('bài học liên quan'))
}

/** Tên bài để hiển thị: máy chủ trả mã bài thay tên khi không tìm thấy → dùng tên chung, không hiện mã thô. */
export function safeLessonTitle(title: string | null | undefined, fallback = tr('Bài học')): string {
  const t = (title ?? '').trim()
  return t && !new RegExp(`^${LESSON_CODE}$`).test(t) ? t : fallback
}

/** Bỏ đáp án trùng nhau chỉ khác dấu câu/khoảng trắng (giữ cách viết xuất hiện trước). */
export function uniqueAnswers(answers: string[]): string[] {
  const seen = new Set<string>()
  const out: string[] = []
  for (const a of answers) {
    const key = a.normalize('NFC').replace(/[\p{P}\p{S}]/gu, '').replace(/\s+/g, ' ').trim().toLowerCase()
    if (!key || seen.has(key)) continue
    seen.add(key)
    out.push(a.trim())
  }
  return out
}

/**
 * Tiêu đề bước "Bài hôm nay" cho người học: mã loại lỗi ("Ôn lại: tense_form") đổi sang tên tiếng Việt;
 * các bước trùng tên được đánh số "· bài 1", "· bài 2" để phân biệt.
 */
export function distinctStepTitles(titles: string[], names: Record<string, string>): string[] {
  const shown = titles.map((t) => t.replace(/^((?:Ôn lại|Review):\s*)([a-z][a-z0-9_]*)$/, (_m, head: string, code: string) => head + errorLabel(names, code)))
  const total = new Map<string, number>()
  for (const t of shown) total.set(t, (total.get(t) ?? 0) + 1)
  const nth = new Map<string, number>()
  return shown.map((t) => {
    if ((total.get(t) ?? 0) < 2) return t
    const n = (nth.get(t) ?? 0) + 1
    nth.set(t, n)
    return tr('{0} · bài {1}', t, n)
  })
}

/** Mã lỗi không có trong bảng phân loại của ngôn ngữ (dữ liệu bài tập cũ) — tên tiếng Việt dự phòng. */
const FALLBACK_ERROR_NAMES: Record<string, string> = {
  other: tr('Lỗi khác'), grammar: tr('Ngữ pháp'), vocabulary: tr('Từ vựng'), spelling: tr('Chính tả'), word_order: tr('Trật tự từ'),
}

/** Tên tiếng Việt của một loại lỗi; không bao giờ hiện mã thô (vd. "grammar") cho người học. */
export function errorLabel(names: Record<string, string>, code: string): string {
  return names[code] ?? FALLBACK_ERROR_NAMES[code] ?? tr('Lỗi khác')
}
