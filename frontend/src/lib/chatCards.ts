/**
 * Parser gom nhóm câu trả lời gia sư thành các thẻ tập trung (Giai đoạn 1 — chỉ hiển thị, không đổi backend).
 * Dùng lại `richText.ts`. Mục nào backend không trả về thì để rỗng/null → KHÔNG render thẻ rỗng.
 */
import { parseInline, parseRichText, type Block, type Inline } from './richText.ts'
import { tr } from '../i18n.ts'

export const CHAT_SCALES = [0.9, 1.0, 1.1, 1.2, 1.3] as const
export type ChatScale = (typeof CHAT_SCALES)[number]
export const CHAT_SCALE_STORAGE_KEY = 'ai_tutor_chat_scale'

export function readChatScale(): ChatScale {
  try {
    const raw = window.localStorage.getItem(CHAT_SCALE_STORAGE_KEY)
    const num = raw ? Number(raw) : 1.0
    const found = CHAT_SCALES.find((s) => Math.abs(s - num) < 0.01)
    return found ?? 1.0
  } catch {
    return 1.0
  }
}

export function writeChatScale(scale: ChatScale): void {
  try {
    window.localStorage.setItem(CHAT_SCALE_STORAGE_KEY, String(scale))
  } catch {
    /* trình duyệt chặn storage */
  }
}

export function stepChatScale(current: ChatScale, delta: -1 | 1): ChatScale {
  const idx = CHAT_SCALES.indexOf(current)
  const base = idx === -1 ? 1 : idx
  const nextIdx = Math.max(0, Math.min(CHAT_SCALES.length - 1, base + delta))
  return CHAT_SCALES[nextIdx]
}

const SOURCE_QUERY_PATTERNS = [
  /nguồn\s*(ở đâu|nào|từ đâu)/i,
  /lấy\s*(thông tin\s*)?từ\s*đâu/i,
  /sao\s*(bạn|bé mèo|gia sư)\s*biết/i,
  /dựa\s*vào\s*(tài liệu|bài học|nguồn)\s*nào/i,
  /xem\s*nguồn/i,
  /\b(what|which|where)\b.*\bsources?\b/i,
  /\bhow do you know\b/i,
  /\b(view|show)( me)?( the)? sources?\b/i,
]

/** Nhận diện câu hỏi của người học hỏi về nguồn tài liệu để mở khối nguồn sẵn có mà không gọi lại LLM. */
export function isSourceQuery(text: string): boolean {
  const cleaned = (text || '').trim()
  if (!cleaned || cleaned.length > 120) return false
  return SOURCE_QUERY_PATTERNS.some((re) => re.test(cleaned))
}

export interface ParsedExample {
  en: string
  vi: string
  /** Giữ các đoạn Inline để chỉ tô nền <mark> cho phần **đậm** rõ ràng, không đoán. */
  enInline: Inline[]
}

export interface ParsedMistake {
  wrong: string
  right: string
  reason: string
}

export interface ParsedQuiz {
  question: string
  options: string[]
  answerIndex: number | null
}

export interface TutorCardSections {
  lead: Inline[][]
  structure: string[]
  examples: ParsedExample[]
  mistakes: ParsedMistake[]
  quiz: ParsedQuiz | null
  extra: Block[]
}

type SectionKey = 'lead' | 'structure' | 'examples' | 'mistakes' | 'quiz' | 'extra'

const SECTION_HEADERS: { key: SectionKey; pattern: RegExp }[] = [
  { key: 'lead', pattern: /^(?:quy\s*tắc|tóm\s*tắt|trả\s*lời\s*nhanh|rule|summary|quick\s*answer)\s*:/i },
  { key: 'structure', pattern: /^(?:cấu\s*trúc|công\s*thức|structure|formula|form)\s*:/i },
  { key: 'examples', pattern: /^(?:ví\s*dụ(?:\s*minh\s*họa)?|examples?)\s*:/i },
  { key: 'mistakes', pattern: /^(?:lỗi\s*thường\s*gặp|tránh\s*nhầm|lỗi\s*hay\s*mắc|common\s*mistakes?)\s*:/i },
  { key: 'quiz', pattern: /^(?:tự\s*kiểm\s*tra|thử\s*nhanh|câu\s*hỏi\s*nhỏ|quick\s*check|self[-\s]*check)\s*:/i },
]

