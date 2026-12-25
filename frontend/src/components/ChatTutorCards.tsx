/**
 * Bong bóng câu trả lời gia sư tập trung (Giai đoạn 1):
 * - Lead lớn đậm (không nền thẻ)
 * - Các thẻ màu bo tròn (Cấu trúc / Ví dụ + TTS 48x48 Lexend / Lỗi thường gặp / Tự kiểm tra) — CHỈ render khi có dữ liệu
 * - Hàng nút hành động: Chưa hiểu | Thêm ví dụ | Làm 5 câu về <chủ đề> | Xem nguồn (ẩn mặc định, ẩn nếu 0 nguồn) | ⋯ (👍/👎)
 */
import { useState } from 'react'
import { BookOpen, CheckCircle2, Ellipsis, HelpCircle, Play, Sparkles, Volume2, XCircle } from 'lucide-react'
import { parseTutorResponseCards } from '../lib/chatCards'
import { humanizeLessonCodes } from '../lib/progress'
import type { Inline } from '../lib/richText'
import type { ChatSource, QuickReplyItem } from '../types'
import { FeedbackButtons } from './FeedbackButtons'
import { tr } from '../i18n.ts'

interface Props {
  messageId: string
  content: string
  sources: ChatSource[]
  /** Mở khối nguồn từ bên ngoài (ví dụ người dùng gõ "nguồn ở đâu?"). */
  forceOpenSources?: boolean
  topicLabel?: string
  quickReplies?: QuickReplyItem[]
  onNotUnderstood?: () => void
  onMoreExamples?: () => void
  onStartPractice5?: () => void
  onQuickReply?: (item: QuickReplyItem) => void
}

function speakExample(text: string): void {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return
  try {
    const synth = window.speechSynthesis
    const voices = typeof synth.getVoices === 'function' ? synth.getVoices() : []
    const enVoice = voices.find((v) => v.lang?.toLowerCase().startsWith('en') && v.localService)
      ?? voices.find((v) => v.lang?.toLowerCase().startsWith('en'))
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = 'en-US'
    if (enVoice) utter.voice = enVoice
    synth.cancel()
    synth.speak(utter)
  } catch {
    /* bỏ qua nếu trình duyệt chặn TTS */
  }
}

function InlineMarked({ items, useMark = false }: { items: Inline[]; useMark?: boolean }) {
  return (
    <>
      {items.map((part, i) =>
        part.bold ? (
          useMark ? (
            <mark key={i} className="rounded bg-[var(--progress-soft)] px-1 font-bold text-[var(--base-text)]">
              {part.text}
            </mark>
          ) : (
            <strong key={i} className="font-extrabold">
              {part.text}
            </strong>
          )
        ) : (
          <span key={i}>{part.text}</span>
        ),
      )}
    </>
  )
}

