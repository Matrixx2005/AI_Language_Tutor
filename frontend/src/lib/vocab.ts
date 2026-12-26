/** Phần thuần của trang Từ vựng (test bằng node:test). */
import type { VocabQuestion, VocabSetSummary, VocabWordRow } from '../types'
import { tr } from '../i18n.ts'

/** Số từ mới mỗi lượt học: đủ ít để nhớ, đủ nhiều để nối cặp. */
export const LEARN_BATCH = 5

/** Từ loại trong danh sách từ (viết tắt tiếng Anh) → tên hiển thị. */
export const POS_LABELS: Record<string, string> = {
  noun: tr('danh từ'), verb: tr('động từ'), adj: tr('tính từ'), adv: tr('trạng từ'), prep: tr('giới từ'), pron: tr('đại từ'), det: tr('từ hạn định'), conj: tr('liên từ'),
}

const GROUP_TITLES: Record<VocabSetSummary['kind'], string> = {
  mine: tr('Của tôi'), topic: tr('Theo chủ đề'), kids: tr('Cho các bạn nhỏ'), common: tr('Từ thông dụng nhất'),
}

/** Nhóm bộ từ, giữ thứ tự máy chủ trả về (trẻ em thấy bộ thiếu nhi trước). */
export function groupSets(sets: VocabSetSummary[]): { title: string; sets: VocabSetSummary[] }[] {
  return [...new Set(sets.map((s) => s.kind))].map((kind) => ({ title: GROUP_TITLES[kind], sets: sets.filter((s) => s.kind === kind) }))
}

/** Mỗi viên gạch ở trang bộ từ là 5 từ đã học (viên cuối có thể ít hơn). */
export function wallBricks(total: number, started: number): { bricks: number; built: number } {
  const bricks = Math.ceil(total / LEARN_BATCH)
  return { bricks, built: started >= total ? bricks : Math.floor(started / LEARN_BATCH) }
}

/** Bộ đang học dở để mời học tiếp: đã học nhiều từ nhất mà chưa hết; không có thì null. */
export function setInProgress(sets: VocabSetSummary[]): VocabSetSummary | null {
  const open = sets.filter((s) => (s.kind === 'topic' || s.kind === 'kids') && s.started > 0 && s.started < s.total)
  return open.sort((a, b) => b.started - a.started)[0] ?? null
}

const plain = (text: string) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/gi, 'd').toLowerCase().trim()

/** Tìm theo từ tiếng Anh hoặc nghĩa tiếng Việt, gõ không dấu cũng được. */
export function searchWords(words: VocabWordRow[], query: string): VocabWordRow[] {
  const q = plain(query)
  return q ? words.filter((w) => plain(w.word).includes(q) || plain(w.meaning_vi).includes(q)) : words
}

export type WordFilter = 'all' | 'learning' | 'mastered' | 'hard' | 'own'

export function filterWords(words: VocabWordRow[], filter: WordFilter): VocabWordRow[] {
  if (filter === 'all') return words
  if (filter === 'hard') return words.filter((w) => w.hard)
  if (filter === 'own') return words.filter((w) => w.own)
  return words.filter((w) => w.status === filter)
}

/** Khi nào gặp lại từ này, theo ngày của máy người học. */
export function nextReviewLabel(word: VocabWordRow, now: Date = new Date()): string {
  if (word.status === 'new') return ''
  if (word.due_today) return tr('Ôn hôm nay')
  if (!word.due_at) return tr('Đã học xong')
  const day = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const days = Math.round((day(new Date(word.due_at)) - day(now)) / 86_400_000)
  return days <= 1 ? tr('Ôn ngày mai') : tr('Ôn sau {0} ngày', days)
}

export function shuffle<T>(items: readonly T[], random: () => number = Math.random): T[] {
  const out = [...items]
  for (let i = out.length - 1; i > 0; i -= 1) {
    const j = Math.floor(random() * (i + 1))
    ;[out[i], out[j]] = [out[j], out[i]]
  }
  return out
}

/** Yêu cầu của từng dạng câu. */
export const QUESTION_LABELS: Record<VocabQuestion['type'], string> = {
  match: tr('Nối từ với nghĩa'),
  en_vi: tr('Từ này nghĩa là gì?'),
  vi_en: tr('Từ tiếng Anh nào có nghĩa này?'),
  cloze: tr('Điền từ còn thiếu vào câu'),
  cloze_choice: tr('Chọn từ điền vào câu'),
  type: tr('Gõ từ tiếng Anh có nghĩa này'),
  listen_type: tr('Nghe rồi gõ lại từ'),
  listen_choose: tr('Nghe rồi chọn từ đúng'),
}

/** Gộp từ chưa đúng của nhiều lượt trong một buổi: mỗi từ một dòng, lấy trạng thái mới nhất. */
export function mergeMissed(before: VocabWordRow[], after: VocabWordRow[]): VocabWordRow[] {
  return [...new Map([...before, ...after].map((w) => [w.word, w])).values()]
}