function detectSectionHeader(line: string): { key: SectionKey; rest: string } | null {
  const trimmed = line.replace(/^\s*#{1,6}\s+/, '').replace(/^\*\*([^*]+)\*\*/, '$1').trim()
  for (const h of SECTION_HEADERS) {
    const m = trimmed.match(h.pattern)
    if (m) {
      return { key: h.key, rest: trimmed.slice(m[0].length).trim() }
    }
  }
  return null
}

function splitExampleLine(raw: string): ParsedExample | null {
  const cleaned = raw.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').trim()
  if (!cleaned) return null
  // Tách EN — VI hoặc EN (VI) hoặc EN: VI
  const dashMatch = cleaned.match(/^(.+?)\s+[—–-]\s+(.+)$/)
  if (dashMatch) {
    const enRaw = dashMatch[1].trim()
    const vi = dashMatch[2].trim().replace(/^\((.+)\)$/, '$1')
    const enInline = parseInline(enRaw)
    const enPlain = enInline.map((x) => x.text).join('').trim()
    if (enPlain) return { en: enPlain, vi, enInline }
  }
  const parenMatch = cleaned.match(/^(.+?)\s*\(([^()]{2,})\)\s*[.;,]?\s*$/)
  if (parenMatch) {
    const enRaw = parenMatch[1].trim()
    const vi = parenMatch[2].trim()
    const enInline = parseInline(enRaw)
    const enPlain = enInline.map((x) => x.text).join('').trim()
    if (enPlain) return { en: enPlain, vi, enInline }
  }
  const enInline = parseInline(cleaned)
  const enPlain = enInline.map((x) => x.text).join('').trim()
  return enPlain ? { en: enPlain, vi: '', enInline } : null
}

function splitMistakeLine(raw: string): ParsedMistake | null {
  const cleaned = raw.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').replace(/\*\*/g, '').trim()
  if (!cleaned) return null
  // Dạng: Sai/Chưa đúng: X → Đúng: Y (lý do) hoặc X → Y
  const arrow = cleaned.match(/^(?:sai|chưa\s*đúng|không\s*đúng|wrong|incorrect|not\s*quite)?\s*:?\s*(.+?)\s*(?:→|->)\s*(?:(?:đúng(?:\s*rồi)?|right|correct)\s*:?\s*)?(.+)$/i)
  if (!arrow) return null
  const wrong = arrow[1].trim().replace(/^["']|["']$/g, '')
  let rightPart = arrow[2].trim()
  let reason = ''
  const reasonMatch = rightPart.match(/^(.+?)\s*\(([^()]+)\)\s*$/)
  if (reasonMatch) {
    rightPart = reasonMatch[1].trim()
    reason = reasonMatch[2].trim()
  }
  const right = rightPart.replace(/^["']|["']$/g, '')
  if (!wrong || !right) return null
  return { wrong, right, reason }
}

const RAW_ANALYSIS_JSON_RE =
  /^\s*(?:\{|```(?:json)?\s*\{)[\s\S]*"(?:sentences|is_correct|errors|corrected_sentence)"/i

/**
 * Tách câu trả lời văn bản thuần/Markdown từ backend thành các thẻ tập trung.
 * Không bịa nội dung; mục nào không có dữ liệu thì để rỗng/null.
 */
export function parseTutorResponseCards(content: string): TutorCardSections {
  // Số trích dẫn [1] dành cho máy chủ; người học đã có nhãn "Nguồn: bài …" và "Xem nguồn".
  const text = (content || '').replace(/\r\n?/g, '\n').replace(/[ \t]*\[\d{1,2}\](?!\()/g, '').trim()
  if (!text) {
    return { lead: [], structure: [], examples: [], mistakes: [], quiz: null, extra: [] }
  }
  if (RAW_ANALYSIS_JSON_RE.test(text)) {
    return {
      lead: [parseInline(tr('Nội dung phân tích này bị gián đoạn. Bạn hãy gửi lại câu để mình kiểm tra giúp nhé!'))],
      structure: [],
      examples: [],
      mistakes: [],
      quiz: null,
      extra: [],
    }
  }

  const buckets: Record<SectionKey, string[]> = {
    lead: [],
    structure: [],
    examples: [],
    mistakes: [],
    quiz: [],
    extra: [],
  }

  let current: SectionKey = 'lead'
  let sawNamedSection = false
  let leadDone = false

  for (const rawLine of text.split('\n')) {
    const trimmed = rawLine.trim()
    if (!trimmed) {
      if (current === 'lead' && buckets.lead.length > 0 && !sawNamedSection) {
        leadDone = true
      }
      continue
    }

    const header = detectSectionHeader(trimmed)
    if (header) {
      sawNamedSection = true
      current = header.key
      if (header.rest) buckets[current].push(header.rest)
      continue
    }

    if (current === 'lead' && leadDone) {
      current = 'extra'
    }
    buckets[current].push(trimmed)
  }

  // 1. Lead
  const lead = buckets.lead.map((ln) => parseInline(ln)).filter((arr) => arr.length > 0)

  // 2. Cấu trúc -> tách thành các chip (theo '+' hoặc từng dòng)
  const structure: string[] = []
  for (const ln of buckets.structure) {
    const cleaned = ln.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').replace(/\*\*/g, '').trim()
    if (!cleaned) continue
    if (cleaned.includes('+')) {
      for (const part of cleaned.split('+')) {
        const p = part.trim()
        if (p) structure.push(p)
      }
    } else {
      structure.push(cleaned)
    }
  }

  // 3. Ví dụ
  const examples: ParsedExample[] = []
  for (const ln of buckets.examples) {
    const parsed = splitExampleLine(ln)
    if (parsed) examples.push(parsed)
  }

  // 4. Lỗi thường gặp
  const mistakes: ParsedMistake[] = []
  for (const ln of buckets.mistakes) {
    const parsed = splitMistakeLine(ln)
    if (parsed) mistakes.push(parsed)
  }

  // 5. Tự kiểm tra (câu hỏi + lựa chọn A./B./C./D. nếu có)
  let quiz: ParsedQuiz | null = null
  if (buckets.quiz.length > 0) {
    const qLines: string[] = []
    const opts: string[] = []
    let answerIndex: number | null = null
    for (const ln of buckets.quiz) {
      const mOpt = ln.match(/^([A-D])[.)]\s*(.+)$/i)
      const mAns = ln.match(/^(?:đáp\s*án|answer)\s*:\s*([A-D])/i)
      if (mAns) {
        answerIndex = mAns[1].toUpperCase().charCodeAt(0) - 65
      } else if (mOpt) {
        opts.push(mOpt[2].replace(/\*\*/g, '').trim())
      } else {
        qLines.push(ln.replace(/\*\*/g, '').trim())
      }
    }
    const question = qLines.join(' ').trim()
    if (question) {
      quiz = { question, options: opts, answerIndex }
    }
  }

  const extra = buckets.extra.length > 0 ? parseRichText(buckets.extra.join('\n\n')) : []

  return { lead, structure, examples, mistakes, quiz, extra }
}
