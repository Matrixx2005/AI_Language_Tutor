/**
 * Bố cục "phòng thi" cho đề luyện: tách đoạn văn khỏi câu hỏi và gom các câu liền nhau thành Phần.
 *
 * Đề nhập từ Excel ghi đoạn văn ngay trong ô câu hỏi, các khối cách nhau một dòng trống:
 *   "Read the text.\n\n<đoạn văn, có thể nhiều đoạn>\n\nQuestion: When does Hugo have English class?"
 * Câu nào cũng chép lại cả đoạn văn, nên giao diện chỉ hiện đoạn văn MỘT lần cho cả Phần.
 * Chỉ coi là đoạn văn khi có ít nhất hai câu liền nhau dùng chung nó, hoặc nó đủ dài; nếu không thì giữ nguyên
 * đề bài như cũ (tránh tách nhầm một câu ngắn có xuống dòng). Hàm thuần, không đổi dữ liệu ở máy chủ.
 */

export interface PromptParts {
  /** Lời dẫn ngắn trước đoạn văn ("Read the text."), có thể rỗng. */
  instruction: string
  /** Đoạn văn dùng chung; rỗng = câu đứng riêng. */
  passage: string
  /** Phần hỏi của riêng câu này (đã bỏ nhãn "Question:"). */
  question: string
}

export type SectionKind = 'single' | 'reading' | 'cloze'

export interface ExamSection {
  kind: SectionKind
  instruction: string
  passage: string
  /** Vị trí câu đầu và câu cuối (tính từ 0, gồm cả hai đầu) trong danh sách câu đang hiện. */
  start: number
  end: number
}

/** Đoạn văn ngắn hơn mức này mà chỉ một câu dùng thì không tách. */
const LONG_PASSAGE = 160
const INSTRUCTION_MAX = 80
/** Chỗ trống có đánh số trong đoạn văn: "(16) ___". Bản /g chỉ dùng cho matchAll (luôn bắt đầu từ đầu chuỗi). */
const BLANK = String.raw`\((\d{1,3})\)\s*_{2,}`
const HAS_BLANK = new RegExp(BLANK)
const ALL_BLANKS = () => new RegExp(BLANK, 'g')

const blocks = (prompt: string) => prompt.replace(/\r\n?/g, '\n').trim().split(/\n[ \t]*\n/).map((s) => s.trim()).filter(Boolean)
/** Lời dẫn: một dòng ngắn, dạng câu yêu cầu ("Read the text.", "Đọc đoạn văn sau:"), không phải câu đầu của đoạn văn. */
const INSTRUCTION_START = /^(read|look|choose|complete|listen|answer|fill|đọc|chọn|điền|trả lời|nghe)\b/i
const isInstruction = (s: string) => s.length <= INSTRUCTION_MAX && !s.includes('\n') && !s.includes('__')
  && (INSTRUCTION_START.test(s) || s.endsWith(':'))

/** Tách một đề bài thành lời dẫn, đoạn văn và câu hỏi (chưa xét câu bên cạnh). */
export function splitPrompt(prompt: string): PromptParts {
  const parts = blocks(prompt)
  if (parts.length < 2) return { instruction: '', passage: '', question: prompt.trim() }
  let body = parts.slice(0, -1)
  let instruction = ''
  if (body.length > 1 && isInstruction(body[0])) {
    instruction = body[0]
    body = body.slice(1)
  }
  const question = parts[parts.length - 1].replace(/^question\s*:\s*/i, '')
  return { instruction, passage: body.join('\n\n'), question }
}

/** Tách cả đề: câu nào có đoạn văn thật thì tách, còn lại giữ nguyên đề bài; kèm danh sách Phần. */
export function layoutExam(prompts: readonly string[]): { parts: PromptParts[]; sections: ExamSection[] } {
  const raw = prompts.map(splitPrompt)
  const parts = raw.map((p, i) => {
    if (!p.passage) return p
    const shared = raw[i - 1]?.passage === p.passage || raw[i + 1]?.passage === p.passage
    return shared || p.passage.length >= LONG_PASSAGE ? p : { instruction: '', passage: '', question: prompts[i].trim() }
  })
  const sections: ExamSection[] = []
  parts.forEach((p, i) => {
    const last = sections[sections.length - 1]
    if (last && last.passage === p.passage) {
      last.end = i
      return
    }
    sections.push({ kind: sectionKind(p.passage), instruction: p.instruction, passage: p.passage, start: i, end: i })
  })
  return { parts, sections }
}

function sectionKind(passage: string): SectionKind {
  if (!passage) return 'single'
  return HAS_BLANK.test(passage) ? 'cloze' : 'reading'
}

/** Phần chứa câu thứ `index`. */
export function sectionOf(sections: readonly ExamSection[], index: number): number {
  return Math.max(0, sections.findIndex((s) => index >= s.start && index <= s.end))
}

/** Số chỗ trống câu này hỏi tới ("... for space (16)." → "16"), hoặc rỗng. */
export function blankNumber(question: string): string {
  return /\((\d{1,3})\)/.exec(question)?.[1] ?? ''
}

export interface PassageBit {
  text: string
  /** Số của chỗ trống nếu mảnh này là "(16) ___". */
  blank: string
}

/** Cắt đoạn văn thành từng mảnh để tô sáng chỗ trống câu hiện tại đang hỏi. */
export function passageBits(paragraph: string): PassageBit[] {
  const bits: PassageBit[] = []
  let at = 0
  for (const m of paragraph.matchAll(ALL_BLANKS())) {
    if (m.index > at) bits.push({ text: paragraph.slice(at, m.index), blank: '' })
    bits.push({ text: m[0], blank: m[1] })
    at = m.index + m[0].length
  }
  if (at < paragraph.length) bits.push({ text: paragraph.slice(at), blank: '' })
  return bits
}

/** Đoạn văn thành từng đoạn (để hiện như văn bản thường, không dồn thành một khối). */
export const paragraphs = (passage: string) => blocks(passage)

/** Chữ cái đánh dấu phương án theo thứ tự đang hiện: A, B, C… */
export const optionLetter = (i: number) => String.fromCharCode(65 + (i % 26))
