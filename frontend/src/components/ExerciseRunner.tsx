/**
 * Trình chạy bài tập cho cả 5 dạng (Tuần 7A). Chỉ nhận ĐỀ (không có đáp án); gửi câu trả lời dạng chuỗi lên trang cha.
 * Mọi nội dung đề hiển thị dưới dạng chữ (React tự escape) — không dùng HTML.
 * Phím tắt: 1–9 chọn phương án trắc nghiệm; Enter nộp bài (trong ô nhập dùng Enter của form).
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { RotateCcw, Send, Undo2 } from 'lucide-react'
import { COPY } from '../copy/vi'
import type { RetryHintState } from '../hooks/useAttemptFlow'
import { answerText, isTypingTarget, optionIndexForKey, remainingTokens, TYPE_HINTS, TYPE_LABELS } from '../lib/exercises'
import { BrickBadge } from './ui'
import type { Exercise } from '../types'

interface Props {
  exercise: Exercise
  disabled?: boolean
  submitting?: boolean
  retryHint?: RetryHintState | null
  focusSignal?: number
  onRetryClick?: () => void
  onSubmit: (answer: string) => void
  onSubmitPayload?: (payload: Record<string, unknown>, label: string) => void
}

export function ExerciseRunner({
  exercise,
  disabled = false,
  submitting = false,
  retryHint = null,
  focusSignal = 0,
  onRetryClick,
  onSubmit,
  onSubmitPayload,
}: Props) {
  const { exercise_type: type, prompt } = exercise
  const [text, setText] = useState('')
  const [choice, setChoice] = useState<string | null>(null)
  const [picked, setPicked] = useState<number[]>([])
  const formRef = useRef<HTMLFormElement | null>(null)
  const inputRef = useRef<HTMLInputElement | HTMLTextAreaElement | null>(null)
  const options = prompt.options ?? []
  const tokens = prompt.tokens ?? []
  const answer = answerText(type, { text, choice, order: picked.map((i) => tokens[i]) })
  const ready = answer.length > 0 && (type !== 'reorder' || picked.length === tokens.length)
  const inputId = `answer-${exercise.exercise_id}`

  // Khi người học bấm "Thử lại", đưa focus về ô nhập / nút chọn đầu tiên
  useEffect(() => {
    if (!focusSignal) return
    if (inputRef.current) {
      inputRef.current.focus()
    } else {
      const firstControl = formRef.current?.querySelector<HTMLElement>('button[role="radio"], button.token-button, input, textarea')
      firstControl?.focus()
    }
  }, [focusSignal])

  useEffect(() => {
    if (type !== 'mcq' || disabled) return
    function onKey(event: KeyboardEvent) {
      if (event.altKey || event.ctrlKey || event.metaKey || isTypingTarget(event.target)) return
      const index = optionIndexForKey(event.key, options.length)
      if (index !== null) {
        event.preventDefault()
        setChoice(options[index])
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [type, options, disabled])

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!ready || disabled || submitting) return
    if (onSubmitPayload) {
      onSubmitPayload({ text: answer }, answer)
    } else {
      onSubmit(answer)
    }
  }

  return (
    <form ref={formRef} onSubmit={submit} className="space-y-5" aria-describedby={`hint-${exercise.exercise_id}`}>
      {retryHint && (
        <div
          role="status"
          aria-live="polite"
          data-testid="retry-hint-banner"
          className="space-y-2 rounded-2xl border-2 border-[var(--brick-yellow-shadow)] bg-[var(--chat-soft)] px-4 py-3 text-sm"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-bold text-[var(--base-text)]">{COPY.TRY_AGAIN_GENTLE}</p>
            <div className="flex items-center gap-2">
              <BrickBadge variant="yellow">
                {retryHint.hintLevel >= 2 ? COPY.RETRY_HINT_L2_BADGE : COPY.RETRY_HINT_L1_BADGE}
              </BrickBadge>
              <span className="text-xs font-bold text-[var(--base-muted)]">
                {COPY.RETRY_LEFT(retryHint.retriesLeft)}
              </span>
            </div>
          </div>
          {retryHint.hintVi && <p className="text-[var(--base-text)]">{retryHint.hintVi}</p>}
          {onRetryClick && (
            <button
              type="button"
              onClick={onRetryClick}
              className="ghost-button inline-flex items-center gap-1.5 text-xs font-semibold"
            >
              <RotateCcw size={14} aria-hidden="true" />
              {COPY.RETRY_BTN}
            </button>
          )}
        </div>
      )}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide accent-text">{TYPE_LABELS[type] ?? type}</p>
        <p id={`hint-${exercise.exercise_id}`} className="mt-1 text-sm muted-text">{TYPE_HINTS[type]}</p>
      </div>

      {type === 'mcq' && (
        <fieldset disabled={disabled} className="space-y-3">
          <legend className="mb-3 text-lg font-semibold leading-relaxed">{prompt.question}</legend>
          <div role="radiogroup" aria-label="Các phương án" className="grid gap-2 sm:grid-cols-2">
            {options.map((option, index) => (
              <button key={`${index}-${option}`} type="button" role="radio" aria-checked={choice === option}
                className="option-button" onClick={() => setChoice(option)}>
                <kbd aria-hidden="true">{index + 1}</kbd><span>{option}</span>
              </button>
            ))}
          </div>
        </fieldset>
      )}

      {(type === 'cloze' || type === 'error_correction' || type === 'translate_vi_en') && (
        <div>
          <p className="text-lg font-semibold leading-relaxed">{type === 'translate_vi_en' ? prompt.source_vi : prompt.sentence}</p>
          <label htmlFor={inputId} className="field-label mt-4">
            {type === 'cloze' ? 'Từ còn thiếu' : type === 'error_correction' ? 'Câu đã sửa' : 'Bản dịch tiếng Anh'}
          </label>
          {type === 'cloze'
            ? <input ref={(el) => { inputRef.current = el }} id={inputId} className="field-input" value={text} disabled={disabled} maxLength={500} autoComplete="off" autoCapitalize="off" spellCheck={false}
                onChange={(e) => setText(e.target.value)} />
            : <textarea ref={(el) => { inputRef.current = el }} id={inputId} className="field-input min-h-24" value={text} disabled={disabled} maxLength={500} spellCheck={false}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); e.currentTarget.form?.requestSubmit() }
                }} />}
        </div>
      )}

      {type === 'reorder' && (
        <div className="space-y-4">
          <div>
            <p className="field-label">Câu của bạn</p>
            <div aria-live="polite" className="mt-2 flex min-h-14 flex-wrap gap-2 rounded-2xl border-2 border-dashed border-[var(--fborder)] p-2">
              {picked.length === 0 && <span className="self-center px-2 text-sm muted-text">Bấm các từ bên dưới theo đúng thứ tự.</span>}
              {picked.map((tokenIndex, position) => (
                <button key={`p-${tokenIndex}`} type="button" className="token-button" disabled={disabled}
                  aria-label={`Bỏ từ "${tokens[tokenIndex]}" ở vị trí ${position + 1}`}
                  onClick={() => setPicked((list) => list.filter((i) => i !== tokenIndex))}>{tokens[tokenIndex]}</button>
              ))}
            </div>
          </div>
          <div>
            <p className="field-label">Các từ</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {remainingTokens(tokens, picked).map(({ token, index }) => (
                <button key={`t-${index}`} type="button" className="token-button" disabled={disabled}
                  onClick={() => setPicked((list) => [...list, index])}>{token}</button>
              ))}
            </div>
          </div>
          {picked.length > 0 && (
            <button type="button" className="ghost-button" disabled={disabled} onClick={() => setPicked([])}>
              <Undo2 size={15} aria-hidden="true" />Xếp lại từ đầu
            </button>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" className="feature-button" disabled={!ready || disabled || submitting}>
          <Send size={16} aria-hidden="true" />{submitting ? 'Đang chấm…' : 'Nộp bài'}
        </button>
        <span className="text-xs muted-text">Phím <kbd>Enter</kbd> để nộp</span>
      </div>
    </form>
  )
}
