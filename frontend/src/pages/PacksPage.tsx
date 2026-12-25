/** Tuần 10 (C4): Gói bài ngắn (danh sách, trang đọc kèm nghe + dịch + từ mới + quiz, và phiếu in @media print). */
import { messageForError } from '../lib/apiErrors'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BookOpen, Eye, EyeOff, Printer, Volume2 } from 'lucide-react'
import { api } from '../api/client'
import { COPY } from '../copy/vi'
import { speakEnglish } from '../lib/speech'
import type { StoryPackDetail, StoryPackSummary, StoryQuizResult } from '../types'
import { SaveWordButton } from '../components/vocab/SaveWordButton'
import { tr } from '../i18n.ts'

export function PacksListPage() {
  const [packs, setPacks] = useState<StoryPackSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api.listPacks()
      .then(setPacks)
      .catch((err) => setError(messageForError(err, tr('Chưa tải được danh sách gói bài ngắn.'))))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div data-feature="learn" className="mx-auto max-w-4xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight strong-text">{tr('Gói bài ngắn (truyện & hội thoại)')}</h1>
          <p className="text-sm muted-text">{tr('Nghe từng câu, bật/tắt bản dịch Việt, học từ mới, làm 3 câu đố và in phiếu bài.')}</p>
        </div>
        <Link to="/learn" className="secondary-button min-h-12">{tr('Về Bài tập')}</Link>
      </header>

      {loading && <p className="text-sm muted-text">{tr('Đang tải gói bài…')}</p>}
      {error && <p role="alert" className="text-sm text-[var(--wrong-text)]">{error}</p>}
      {!loading && packs.length === 0 && (
        <div className="brick-card p-6 text-center">
          <p className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.CONTENT_PREPARING}</p>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        {packs.map((p) => (
          <article key={p.id} className="brick-card flex flex-col justify-between gap-3 p-5">
            <div>
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="rounded-full bg-[var(--chat-soft)] px-2.5 py-0.5 font-extrabold text-[var(--chat-strong)]">{p.level}</span>
              </div>
              <h2 className="mt-2 text-lg font-semibold strong-text">{p.title}</h2>
              <p className="mt-1 text-xs muted-text">{tr('{0} từ · {1} từ mới', p.word_count, p.new_words_count)}</p>
            </div>
            <div className="flex gap-2">
              <Link to={`/packs/${encodeURIComponent(p.id)}`} className="feature-button min-h-12 flex-1 justify-center gap-2">
                <BookOpen size={16} aria-hidden="true" />{' '}{tr('Đọc & Làm bài')}
              </Link>
              <Link to={`/packs/${encodeURIComponent(p.id)}/print`} className="secondary-button min-h-12 gap-1.5">
                <Printer size={16} aria-hidden="true" /> In
              </Link>
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}

export function PackDetailPage() {
  const { packId = '' } = useParams()
  const [pack, setPack] = useState<StoryPackDetail | null>(null)
  const [showVi, setShowVi] = useState(true)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [quizResult, setQuizResult] = useState<StoryQuizResult | null>(null)
  const [savedErrs, setSavedErrs] = useState<Record<string, boolean>>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.getPack(packId)
      .then(setPack)
      .catch((err) => setError(messageForError(err, tr('Không tìm thấy gói bài ngắn.'))))
  }, [packId])

  async function submitQuiz(event: FormEvent) {
    event.preventDefault()
    if (!pack || busy) return
    setBusy(true)
    setError('')
    try {
      setQuizResult(await api.submitPackQuiz(pack.id, answers))
    } catch (err) {
      setError(messageForError(err, tr('Chưa nộp được bài đố.')))
    } finally {
      setBusy(false)
    }
  }

  async function saveSuggestedError(qid: string, errorType: string) {
    if (savedErrs[qid]) return
    try {
      await api.saveAnalysisError({ error_type: errorType, document_id: null })
      setSavedErrs((prev) => ({ ...prev, [qid]: true }))
    } catch {
      // bỏ qua im lặng nếu đã lỗi mạng
    }
  }

  if (error) return <p role="alert" className="mx-auto max-w-3xl p-6 text-sm text-[var(--wrong-text)]">{error}</p>
  if (!pack) return <p className="mx-auto max-w-3xl p-6 text-sm muted-text">{tr('Đang tải gói bài…')}</p>

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-[var(--warning-text)]">{pack.level} · {pack.label}</p>
          <h1 className="mt-1 text-2xl font-semibold strong-text">{pack.title}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => setShowVi((v) => !v)} className="secondary-button min-h-12 gap-1.5">
            {showVi ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
            {showVi ? tr('Ẩn dịch Việt') : tr('Hiện dịch Việt')}
          </button>
          <Link to={`/packs/${encodeURIComponent(pack.id)}/print`} className="secondary-button min-h-12 gap-1.5">
            <Printer size={16} aria-hidden="true" />{' '}{tr('In phiếu bài')}
          </Link>
        </div>
      </header>

      <section aria-label={tr('Bản chép lời')} className="card space-y-3 p-5">
        <h2 className="text-base font-semibold strong-text">{tr('Bản đọc từng câu')}</h2>
        <ul className="space-y-2.5">
          {pack.sentences.map((s, idx) => (
            <li key={idx} className="flex items-start gap-3 rounded-xl bg-[var(--base-page)] p-3">
              <button type="button" onClick={() => speakEnglish(s.en)} className="secondary-button min-h-12 shrink-0 px-3" aria-label={tr('Nghe câu {0}', idx + 1)}>
                <Volume2 size={16} aria-hidden="true" />
              </button>
              <div className="min-w-0">
                <p className="font-medium text-[var(--base-text)]">{s.en}</p>
                {showVi && <p className="mt-1 text-xs text-[var(--base-muted)]">{s.vi}</p>}
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section aria-label={tr('Từ mới')} className="card space-y-3 p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold strong-text">{tr('Từ mới trong bài')}</h2>
          <Link to="/vocab?tab=mine" className="-my-2.5 inline-flex min-h-11 shrink-0 items-center text-xs font-semibold accent-text hover:underline">{tr('Mở Từ vựng →')}</Link>
        </div>
        <ul className="grid gap-2 sm:grid-cols-2">
          {pack.new_words.map((nw, i) => (
            <li key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--base-border)] px-3 py-2 text-sm">
              <span><strong>{nw.word}</strong> — {nw.meaning_vi}</span>
              <span className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => speakEnglish(nw.word)} className="ghost-button" aria-label={tr('Nghe từ {0}', nw.word)}>
                  <Volume2 size={15} aria-hidden="true" />
                </button>
                <SaveWordButton word={nw.word} meaning={nw.meaning_vi} />
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section aria-label={tr('Bài đố 3 câu')} className="card space-y-4 p-5">
        <h2 className="text-base font-semibold strong-text">{tr('Bài đố nhanh (3 câu)')}</h2>
        <form onSubmit={submitQuiz} className="space-y-4">
          {pack.quizzes.map((q, idx) => (
            <fieldset key={q.id} className="space-y-2 rounded-xl border border-[var(--base-border)] p-3">
              <legend className="px-1 text-sm font-semibold">{idx + 1}. {q.question}</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {q.options.map((opt) => (
                  <label key={opt} className="flex min-h-12 cursor-pointer items-center gap-2 rounded-lg bg-[var(--base-page)] px-3 py-2 text-sm">
                    <input type="radio" name={q.id} value={opt} checked={answers[q.id] === opt} onChange={() => setAnswers((a) => ({ ...a, [q.id]: opt }))} />
                    <span>{opt}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
          <button type="submit" disabled={busy || Object.keys(answers).length < pack.quizzes.length} className="primary-button min-h-12">
            {busy ? tr('Đang chấm…') : tr('Nộp bài đố')}
          </button>
        </form>

        {quizResult && (
          <div className="space-y-2 rounded-xl bg-[var(--base-page)] p-4 text-sm">
            <p className="font-semibold strong-text">{tr('Kết quả: {0}/{1} câu đúng', quizResult.correct_count, quizResult.total_questions)}</p>
            {quizResult.results.map((r) => (
              <div key={r.question_id} className="rounded-lg bg-[var(--base-surface)] p-2.5 text-xs">
                <p className={r.is_correct ? 'font-semibold text-[var(--chat-accent)]' : 'font-semibold text-[var(--wrong-text)]'}>
                  {r.is_correct ? tr('✓ Đúng') : tr('✗ Chưa đúng (đáp án: {0})', r.correct_answer)}
                </p>
                <p className="mt-0.5 text-[var(--base-text)]">{r.explanation_vi}</p>
                {!r.is_correct && r.suggested_error_type && (
                  <button type="button" disabled={Boolean(savedErrs[r.question_id])} onClick={() => void saveSuggestedError(r.question_id, r.suggested_error_type!)}
                    className="mt-1.5 rounded-lg border border-[var(--chat-border)] px-2.5 py-1 text-[11px] font-medium text-[var(--chat-accent)]">
                    {savedErrs[r.question_id] ? tr('Đã lưu sổ lỗi') : tr('Lưu lỗi vào sổ lỗi')}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

/** Phiếu bài in được (CSS @media print, KHÔNG thư viện, KHÔNG inline script). */
export function PackPrintPage() {
  const { packId = '' } = useParams()
  const [pack, setPack] = useState<StoryPackDetail | null>(null)

  useEffect(() => {
    api.getPack(packId).then(setPack).catch(() => setPack(null))
  }, [packId])

  if (!pack) return <p className="p-6 text-sm muted-text">{tr('Đang chuẩn bị phiếu bài…')}</p>

  return (
    <div className="mx-auto max-w-3xl bg-white p-6 text-black print:p-0">
      <div className="mb-4 flex items-center justify-between print:hidden">
        <Link to={`/packs/${encodeURIComponent(pack.id)}`} className="secondary-button">{tr('← Quay lại')}</Link>
        <button type="button" onClick={() => window.print()} className="primary-button gap-2">
          <Printer size={16} aria-hidden="true" />{' '}{tr('In phiếu bài')}
        </button>
      </div>
      <h1 className="text-2xl font-bold">{pack.title}</h1>
      <p className="mt-1 text-xs">{tr('Trình độ: {0} · Trạng thái: {1}', pack.level, pack.label)}</p>
      <hr className="my-4" />
      <h2 className="text-base font-bold">{tr('1. Bài đọc')}</h2>
      <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm">
        {pack.sentences.map((s, i) => (
          <li key={i}>
            <p>{s.en}</p>
            <p className="text-xs text-gray-600">{s.vi}</p>
          </li>
        ))}
      </ol>
      <h2 className="mt-5 text-base font-bold">{tr('2. Từ mới')}</h2>
      <ul className="mt-2 list-disc pl-5 text-sm">
        {pack.new_words.map((w, i) => <li key={i}><strong>{w.word}</strong>: {w.meaning_vi}</li>)}
      </ul>
      <h2 className="mt-5 text-base font-bold">{tr('3. Câu hỏi trắc nghiệm')}</h2>
      <ol className="mt-2 list-decimal space-y-2 pl-5 text-sm">
        {pack.quizzes.map((q) => (
          <li key={q.id}>
            <p className="font-medium">{q.question}</p>
            <p className="text-xs">{q.options.map((o, idx) => `${String.fromCharCode(65 + idx)}. ${o}`).join('   ')}</p>
          </li>
        ))}
      </ol>
    </div>
  )
}
