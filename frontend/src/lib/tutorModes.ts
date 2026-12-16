import type { MascotEvent } from './mascot'
import type { TextAnalysisResult, TutorMode } from '../types'
import { tr } from '../i18n.ts'

export interface QuickTutorModeItem {
  id: Exclude<TutorMode, 'explain_attempt'>
  label: string
  placeholder: string
  hint: string
  maxChars: number
}

export const QUICK_TUTOR_MODES: readonly QuickTutorModeItem[] = [
  {
    id: 'explain',
    label: tr('Giải thích'),
    placeholder: tr('Ví dụ: Khi nào dùng present perfect?'),
    hint: tr('Hỏi quy tắc ngữ pháp hoặc cách dùng tiếng Anh.'),
    maxChars: 2000,
  },
  {
    id: 'analyze_text',
    label: tr('Phân tích câu của tôi'),
    placeholder: tr('Nhập 1–6 câu tiếng Anh (tối đa 600 ký tự) để gia sư kiểm tra từng câu…'),
    hint: tr('Tối đa 600 ký tự và 6 câu. Câu đúng sẽ được giữ nguyên, không bịa lỗi.'),
    maxChars: 600,
  },
  {
    id: 'vocab',
    label: tr('Hỏi từ vựng'),
    placeholder: tr('Ví dụ: Từ "encourage" nghĩa là gì và dùng trong câu ra sao?'),
    hint: tr('Tra nghĩa, cách dùng và ví dụ đã kiểm (có nguồn Tatoeba nếu tìm thấy).'),
    maxChars: 2000,
  },
  {
    id: 'compare',
    label: tr('So sánh'),
    placeholder: tr('Ví dụ: "make" và "do" khác nhau thế nào?'),
    hint: tr('So sánh hai từ, cụm từ hoặc cấu trúc dễ nhầm.'),
    maxChars: 2000,
  },
  {
    id: 'check_translation',
    label: tr('Kiểm tra bản dịch'),
    placeholder: tr('Ví dụ: Mình dịch "Hôm qua tôi đã đi chợ" là "Yesterday I went to the market" có tự nhiên không?'),
    hint: tr('Gửi câu gốc và bản dịch của bạn để nhận gợi ý tự nhiên hơn.'),
    maxChars: 2000,
  },
] as const

export function getQuickMode(mode: TutorMode): QuickTutorModeItem {
  return QUICK_TUTOR_MODES.find((m) => m.id === mode) ?? QUICK_TUTOR_MODES[0]
}

export function confidenceLabelVi(confidence: 'low' | 'medium' | 'high'): string {
  if (confidence === 'high') return tr('Cao')
  if (confidence === 'medium') return tr('Vừa')
  return tr('Thấp')
}

/** Tách đoạn sai trong câu thành các mảng chữ thuần (không HTML) để React gạch chân an toàn. */
export function splitHighlightSpan(sentence: string, wrongSpan: string): Array<{ text: string; wrong: boolean }> {
  const needle = wrongSpan.trim()
  if (!needle) return [{ text: sentence, wrong: false }]
  const idx = sentence.toLowerCase().indexOf(needle.toLowerCase())
  if (idx === -1) return [{ text: sentence, wrong: false }]
  const out: Array<{ text: string; wrong: boolean }> = []
  if (idx > 0) out.push({ text: sentence.slice(0, idx), wrong: false })
  out.push({ text: sentence.slice(idx, idx + needle.length), wrong: true })
  if (idx + needle.length < sentence.length) out.push({ text: sentence.slice(idx + needle.length), wrong: false })
  return out
}

/** Chọn biểu cảm Rùa Bảo cho màn hình chat (Tuần 9 A7): think khi phân tích, happy khi toàn đúng, oops thân thiện khi có lỗi. */
export function mascotEventForChat(sending: boolean, lastAnalysis: TextAnalysisResult | null): MascotEvent | null {
  if (sending) return 'thinking'
  if (!lastAnalysis) return null
  const allCorrect = lastAnalysis.sentences.length > 0 && lastAnalysis.sentences.every((s) => s.is_correct)
  return allCorrect ? 'answer_correct' : 'answer_wrong'
}
