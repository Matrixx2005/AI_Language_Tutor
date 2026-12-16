/** Tuần 10 (C2): Tab Từ vựng trong Ôn tập — thẻ lật Leitner, nghe phát âm, ví dụ Tatoeba, phím tắt, chạm ≥ 48px. */
import { useCallback, useEffect, useState } from 'react'
import { RotateCw, Volume2 } from 'lucide-react'
import { api } from '../api/client'
import { COPY } from '../copy/vi'
import { speakEnglish } from '../lib/speech'
import { mergeVocabCards } from '../lib/vocabCards'
import type { VocabCard, VocabSummary } from '../types'
import { tr } from '../i18n.ts'

/** Từ loại trong danh sách từ (viết tắt tiếng Anh) → tên hiển thị. */
const POS_LABELS: Record<string, string> = {
  noun: tr('danh từ'), verb: tr('động từ'), adj: tr('tính từ'), adv: tr('trạng từ'), prep: tr('giới từ'), pron: tr('đại từ'), det: tr('từ hạn định'), conj: tr('liên từ'),
}

export function VocabDeck() {
  const [cards, setCards] = useState<VocabCard[]>([])
  const [summary, setSummary] = useState<VocabSummary | null>(null)
  const [index, setIndex] = useState(0)
  const [flipped, setFlipped] = useState(false)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setNotice('')
    try {
      const [due, fresh, sum] = await Promise.all([api.vocabDue(20), api.vocabNew(), api.vocabSummary()])
      setCards(mergeVocabCards(due, fresh))
      setSummary(sum)
      setIndex(0)
      setFlipped(false)
    } catch (err) {
      setNotice(err instanceof Error ? err.message : tr('Chưa tải được thẻ từ vựng.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  const current = cards[index]

  const submitAnswer = useCallback(async (remembered: boolean) => {
    if (!current || busy) return
    setBusy(true)
    try {
      const key = `${current.word}-${Date.now()}`
      await api.vocabReview({ word: current.word, remembered, submission_key: key })
      setFlipped(false)
      setIndex((i) => i + 1)
      setSummary(await api.vocabSummary())
    } catch (err) {
      setNotice(err instanceof Error ? err.message : tr('Chưa lưu được tiến độ từ vựng.'))
    } finally {
      setBusy(false)
    }
  }, [current, busy])

  useEffect(() => {
    if (!current) return
    function onKey(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return
      if (e.code === 'Space') { e.preventDefault(); setFlipped((f) => !f) }
      else if (flipped && e.key === '1') { e.preventDefault(); void submitAnswer(false) }
      else if (flipped && e.key === '2') { e.preventDefault(); void submitAnswer(true) }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [current, flipped, submitAnswer])

  if (loading) return <p className="py-6 text-sm muted-text">{tr('Đang tải thẻ từ vựng…')}</p>

  return (
    <section aria-label={tr('Thẻ từ vựng')} className="space-y-4">
      {summary && (
        <dl className="grid grid-cols-3 gap-3 text-center">
          {[
            [tr('Đã bắt đầu'), summary.total_started],
            [tr('Đã thuộc'), summary.mastered],
            [tr('Đến hạn hôm nay'), summary.due_today],
          ].map(([label, val]) => (
            <div key={String(label)} className="feature-card px-3 py-3">
              <dt className="text-xs muted-text">{label}</dt>
              <dd className="text-xl font-semibold strong-text">{val}</dd>
            </div>
          ))}
        </dl>
      )}

      {notice && <p role="alert" className="text-sm text-[var(--wrong-text)]">{notice}</p>}

      {!current ? (
        <div className="brick-card space-y-3 p-6 text-center">
          <p className="font-display text-lg font-extrabold text-[var(--base-text)]">
            {cards.length > 0
              ? tr('Bạn đã học hết thẻ từ vựng trong phiên này!')
              : summary && (summary.new_today ?? 0) >= summary.daily_new_limit
                ? COPY.VOCAB_DAILY_DONE(summary.daily_new_limit)
                : COPY.CONTENT_PREPARING}
          </p>
          <button type="button" onClick={load} className="brick-btn brick-btn--blue">{tr('Tải lại danh sách')}</button>
        </div>
      ) : (
        <div className="card space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs muted-text">
            <span>{tr('Thẻ {0}/{1} · Mức {2} (xấp xỉ NGSL #{3})', index + 1, cards.length, current.level, current.ngsl_rank)}</span>
          </div>

          <div className="rounded-2xl border border-[var(--base-border)] bg-[var(--base-page)] p-6 text-center">
            <p className="text-3xl font-bold tracking-tight strong-text">{current.word}</p>
            {current.pos && <p className="mt-1 text-xs uppercase tracking-wide muted-text">{POS_LABELS[current.pos] ?? current.pos}</p>}
            <div className="mt-4 flex flex-wrap justify-center gap-3">
              <button type="button" onClick={() => speakEnglish(current.word)} className="secondary-button min-h-12 gap-2">
                <Volume2 size={17} aria-hidden="true" />{' '}{tr('Nghe từ')}
              </button>
              <button type="button" onClick={() => setFlipped((f) => !f)} className="feature-button min-h-12 gap-2">
                <RotateCw size={16} aria-hidden="true" /> {flipped ? tr('Ẩn nghĩa') : tr('Lật xem nghĩa (Space)')}
              </button>
            </div>

            {flipped && (
              <div className="mt-5 space-y-3 border-t border-[var(--base-border)] pt-4 text-left text-sm">
                <p><strong>{tr('Nghĩa tiếng Việt:')}</strong> {current.meaning_vi || tr('Chưa có nghĩa tiếng Việt (xem ví dụ bên dưới).')}</p>
                {current.common_mistake_vi && <p className="text-xs text-[var(--warning-text)]"><strong>{tr('Lưu ý dễ nhầm:')}</strong> {current.common_mistake_vi}</p>}
                {current.examples.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="text-xs font-semibold text-[var(--chat-accent)]">{tr('Ví dụ (nguồn: Tatoeba):')}</p>
                    <ul className="space-y-1 text-xs">
                      {current.examples.map((ex) => (
                        <li key={ex.id} className="rounded-lg bg-[var(--base-surface)] p-2">
                          <span className="font-medium">{ex.en}</span> — <span className="text-[var(--base-muted)]">{ex.vi}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>

          {flipped && (
            <div className="grid grid-cols-2 gap-3">
              <button type="button" disabled={busy} onClick={() => void submitAnswer(false)} className="secondary-button min-h-12">
                {tr('Chưa nhớ (1)')}
              </button>
              <button type="button" disabled={busy} onClick={() => void submitAnswer(true)} className="primary-button min-h-12">
                {tr('Nhớ rồi (2)')}
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
