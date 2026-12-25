/**
 * Trình chạy bài tập cho cả 5 dạng cổ điển + 5 dạng trẻ em mới (Tuần 7A & Tuần 12B).
 * Chỉ nhận ĐỀ (không có đáp án). Mọi nội dung hiển thị dạng chữ (React tự escape).
 * Hỗ trợ luồng thử lại 2 lần (`retryHint`), phím tắt 1–9, Enter gửi, focus về ô nhập khi thử lại.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { RotateCcw, Undo2, Volume2 } from 'lucide-react'
import { COPY } from '../copy/vi'
import type { RetryHintState } from '../hooks/useAttemptFlow'
import { answerText, isTypingTarget, optionIndexForKey, remainingTokens, TYPE_HINTS, TYPE_LABELS } from '../lib/exercises'
import { isTopicIconName, TopicBlockSvg } from './buddy/TopicBlockSvg'
import { BrickBadge } from './ui'
import { LessonBuddy } from './MascotSlot'
import type { Exercise } from '../types'
import { tr, uiLanguage } from '../i18n.ts'

// "Đúng" ở nơi khác là "Correct"; riêng câu đúng/sai cần "True".
const TRUE_LABEL = uiLanguage === 'en' ? 'True' : tr('Đúng')

interface Props {
  exercise: Exercise
  disabled?: boolean
  submitting?: boolean
  retryHint?: RetryHintState | null
  focusSignal?: number
  onRetryClick?: () => void
  onSubmit: (answer: string) => void
  onSubmitPayload?: (payload: Record<string, unknown>, label: string) => void
  /** Màn /lesson: hàng nút nộp bài dính ở đáy màn hình. */
  stickyActions?: boolean
}

/** Phương án ngắn (≤ 16 ký tự): 2 cột chữ lớn cả trên điện thoại; dài hơn: 1 cột, từ 640 px mới 2 cột. */
function optionGridClass(options: string[]): string {
  return `option-grid${options.every((o) => o.length <= 16) ? ' option-grid--short' : ''}`
}