export function ChatTutorCards({
  messageId,
  content,
  sources,
  forceOpenSources = false,
  topicLabel,
  quickReplies = [],
  onNotUnderstood,
  onMoreExamples,
  onStartPractice5,
  onQuickReply,
}: Props) {
  // Gia sư đôi khi nhắc mã bài (vd. "gram-en-a1-be-001"): đổi sang tên bài trong nguồn, không hiện mã thô.
  const titles = Object.fromEntries(sources.filter((src) => src.title && src.title !== src.document_id).map((src) => [src.document_id, src.title]))
  const sections = parseTutorResponseCards(humanizeLessonCodes(content, titles))
  const topic = topicLabel ? humanizeLessonCodes(topicLabel, titles) : ''
  const topicName = topic && topic !== tr('bài học liên quan') ? topic : ''
  const [sourcesOpen, setSourcesOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [quizChoice, setQuizChoice] = useState<number | null>(null)

  const showSources = forceOpenSources || sourcesOpen
  const hasSources = sources.length > 0
  const quizCorrect =
    sections.quiz && quizChoice !== null && sections.quiz.answerIndex !== null
      ? quizChoice === sections.quiz.answerIndex
      : null

  return (
    <div className="space-y-3" data-testid="tutor-cards">
      {/* 1. Lead: cỡ ~1.15x, đậm, không nền thẻ */}
      {sections.lead.length > 0 && (
        <div className="space-y-1.5 text-[1.15em] font-bold leading-snug text-[var(--base-text)]">
          {sections.lead.map((line, i) => (
            <p key={i}>
              <InlineMarked items={line} />
            </p>
          ))}
        </div>
      )}

      {/* 2. Thẻ Cấu trúc (#FFF0B0 / #6B4E00) — chỉ render khi có */}
      {sections.structure.length > 0 && (
        <section
          data-testid="card-structure"
          aria-label={tr('Cấu trúc')}
          className="rounded-2xl bg-[var(--progress-soft)] p-3.5 space-y-2"
        >
          <h3 className="font-display text-sm font-extrabold uppercase tracking-wide text-[var(--brick-chat-struct-title)]">
            {tr('Cấu trúc')}
          </h3>
          <div className="flex flex-wrap gap-2">
            {sections.structure.map((chip, i) => (
              <span
                key={i}
                className="rounded-xl border border-[var(--progress-border)] bg-[var(--base-surface)] px-3 py-1 text-sm font-bold text-[var(--base-text)]"
              >
                {chip}
              </span>
            ))}
          </div>
        </section>
      )}

      {/* 3. Thẻ Ví dụ (#DFF5E3 / #0E5A28) + nút nghe 48x48 + font Lexend */}
      {sections.examples.length > 0 && (
        <section
          data-testid="card-examples"
          aria-label={tr('Ví dụ')}
          className="rounded-2xl bg-[var(--brick-chat-example-bg)] p-3.5 space-y-2.5"
        >
          <h3 className="font-display text-sm font-extrabold uppercase tracking-wide text-[var(--chat-strong)]">
            {tr('Ví dụ')}
          </h3>
          <ul className="space-y-2">
            {sections.examples.map((ex, i) => (
              <li key={i} className="flex items-start gap-2.5 rounded-xl bg-[var(--base-surface)]/85 p-2.5">
                <button
                  type="button"
                  onClick={() => speakExample(ex.en)}
                  aria-label={tr('Nghe ví dụ: {0}', ex.en)}
                  className="grid size-12 shrink-0 place-items-center rounded-xl border-2 border-[var(--chat-border)] bg-[var(--chat-soft)] text-[var(--chat-strong)] hover:opacity-90"
                >
                  <Volume2 size={20} aria-hidden="true" />
                </button>
                <div className="min-w-0 flex-1">
                  <p className="font-example text-base font-medium leading-snug text-[var(--base-text)]">
                    <InlineMarked items={ex.enInline} useMark />
                  </p>
                  {ex.vi && <p className="mt-0.5 text-xs text-[var(--base-muted)]">{ex.vi}</p>}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* 4. Thẻ Lỗi thường gặp (#FFE4E8 / #8A1F36) */}
      {sections.mistakes.length > 0 && (
        <section
          data-testid="card-mistakes"
          aria-label={tr('Lỗi thường gặp')}
          className="rounded-2xl bg-[var(--brick-chat-mistake-bg)] p-3.5 space-y-2.5"
        >
          <h3 className="font-display text-sm font-extrabold uppercase tracking-wide text-[var(--brick-chat-mistake-title)]">
            {tr('Lỗi thường gặp')}
          </h3>
          <ul className="space-y-2">
            {sections.mistakes.map((m, i) => (
              <li key={i} className="rounded-xl bg-[var(--base-surface)]/90 p-2.5 space-y-1.5 text-sm">
                <div className="grid gap-2 sm:grid-cols-2">
                  <div className="rounded-lg bg-[var(--brick-chat-mistake-bg)] px-2.5 py-1.5">
                    <span className="inline-flex items-center gap-1 text-xs font-extrabold text-[var(--brick-chat-mistake-title)]">
                      <XCircle size={13} aria-hidden="true" />{' '}{tr('Chưa đúng')}
                    </span>
                    <p className="font-example line-through text-[var(--base-text)]">{m.wrong}</p>
                  </div>
                  <div className="rounded-lg bg-[var(--brick-chat-example-bg)] px-2.5 py-1.5">
                    <span className="inline-flex items-center gap-1 text-xs font-extrabold text-[var(--chat-strong)]">
                      <CheckCircle2 size={13} aria-hidden="true" />{' '}{tr('Đúng rồi')}
                    </span>
                    <p className="font-example font-bold text-[var(--base-text)]">{m.right}</p>
                  </div>
                </div>
                {m.reason && <p className="text-xs text-[var(--base-muted)]">{m.reason}</p>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* 5. Thẻ Tự kiểm tra (#FFE3BF / #7A3E00) */}
      {sections.quiz && (
        <section
          data-testid="card-quiz"
          aria-label={tr('Tự kiểm tra')}
          className="rounded-2xl bg-[var(--learn-soft)] p-3.5 space-y-2.5"
        >
          <h3 className="font-display text-sm font-extrabold uppercase tracking-wide text-[var(--brick-chat-quiz-title)]">
            {tr('Tự kiểm tra')}
          </h3>
          <p className="text-sm font-bold text-[var(--base-text)]">{sections.quiz.question}</p>
          {sections.quiz.options.length > 0 && (
            <div className="grid gap-2 sm:grid-cols-2">
              {sections.quiz.options.map((opt, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setQuizChoice(idx)}
                  aria-pressed={quizChoice === idx}
                  className={`min-h-12 rounded-xl border-2 px-3 py-2 text-left text-sm font-bold transition ${
                    quizChoice === idx
                      ? 'border-[var(--brick-chat-quiz-title)] bg-[var(--base-surface)] text-[var(--base-text)]'
                      : 'border-[var(--learn-border)] bg-[var(--base-surface)]/80 text-[var(--base-text)] hover:bg-[var(--base-surface)]'
                  }`}
                >
                  {opt}
                </button>
              ))}
            </div>
          )}
          {quizCorrect === true && (
            <p role="status" className="inline-flex items-center gap-1.5 text-sm font-bold text-[var(--chat-strong)]">
              <CheckCircle2 size={16} aria-hidden="true" />{' '}{tr('Chính xác! Bạn hiểu bài rồi đấy.')}
            </p>
          )}
          {quizCorrect === false && (
            <p role="status" className="inline-flex items-center gap-1.5 text-sm font-bold text-[var(--brick-chat-quiz-title)]">
              <HelpCircle size={16} aria-hidden="true" />{' '}{tr('Gần đúng rồi, thử lại nhé!')}
            </p>
          )}
        </section>
      )}

      {/* Nội dung bổ sung (nếu có đoạn văn ngoài các mục chuẩn) */}
      {sections.extra.length > 0 && (
        <div className="space-y-1.5 text-sm leading-relaxed text-[var(--base-text)]">
          {sections.extra.map((b, i) =>
            b.kind === 'paragraph' ? (
              <p key={i}>
                {b.lines.map((ln, j) => (
                  <span key={j}>
                    {j > 0 && <br />}
                    <InlineMarked items={ln} />
                  </span>
                ))}
              </p>
            ) : (
              <ul key={i} className="list-disc space-y-1 pl-5">
                {b.items.map((item, j) => (
                  <li key={j}>
                    <InlineMarked items={item} />
                  </li>
                ))}
              </ul>
            ),
          )}
        </div>
      )}

      {/* Hàng nút hành động: Chưa hiểu | Thêm ví dụ | Làm 5 câu | Xem nguồn (ẩn nếu 0 nguồn) | ⋯ */}
      <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--base-border)]">
        {onNotUnderstood && (
          <button
            type="button"
            onClick={onNotUnderstood}
            className="min-h-11 rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] px-3 py-1.5 text-xs font-bold text-[var(--base-text)] hover:opacity-90"
          >
            {tr('Chưa hiểu')}
          </button>
        )}
        {onMoreExamples && (
          <button
            type="button"
            onClick={onMoreExamples}
            className="min-h-11 rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] px-3 py-1.5 text-xs font-bold text-[var(--base-text)] hover:opacity-90 inline-flex items-center gap-1"
          >
            <Sparkles size={13} aria-hidden="true" />{' '}{tr('Thêm ví dụ')}
          </button>
        )}
        {onStartPractice5 && (
          <button
            type="button"
            onClick={onStartPractice5}
            className="min-h-11 rounded-xl bg-[var(--brick-green)] px-3.5 py-1.5 text-xs font-extrabold text-white shadow-[0_3px_0_var(--brick-green-shadow)] hover:opacity-95 inline-flex items-center gap-1.5"
          >
            <Play size={13} aria-hidden="true" />
            {topicName ? tr('Làm 5 câu về {0}', topicName) : tr('Làm 5 câu luyện tập')}
          </button>
        )}
        {hasSources && (
          <button
            type="button"
            data-testid="toggle-sources-btn"
            aria-expanded={showSources}
            onClick={() => setSourcesOpen((v) => !v)}
            className="min-h-11 rounded-xl border-2 border-dashed border-[var(--base-muted)] bg-transparent px-3 py-1.5 text-xs font-bold text-[var(--base-muted)] hover:text-[var(--base-text)] inline-flex items-center gap-1"
          >
            <BookOpen size={13} aria-hidden="true" />
            {showSources ? tr('Ẩn nguồn') : tr('Xem nguồn')}
          </button>
        )}
        <div className="relative ml-auto">
          <button
            type="button"
            aria-label={tr('Tùy chọn thêm')}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((v) => !v)}
            className="grid size-11 place-items-center rounded-xl border border-[var(--base-border)] bg-transparent text-[var(--base-muted)] hover:text-[var(--base-text)]"
          >
            <Ellipsis size={16} aria-hidden="true" />
          </button>
          {menuOpen && (
            <div className="mt-1.5 rounded-xl border border-[var(--base-border)] bg-[var(--base-surface)] p-2 shadow-sm">
              <FeedbackButtons targetType="chat_message" targetId={messageId} />
            </div>
          )}
        </div>
      </div>

      {/* Khối nguồn: MẶC ĐỊNH ẨN — chỉ hiện khi bấm "Xem nguồn" hoặc người dùng hỏi về nguồn */}
      {hasSources && showSources && (
        <div
          data-testid="sources-panel"
          className="rounded-2xl border border-dashed border-[var(--base-border)] bg-[var(--base-page)] p-3 space-y-1.5 text-xs"
        >
          <p className="font-bold text-[var(--base-muted)]">{tr('Mình lấy thông tin từ:')}</p>
          <div className="flex flex-wrap gap-1.5">
            {sources.map((src) => (
              <span
                key={src.document_id}
                className="rounded-full border border-[var(--base-border)] bg-[var(--base-surface)] px-2.5 py-1 font-semibold text-[var(--base-text)]"
              >
                {src.title && src.title !== src.document_id ? src.title : tr('Bài học liên quan')} · {src.level}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Quick replies dưới bong bóng: tối đa 3 chip */}
      {quickReplies.length > 0 && onQuickReply && (
        <div className="flex flex-wrap gap-2 pt-1" role="group" aria-label={tr('Gợi ý hỏi tiếp')}>
          {quickReplies.slice(0, 3).map((qr) => (
            <button
              key={qr.id}
              type="button"
              onClick={() => onQuickReply(qr)}
              className="min-h-11 rounded-full border-2 border-[var(--chat-border)] bg-[var(--chat-soft)] px-3.5 py-1.5 text-xs font-bold text-[var(--chat-strong)] hover:opacity-90"
            >
              {qr.label_vi}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
