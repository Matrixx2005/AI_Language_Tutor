/** Một câu hỏi từ vựng: chọn đáp án hoặc gõ từ, rồi xem kết quả kèm ví dụ. */
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { CheckCircle2, Volume2, XCircle } from 'lucide-react'
import { api } from '../../api/client'
import { speakEnglish } from '../../lib/speech'
import { shuffle } from '../../lib/vocab'
import type { VocabAnswerResult, VocabQuestion } from '../../types'
import { toUiError } from '../States'
import { tr } from '../../i18n.ts'

/** Không tự phát âm: người học bấm nghe. Máy không có giọng đọc thì hiện nghĩa để vẫn làm được. */
function ListenPrompt({ question }: { question: VocabQuestion }) {
  const [showMeaning, setShowMeaning] = useState(false)
  return (
    <div className="space-y-3 text-center">
      <button type="button" onClick={() => { if (!speakEnglish(question.speak ?? '')) setShowMeaning(true) }} className="feature-button px-8 py-4">
        <Volume2 size={24} aria-hidden="true" />{tr('Nghe từ')}
      </button>
      {showMeaning
        ? <p className="text-xl font-bold text-[var(--base-text)]">{question.text}</p>
        : <p><button type="button" onClick={() => setShowMeaning(true)} className="min-h-12 px-3 text-sm font-semibold accent-text underline">{tr('Không nghe được? Xem nghĩa')}</button></p>}
    </div>
  )
}

export function AnswerCard({ quizId, question, onNext }: { quizId: string; question: VocabQuestion; onNext: (result: VocabAnswerResult) => void }) {
  const [options] = useState(() => shuffle(question.options ?? []))
  const [text, setText] = useState('')
  const [chosen, setChosen] = useState<string | null>(null)
  const [near, setNear] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<VocabAnswerResult | null>(null)
  const input = useRef<HTMLInputElement | null>(null)

  const send = useCallback(async (answer: string) => {
    if (busy || result) return
    setBusy(true)
    setError('')
    try {
      const graded = await api.vocabAnswer(quizId, question.id, answer)
      if (graded.final) {
        setChosen(answer)
        setResult(graded)
      } else {
        setNear(true)
        input.current?.focus()
      }
    } catch (caught) {
      setError(toUiError(caught).message)
    } finally {
      setBusy(false)
    }
  }, [busy, result, quizId, question.id])

  useEffect(() => {
    if (!options.length || result) return
    function onKey(e: KeyboardEvent) {
      const option = options[Number(e.key) - 1]
      if (!option || e.altKey || e.ctrlKey || e.metaKey) return
      e.preventDefault()
      void send(option.id)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [options, result, send])

  function submit(event: FormEvent) {
    event.preventDefault()
    if (text.trim()) void send(text)
  }

  return (
    <div className="space-y-5">
      {question.speak && <ListenPrompt question={question} />}
      {question.sentence && (
        <div className="rounded-2xl bg-[var(--base-page)] p-4">
          <p className="font-example text-xl font-medium leading-relaxed text-[var(--base-text)]">{question.sentence}</p>
          {question.sentence_vi && <p className="mt-1 muted-text">{question.sentence_vi}</p>}
        </div>
      )}
      {question.text && !question.speak && <p className="break-words rounded-2xl bg-[var(--base-page)] p-4 text-center font-example text-2xl font-bold text-[var(--base-text)]">{question.text}</p>}

      {options.length > 0 ? (
        <ul className="grid gap-3 sm:grid-cols-2" aria-label={tr('Các lựa chọn')}>
          {options.map((o, i) => {
            const right = result !== null && o.id === result.answer_id
            const wrong = result?.status === 'wrong' && o.id === chosen
            return (
              <li key={o.id}>
                <button type="button" disabled={busy || result !== null} onClick={() => void send(o.id)}
                  className={`option-button ${right ? 'status-correct' : wrong ? 'status-wrong' : ''}`}>
                  <kbd aria-hidden="true">{i + 1}</kbd><span className="min-w-0 break-words font-semibold">{o.text}</span>
                  {right && <CheckCircle2 size={20} aria-hidden="true" className="ml-auto shrink-0" />}
                  {wrong && <XCircle size={20} aria-hidden="true" className="ml-auto shrink-0" />}
                </button>
              </li>
            )
          })}
        </ul>
      ) : (
        <form onSubmit={submit} className="space-y-3">
          <label className="field-label">{tr('Từ tiếng Anh')}
            <input ref={input} className="field-input font-example text-lg" value={text} onChange={(e) => setText(e.target.value)} readOnly={result !== null}
              maxLength={64} autoFocus autoCapitalize="none" autoComplete="off" autoCorrect="off" spellCheck={false} />
          </label>
          {question.hint && <p className="text-sm muted-text">{tr('Gợi ý:')} <span className="font-example text-base font-bold tracking-wider text-[var(--base-text)]">{question.hint}</span></p>}
          {near && !result && <p role="status" className="rounded-xl px-3 py-2 text-sm font-semibold status-warning">{tr('Gần đúng rồi! Xem lại chính tả và gõ lại một lần nữa nhé.')}</p>}
          {!result && <button type="submit" disabled={busy || !text.trim()} className="feature-button w-full sm:w-auto">{tr('Kiểm tra')}</button>}
        </form>
      )}

      {error && <p role="alert" className="text-sm font-semibold text-[var(--wrong-text)]">{error}</p>}
      {result && <Feedback result={result} onNext={() => onNext(result)} />}
    </div>
  )
}

function Feedback({ result, onNext }: { result: VocabAnswerResult; onNext: () => void }) {
  const { word, status } = result
  const title = status === 'correct' ? tr('Đúng rồi!') : status === 'near' ? tr('Gần đúng, chỉ lệch chính tả một chút.') : tr('Chưa đúng, mình xem lại nhé.')
  return (
    <div className={`space-y-3 rounded-2xl p-4 ${status === 'correct' ? 'status-correct' : status === 'near' ? 'status-warning' : 'status-wrong'}`}>
      <p role="status" className="font-display text-lg font-extrabold">{title}</p>
      {word && (
        <div className="flex items-start gap-3 rounded-xl bg-[var(--base-surface)] p-3 text-[var(--base-text)]">
          <button type="button" onClick={() => speakEnglish(word.word)} aria-label={tr('Nghe từ {0}', word.word)}
            className="grid size-12 shrink-0 place-items-center rounded-xl border-2 border-[var(--fborder)] bg-[var(--soft)] text-[var(--strong)]">
            <Volume2 size={20} aria-hidden="true" />
          </button>
          <div className="min-w-0">
            <p><strong className="font-example text-lg">{word.word}</strong> – {word.meaning_vi}</p>
            {word.example && <p className="text-sm muted-text"><span className="font-example">{word.example.en}</span>{word.example.vi && ` – ${word.example.vi}`}</p>}
          </div>
        </div>
      )}
      <button type="button" autoFocus onClick={onNext} className="feature-button w-full">{tr('Tiếp tục')}</button>
    </div>
  )
}
