/**
 * Tối ưu giao diện mục 5 (sau đăng ký): diễn đạt loại lỗi bằng câu thường cho trang "Lỗi của tôi"
 * (không hiện mã hay tên loại lỗi kỹ thuật). Khóa = id trong bảng phân loại (languages/en.yaml).
 * Mã lạ → câu chung. Thuần TypeScript, test bằng node:test.
 */
import { tr } from '../i18n.ts'

const PHRASES: Record<string, string> = {
  article: tr('Bạn hay quên hoặc thừa a/an/the'),
  plural_countable: tr('Bạn hay nhầm số ít, số nhiều'),
  subject_verb_agreement: tr('Bạn hay chia động từ chưa hợp với chủ ngữ'),
  tense_form: tr('Bạn hay dùng nhầm thì của động từ'),
  missing_be_auxiliary: tr('Bạn hay quên am/is/are hoặc trợ động từ'),
  preposition: tr('Bạn hay nhầm giới từ'),
  word_order: tr('Bạn hay đặt từ chưa đúng thứ tự'),
  comparison: tr('Bạn hay nhầm khi so sánh hơn, so sánh nhất'),
  pronoun_possessive: tr('Bạn hay nhầm đại từ (I, me, my…)'),
  modal_verb: tr('Bạn hay nhầm can, must, should…'),
  conditional: tr('Bạn hay nhầm câu "nếu… thì…"'),
  passive: tr('Bạn hay nhầm câu bị động'),
  verb_pattern: tr('Bạn hay nhầm giữa V-ing và to V'),
  linking_clause: tr('Bạn hay nhầm khi nối hai vế câu'),
  quantity_degree: tr('Bạn hay nhầm từ chỉ số lượng, mức độ'),
  future_form: tr('Bạn hay nhầm cách nói về tương lai'),
  spelling_capitalization: tr('Bạn hay viết chưa đúng chính tả hoặc chữ hoa'),
  word_choice_literal: tr('Bạn hay dịch từng chữ từ tiếng Việt'),
  other: tr('Một vài lỗi nhỏ khác'),
}

/** Câu thường cho một loại lỗi; ngoài bảng thì dùng tên tiếng Việt dễ hiểu (không bao giờ là mã). */
export function errorPhrase(errorType: string | null | undefined, nameVi = ''): string {
  if (errorType && PHRASES[errorType]) return PHRASES[errorType]
  const name = nameVi.trim()
  return name && name !== errorType && !/^[a-z0-9_]+$/.test(name) ? tr('Bạn hay nhầm: {0}', name) : tr('Một lỗi bạn hay gặp')
}

/** Số liệu tuần THẬT từ /dashboard (activity_14d): 7 ngày gần nhất tính theo ngày cuối có trong dữ liệu. */
export function weekStats(activity: { date: string; attempts: number }[] | null | undefined): { attempts: number; activeDays: number } | null {
  if (!activity || activity.length === 0) return null
  const last7 = [...activity].sort((a, b) => a.date.localeCompare(b.date)).slice(-7)
  return {
    attempts: last7.reduce((n, d) => n + (Number.isFinite(d.attempts) ? d.attempts : 0), 0),
    activeDays: last7.filter((d) => d.attempts > 0).length,
  }
}
