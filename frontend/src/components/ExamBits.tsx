/** Mảnh giao diện dùng chung của Luyện đề: huy hiệu bậc, tên Phần, đoạn văn có tô sáng chỗ trống đang hỏi. */
import { paragraphs, passageBits, type ExamSection, type SectionKind } from '../lib/examLayout'
import { tr } from '../i18n.ts'

const BADGE: Record<string, string> = { A1: 'level-badge--a1', A2: 'level-badge--a2', B1: 'level-badge--b1' }

export function LevelBadge({ level, size = 'md' }: { level: string; size?: 'sm' | 'md' }) {
  const box = size === 'sm' ? 'size-10 text-base' : 'size-14 text-xl'
  return <span aria-hidden="true" className={`level-badge ${BADGE[level] ?? ''} ${box}`}>{level}</span>
}

const KIND: Record<SectionKind, string> = { single: tr('Câu hỏi ngắn'), reading: tr('Đọc hiểu'), cloze: tr('Đọc và điền từ') }

/** Chữ của đề: chỉ hiểu <u>…</u> (câu phát âm, tìm lỗi sai); mọi thứ khác hiện nguyên văn, không chèn HTML. */
export function ExamText({ text }: { text: string }) {
  return text.split(/<u>(.+?)<\/u>/).map((bit, k) => (k % 2 ? <u key={k} className="decoration-2 underline-offset-4">{bit}</u> : bit))
}

/** "Phần 2 · Đọc hiểu"; đề chỉ có một Phần thì chỉ ghi loại câu. */
export function sectionName(sections: readonly ExamSection[], at: number): string {
  const kind = KIND[sections[at].kind]
  return sections.length > 1 ? tr('Phần {0} · {1}', at + 1, kind) : kind
}

/** Đoạn văn hiện như văn bản thường; chỗ trống `current` (vd "16") được tô sáng để biết câu đang hỏi chỗ nào. */
export function PassageText({ passage, current = '' }: { passage: string; current?: string }) {
  return (
    <div className="flex flex-col gap-3 text-[17px] leading-relaxed">
      {paragraphs(passage).map((p, k) => (
        <p key={k} className="whitespace-pre-line break-words">
          {passageBits(p).map((bit, j) => (bit.blank
            ? bit.blank === current
              ? <mark key={j} className="exam-blank is-current" aria-label={tr('Chỗ trống {0}, câu đang làm', bit.blank)}>{bit.text}</mark>
              : <span key={j} className="exam-blank">{bit.text}</span>
            : <ExamText key={j} text={bit.text} />))}
        </p>
      ))}
    </div>
  )
}
