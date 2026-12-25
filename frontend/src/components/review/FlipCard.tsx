/** Thẻ lật từ vựng: mặt trước là từ, "Lật thẻ" (Enter/Space) mở nghĩa, lưu ý, ví dụ; rồi tự đánh giá bằng 3 nút (phím 1/2/3). */
import { useEffect, useRef, useState } from 'react'
import { RotateCw, Volume2 } from 'lucide-react'
import { isTrial, type Rating } from '../../lib/reviewSession'
import { speakEnglish } from '../../lib/speech'
import { POS_LABELS } from '../../lib/vocab'
import type { VocabCard } from '../../types'
import { tr } from '../../i18n.ts'
import { TrialDot } from './TrialDot'

const RATINGS: { id: Rating; label: string; mark: string }[] = [
  { id: 'forgot', label: tr('Chưa nhớ'), mark: '✕' },
  { id: 'near', label: tr('Gần nhớ'), mark: '~' },
  { id: 'known', label: tr('Nhớ rồi'), mark: '✓' },
]

export function FlipCard({ card, busy, onRate }: { card: VocabCard; busy: boolean; onRate: (r: Rating) => void }) {
  const [flipped, setFlipped] = useState(false)
  const flipRef = useRef<HTMLButtonElement>(null)
  const backRef = useRef<HTMLDivElement>(null)
  // Thẻ mới: đặt focus ở "Lật thẻ" để Enter/Space lật được ngay; lật xong: đưa focus tới đáp án.
  useEffect(() => { flipRef.current?.focus({ preventScroll: true }) }, [])
  useEffect(() => { if (flipped) backRef.current?.focus({ preventScroll: true }) }, [flipped])
  useEffect(() => {
    if (!flipped || busy) return
    function onKey(e: KeyboardEvent) {
      const r = !e.altKey && !e.ctrlKey && !e.metaKey && !e.repeat ? RATINGS[Number(e.key) - 1] : undefined
      if (r) { e.preventDefault(); onRate(r.id) }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [flipped, busy, onRate])

  return (
    <div className="flex flex-1 flex-col gap-4">
      <section className="flip-card" aria-label={tr('Thẻ từ vựng')}>
        <p className="font-example break-words text-4xl font-bold sm:text-5xl" lang="en">{card.word}</p>
        <p className="text-sm muted-text">{[POS_LABELS[card.pos], card.level].filter(Boolean).join(' · ')}</p>
        <button type="button" onClick={() => speakEnglish(card.word)} className="ghost-button min-h-11"><Volume2 size={18} aria-hidden="true" />{tr('Nghe từ')}</button>
        {flipped && (
          <div ref={backRef} tabIndex={-1} className="flip-card__back" data-testid="flip-back">
            <p className="text-center font-display text-2xl font-extrabold">{card.meaning_vi}</p>
            {card.common_mistake_vi && <p className="text-sm text-[var(--warning-text)]"><strong>{tr('Lưu ý dễ nhầm:')}</strong> {card.common_mistake_vi}</p>}
            {card.examples.length > 0 && (
              <ul className="space-y-2" aria-label={tr('Ví dụ')}>
                {card.examples.map((ex) => (
                  <li key={ex.id} className="rounded-2xl bg-[var(--review-blue-soft)] p-3">
                    <p className="font-example font-medium" lang="en">{ex.en}</p>
                    {ex.vi && <p className="text-sm muted-text">{ex.vi}</p>}
                    {ex.source === 'Tatoeba' && <p className="text-xs muted-text">{tr('Nguồn: Tatoeba')}</p>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {(isTrial(card.review_status) || card.examples.some((ex) => isTrial(ex.review_status))) && <TrialDot />}
      </section>
      <div className="review-actions">
        {flipped ? (
          <div role="group" aria-label={tr('Bạn nhớ từ này tới đâu?')} className="grid grid-cols-3 gap-2 sm:gap-3">
            {RATINGS.map((r) => (
              <button key={r.id} type="button" disabled={busy} onClick={() => onRate(r.id)} className={`rate-button rate-button--${r.id}`}>
                <span aria-hidden="true">{r.mark}</span>{r.label}
              </button>
            ))}
          </div>
        ) : (
          <button ref={flipRef} type="button" className="review-button w-full" onClick={() => setFlipped(true)}>
            <RotateCw size={20} aria-hidden="true" />{tr('Lật thẻ')}
          </button>
        )}
      </div>
    </div>
  )
}