function speakEnglish(text: string): boolean {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return false
  try {
    const synth = window.speechSynthesis
    const voices = typeof synth.getVoices === 'function' ? synth.getVoices() : []
    const enVoice = voices.find((v) => v.lang?.toLowerCase().startsWith('en') && v.localService)
      ?? voices.find((v) => v.lang?.toLowerCase().startsWith('en'))
    if (voices.length > 0 && !enVoice) return false
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = 'en-US'
    if (enVoice) utter.voice = enVoice
    synth.cancel()
    synth.speak(utter)
    return true
  } catch {
    return false
  }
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
  stickyActions = false,
}: Props) {
  const { exercise_type: type, prompt } = exercise
  const [text, setText] = useState('')
  const [choice, setChoice] = useState<string | null>(null)
  const [picked, setPicked] = useState<number[]>([])
  // match_pairs state
  const [activeLeft, setActiveLeft] = useState<string | null>(null)
  const [pairs, setPairs] = useState<Record<string, string>>({})
  // fix_the_sentence state
  const [selectedWordIdx, setSelectedWordIdx] = useState<number | null>(null)
  const [replacement, setReplacement] = useState('')
  // listen_choose TTS fallback state
  const [noVoiceFallback, setNoVoiceFallback] = useState(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return true
    const voices = typeof window.speechSynthesis.getVoices === 'function' ? window.speechSynthesis.getVoices() : []
    return voices.length > 0 && !voices.some((v) => v.lang?.toLowerCase().startsWith('en'))
  })

  const [seenHint, setSeenHint] = useState<RetryHintState | null>(null)
  const [sentLabel, setSentLabel] = useState<string | null>(null)
  const formRef = useRef<HTMLFormElement | null>(null)
  const inputRef = useRef<HTMLInputElement | HTMLTextAreaElement | null>(null)

  const options = (Array.isArray(prompt.options) ? prompt.options : []) as string[]
  const tokens = (Array.isArray(prompt.tokens) ? prompt.tokens : []) as string[]
  const leftItems = (Array.isArray(prompt.left) ? prompt.left : []) as string[]
  const rightItems = (Array.isArray(prompt.right) ? prompt.right : []) as string[]
  const iconsMap = (prompt.icons && typeof prompt.icons === 'object' ? prompt.icons : {}) as Record<string, string>
  const fixChoices = (Array.isArray(prompt.choices) ? prompt.choices : []) as string[]

  const isOrderType = type === 'reorder' || type === 'word_order_kids'
  const isChoiceType = type === 'mcq' || type === 'listen_choose'

  let ready = false
  let payload: Record<string, unknown> = {}
  let label = ''

  if (type === 'true_false') {
    ready = choice === 'true' || choice === 'false'
    payload = { text: choice ?? '' }
    label = choice === 'true' ? TRUE_LABEL : choice === 'false' ? tr('Sai') : ''
  } else if (type === 'match_pairs') {
    ready = leftItems.length > 0 && leftItems.every((w) => Boolean(pairs[w]))
    payload = { pairs }
    label = Object.entries(pairs).map(([k, v]) => `${k} → ${v}`).join(', ')
  } else if (type === 'fix_the_sentence') {
    const cleanRep = replacement.trim()
    ready = selectedWordIdx !== null && cleanRep.length > 0
    payload = { selected_index: selectedWordIdx, replacement: cleanRep }
    label = selectedWordIdx !== null ? `${tokens[selectedWordIdx] ?? ''} → ${cleanRep}` : cleanRep
  } else if (isOrderType) {
    const joined = answerText('reorder', { order: picked.map((i) => tokens[i]) })
    ready = joined.length > 0 && picked.length === tokens.length
    payload = { text: joined }
    label = joined
  } else if (isChoiceType) {
    const val = (choice ?? '').trim()
    ready = val.length > 0
    payload = { text: val }
    label = val
  } else {
    const val = answerText(type, { text, choice, order: picked.map((i) => tokens[i]) })
    ready = val.length > 0
    payload = { text: val }
    label = val
  }

  const inputId = `answer-${exercise.exercise_id}`

  useEffect(() => {
    if (!focusSignal) return
    if (inputRef.current) {
      inputRef.current.focus()
    } else {
      const firstControl = formRef.current?.querySelector<HTMLElement>(
        'button[role="radio"], button.token-button, button[data-pair-left], button[data-fix-word], input, textarea',
      )
      firstControl?.focus()
    }
  }, [focusSignal])

  useEffect(() => {
    if (disabled) return
    if (!isChoiceType && type !== 'true_false') return
    const keyOpts = type === 'true_false' ? ['true', 'false'] : options
    function onKey(event: KeyboardEvent) {
      if (event.altKey || event.ctrlKey || event.metaKey || isTypingTarget(event.target)) return
      const index = optionIndexForKey(event.key, keyOpts.length)
      if (index !== null) {
        event.preventDefault()
        setChoice(keyOpts[index])
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [type, isChoiceType, options, disabled])

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!ready || disabled || submitting) return
    setSentLabel(label)
    if (onSubmitPayload) {
      onSubmitPayload(payload, label)
    } else {
      onSubmit(label)
    }
  }

  function handleListen() {
    const speakText = typeof prompt.speak_text === 'string' ? prompt.speak_text : ''
    if (!speakText) return
    const ok = speakEnglish(speakText)
    if (!ok) setNoVoiceFallback(true)
  }

  function pairWithRight(rightVal: string) {
    if (!activeLeft) return
    setPairs((prev) => {
      const next = { ...prev }
      // bỏ ghép cũ nếu nghĩa này đã nối với từ khác
      for (const [k, v] of Object.entries(next)) {
        if (v === rightVal) delete next[k]
      }
      next[activeLeft] = rightVal
      return next
    })
    setActiveLeft(null)
  }

  const usedRights = new Set(Object.values(pairs))

  // V2 mục 6: ở /lesson, gợi ý thử lại hiện trong tấm đáy, nút "Thử lại" đúng chỗ nút Kiểm tra; sửa đáp án thì nút Kiểm tra trở lại.
  if (stickyActions && retryHint && seenHint !== retryHint && label !== sentLabel) setSeenHint(retryHint)
  const sheetOpen = stickyActions && !!retryHint && seenHint !== retryHint
  const retryBanner = retryHint && (
      <div
          role="status"
          aria-live="polite"
          data-testid="retry-hint-banner"
          className={`space-y-2 text-sm ${sheetOpen ? 'min-w-0 flex-1' : 'rounded-2xl border-2 border-[var(--brick-yellow-shadow)] bg-[var(--chat-soft)] px-4 py-3'}`}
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
          {onRetryClick && !stickyActions && (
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
  )

  return (
    <form ref={formRef} onSubmit={submit} className="space-y-5"
      onClick={(e) => { if (sheetOpen && (e.target as HTMLElement).closest('.option-button, .token-button')) setSeenHint(retryHint) }} aria-describedby={`hint-${exercise.exercise_id}`}>
      {!sheetOpen && retryBanner}

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide accent-text">{TYPE_LABELS[type] ?? type}</p>
        <p id={`hint-${exercise.exercise_id}`} className="mt-1 text-sm muted-text">{TYPE_HINTS[type]}</p>
      </div>

      {/* 1. MCQ */}
      {type === 'mcq' && (
        <fieldset disabled={disabled} className="space-y-3">
          <legend className="question-text mb-4">{prompt.question}</legend>
          <div role="radiogroup" aria-label={tr('Các phương án')} className={optionGridClass(options)}>
            {options.map((option, index) => (
              <button key={`${index}-${option}`} type="button" role="radio" aria-checked={choice === option}
                className="option-button" onClick={() => setChoice(option)}>
                <kbd aria-hidden="true">{index + 1}</kbd><span>{option}</span>
              </button>
            ))}
          </div>
        </fieldset>
      )}

      {/* 2. True / False */}
      {type === 'true_false' && (
        <fieldset disabled={disabled} className="space-y-3">
          <legend className="question-text mb-4">
            {typeof prompt.statement === 'string' ? prompt.statement : prompt.sentence}
          </legend>
          <div role="radiogroup" aria-label={tr('Chọn Đúng hoặc Sai')} className="option-grid option-grid--short">
            {[
              { value: 'true', text: TRUE_LABEL },
              { value: 'false', text: tr('Sai') },
            ].map((item, idx) => (
              <button
                key={item.value}
                type="button"
                role="radio"
                aria-checked={choice === item.value}
                className="option-button"
                onClick={() => setChoice(item.value)}
              >
                <kbd aria-hidden="true">{idx + 1}</kbd>
                <span>{item.text}</span>
              </button>
            ))}
          </div>
        </fieldset>
      )}

      {/* 3. Listen & Choose */}
      {type === 'listen_choose' && (
        <fieldset disabled={disabled} className="space-y-4">
          <legend className="question-text mb-3">
            {prompt.question || tr('Nghe và chọn đáp án đúng')}
          </legend>
          <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-[var(--chat-soft)] p-4">
            {isTopicIconName(prompt.svg_icon) && (
              <TopicBlockSvg name={prompt.svg_icon} size={52} label={String(prompt.speak_text ?? prompt.svg_icon)} />
            )}
            <button
              type="button"
              onClick={handleListen}
              className="brick-btn brick-btn--blue inline-flex items-center gap-2 text-sm"
            >
              <Volume2 size={18} aria-hidden="true" />
              {COPY.LISTEN_PLAY}
            </button>
            {noVoiceFallback && typeof prompt.speak_text === 'string' && (
              <p className="text-sm text-[var(--base-text)]" role="note">
                <span className="muted-text">{COPY.LISTEN_NO_VOICE} </span>
                <strong className="font-bold">{prompt.speak_text}</strong>
              </p>
            )}
          </div>
          <div role="radiogroup" aria-label={tr('Các phương án nghe')} className={optionGridClass(options)}>
            {options.map((option, index) => (
              <button key={`${index}-${option}`} type="button" role="radio" aria-checked={choice === option}
                className="option-button" onClick={() => setChoice(option)}>
                <kbd aria-hidden="true">{index + 1}</kbd><span>{option}</span>
              </button>
            ))}
          </div>
        </fieldset>
      )}

      {/* 4. Match Pairs */}
      {type === 'match_pairs' && (
        <div className="space-y-4" role="group" aria-label={tr('Nối cặp từ và nghĩa')}>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <p className="field-label">{tr('Từ tiếng Anh')}</p>
              {leftItems.map((word) => {
                const iconKey = iconsMap[word]
                const paired = pairs[word]
                const isActive = activeLeft === word
                return (
                  <button
                    key={word}
                    type="button"
                    data-pair-left={word}
                    disabled={disabled}
                    aria-pressed={isActive}
                    onClick={() => setActiveLeft(isActive ? null : word)}
                    className={`option-button flex w-full items-center justify-between gap-2 ${
                      isActive ? 'ring-2 ring-[var(--brick-blue)]' : ''
                    }`}
                  >
                    <span className="flex items-center gap-2">
                      {isTopicIconName(iconKey) && <TopicBlockSvg name={iconKey} size={32} label={word} />}
                      <span className="font-bold">{word}</span>
                    </span>
                    {paired && <BrickBadge variant="green">{paired}</BrickBadge>}
                  </button>
                )
              })}
            </div>
            <div className="space-y-2">
              <p className="field-label">{tr('Nghĩa tiếng Việt')}</p>
              {rightItems.map((meaning) => {
                const isUsed = usedRights.has(meaning)
                return (
                  <button
                    key={meaning}
                    type="button"
                    data-pair-right={meaning}
                    disabled={disabled || !activeLeft}
                    onClick={() => pairWithRight(meaning)}
                    className={`option-button w-full text-left ${isUsed ? 'opacity-70' : ''}`}
                  >
                    {meaning}
                  </button>
                )
              })}
            </div>
          </div>
          {Object.keys(pairs).length > 0 && (
            <button type="button" className="ghost-button" disabled={disabled} onClick={() => { setPairs({}); setActiveLeft(null) }}>
              <Undo2 size={15} aria-hidden="true" />{tr('Nối lại từ đầu')}
            </button>
          )}
        </div>
      )}

      {/* 5. Fix the sentence */}
      {type === 'fix_the_sentence' && (
        <div className="space-y-4" role="group" aria-label={tr('Bấm vào từ chưa đúng để sửa')}>
          <div className="flex flex-wrap gap-2 rounded-2xl border-2 border-[var(--fborder)] p-3">
            {tokens.map((tok, idx) => (
              <button
                key={`${idx}-${tok}`}
                type="button"
                data-fix-word={idx}
                disabled={disabled}
                aria-pressed={selectedWordIdx === idx}
                onClick={() => setSelectedWordIdx(idx)}
                className={`token-button ${selectedWordIdx === idx ? 'ring-2 ring-[var(--brick-orange)] font-extrabold' : ''}`}
              >
                {tok}
              </button>
            ))}
          </div>
          {selectedWordIdx !== null && (
            <div className="space-y-2">
              <p className="text-sm font-semibold">
                {tr('Đang sửa từ:')}{' '}<strong className="accent-text">{tokens[selectedWordIdx]}</strong>
              </p>
              {fixChoices.length > 0 && (
                <div className="flex flex-wrap gap-2" role="group" aria-label={tr('Gợi ý từ thay thế')}>
                  {fixChoices.map((c) => (
                    <button
                      key={c}
                      type="button"
                      disabled={disabled}
                      aria-pressed={replacement === c}
                      onClick={() => setReplacement(c)}
                      className="token-button"
                    >
                      {c}
                    </button>
                  ))}
                </div>
              )}
              <label htmlFor={inputId} className="field-label">
                {tr('Từ thay thế đúng')}
                <input
                  ref={(el) => { inputRef.current = el }}
                  id={inputId}
                  className="field-input mt-1"
                  value={replacement}
                  disabled={disabled}
                  maxLength={100}
                  autoComplete="off"
                  spellCheck={false}
                  onChange={(e) => setReplacement(e.target.value)}
                />
              </label>
            </div>
          )}
        </div>
      )}

      {/* 6. Cloze / Error correction / Translate */}
      {(type === 'cloze' || type === 'error_correction' || type === 'translate_vi_en') && (
        <div>
          <p className="question-text">{type === 'translate_vi_en' ? prompt.source_vi : prompt.sentence}</p>
          <label htmlFor={inputId} className="field-label mt-4">
            {type === 'cloze' ? tr('Từ còn thiếu') : type === 'error_correction' ? tr('Câu đã sửa') : tr('Bản dịch tiếng Anh')}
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

      {/* 7. Reorder & Word Order Kids */}
      {isOrderType && (
        <div className="space-y-4">
          {typeof prompt.hint_vi === 'string' && prompt.hint_vi && (
            <p className="text-sm font-medium text-[var(--base-text)]">{prompt.hint_vi}</p>
          )}
          <div>
            <p className="field-label">{tr('Câu của bạn')}</p>
            <div aria-live="polite" className="mt-2 flex min-h-14 flex-wrap gap-2 rounded-2xl border-2 border-dashed border-[var(--fborder)] p-2">
              {picked.length === 0 && <span className="self-center px-2 text-sm muted-text">{tr('Bấm các từ bên dưới theo đúng thứ tự.')}</span>}
              {picked.map((tokenIndex, position) => (
                <button key={`p-${tokenIndex}`} type="button" className="token-button" disabled={disabled}
                  aria-label={tr('Bỏ từ "{0}" ở vị trí {1}', tokens[tokenIndex], position + 1)}
                  onClick={() => setPicked((list) => list.filter((i) => i !== tokenIndex))}>{tokens[tokenIndex]}</button>
              ))}
            </div>
          </div>
          <div>
            <p className="field-label">{tr('Các từ')}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {remainingTokens(tokens, picked).map(({ token, index }) => (
                <button key={`t-${index}`} type="button" className="token-button" disabled={disabled}
                  onClick={() => setPicked((list) => [...list, index])}>{token}</button>
              ))}
            </div>
          </div>
          {picked.length > 0 && (
            <button type="button" className="ghost-button" disabled={disabled} onClick={() => setPicked([])}>
              <Undo2 size={15} aria-hidden="true" />{tr('Xếp lại từ đầu')}
            </button>
          )}
        </div>
      )}

      {stickyActions && !sheetOpen && <LessonBuddy mood={retryHint ? 'sad' : 'neutral'} />}
      {sheetOpen ? (
        <div className="lesson-feedback lesson-feedback--wrong" data-testid="retry-sheet">
          <div className="flex min-w-0 flex-1 items-center gap-3"><LessonBuddy mood="sad" size={72} />{retryBanner}</div>
          <button type="button" className="feature-button lesson-main-button" onClick={() => { setSeenHint(retryHint); onRetryClick?.() }}>
            <RotateCcw size={16} aria-hidden="true" />{COPY.RETRY_BTN}
          </button>
        </div>
      ) : (
        <div className={`flex flex-wrap items-center gap-3${stickyActions ? ' lesson-sticky-actions' : ''}`}>
          <button type="submit" className={`feature-button${stickyActions ? ' lesson-main-button' : ''}`} disabled={!ready || disabled || submitting}>
            {submitting ? tr('Đang chấm…') : tr('Kiểm tra')}
          </button>
          <span className="enter-hint text-xs muted-text">{tr('Phím')}{' '}<kbd>Enter</kbd>{' '}{tr('để nộp')}</span>
        </div>
      )}
    </form>
  )
}
