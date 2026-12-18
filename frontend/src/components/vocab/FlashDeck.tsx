/** Thẻ lật học từ mới. "Chưa nhớ" thì thẻ quay lại cuối lượt; từ nào cũng được ôn lại vào ngày mai. */
import { useCallback, useEffect, useState } from 'react'
import { RotateCw, Volume2 } from 'lucide-react'
import { api } from '../../api/client'
import { speakEnglish } from '../../lib/speech'
import { POS_LABELS } from '../../lib/vocab'
import type { VocabCard } from '../../types'
import { toUiError } from '../States'
import { ProgressBar } from '../ui'
import { tr } from '../../i18n.ts'

export function FlashDeck({ cards, onDone }: { cards: VocabCard[]; onDone: (words: string[]) => void }) {
  const [queue, setQueue] = useState(cards)
  const [learned, setLearned] = useState<string[]>([])
  const [flipped, setFlipped] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const card = queue[0]

  const answer = useCallback(async (remembered: boolean) => {
    if (!card || busy) return
    setBusy(true)
    setError('')
    try {
      await api.vocabReview({ word: card.word, remembered, submission_key: `${card.word}-${Date.now()}`.slice(-64) })
      setFlipped(false)
      if (!remembered) {
        setQueue((q) => [...q.slice(1), q[0]])
      } else {
        const done = [...learned, card.word]
        setLearned(done)
        setQueue((q) => q.slice(1))
        if (queue.length === 1) onDone(done)
      }
    } catch (caught) {
      setError(toUiError(caught).message)
    } finally {
      setBusy(false)
    }
  }, [card, busy, learned, queue.length, onDone])

  useEffect(() => {
    if (!card) return
    function onKey(e: KeyboardEvent) {
      if (e.altKey || e.ctrlKey || e.metaKey) return
      if (e.code === 'Space') {
        // Phím cách trên một nút đang chọn là bấm nút đó, không phải lật thẻ.
        if (e.target instanceof HTMLElement && e.target.closest('button, a, input')) return
        e.preventDefault()
        setFlipped((f) => !f)
      } else if (flipped && (e.key === '1' || e.key === '2')) {
        e.preventDefault()
        void answer(e.key === '2')
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [card, flipped, answer])

  if (!card) return null
  return (
    <section aria-label={tr('Thẻ từ mới')} className="card space-y-5 p-5 sm:p-6">
      <div className="space-y-2">
        <p className="text-sm font-semibold muted-text">{tr('Từ mới {0}/{1}', learned.length + 1, cards.length)}</p>
        <ProgressBar value={learned.length} max={cards.length} label={tr('Tiến độ học từ mới')} />
      </div>
      <div className="rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-page)] p-5 text-center">
        <p className="font-example break-words text-4xl font-bold text-[var(--base-text)]">{card.word}</p>
        <p className="mt-1 text-sm muted-text">{[POS_LABELS[card.pos], card.level].filter(Boolean).join(' · ')}</p>
        <div className="mt-4 flex flex-wrap justify-center gap-3">
          <button type="button" onClick={() => speakEnglish(card.word)} className="ghost-button"><Volume2 size={18} aria-hidden="true" />{tr('Nghe từ')}</button>
          <button type="button" onClick={() => setFlipped((f) => !f)} aria-expanded={flipped} className="feature-button">
            <RotateCw size={17} aria-hidden="true" />{flipped ? tr('Ẩn nghĩa') : tr('Xem nghĩa')}
          </button>
        </div>
        {flipped && (
          <div className="mt-5 space-y-3 border-t-2 border-[var(--base-border)] pt-4 text-left">
            <p className="text-center text-xl font-bold text-[var(--base-text)]">{card.meaning_vi}</p>
            {card.common_mistake_vi && <p className="text-sm text-[var(--warning-text)]"><strong>{tr('Lưu ý dễ nhầm:')}</strong> {card.common_mistake_vi}</p>}
            {card.examples.length > 0 && (
              <ul className="space-y-2" aria-label={tr('Ví dụ')}>
                {card.examples.map((ex) => (
                  <li key={ex.id} className="rounded-xl bg-[var(--base-surface)] p-3 text-sm">
                    <p className="font-example font-medium text-[var(--base-text)]">{ex.en}</p>
                    {ex.vi && <p className="muted-text">{ex.vi}</p>}
                    {ex.source === 'Tatoeba' && <p className="text-xs muted-text">{tr('Nguồn: Tatoeba')}</p>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
      {error && <p role="alert" className="text-sm font-semibold text-[var(--wrong-text)]">{error}</p>}
      {flipped && (
        <div className="grid grid-cols-2 gap-3">
          <button type="button" disabled={busy} onClick={() => void answer(false)} className="ghost-button">{tr('Chưa nhớ')}</button>
          <button type="button" disabled={busy} onClick={() => void answer(true)} className="feature-button">{tr('Nhớ rồi')}</button>
        </div>
      )}
    </section>
  )
}
