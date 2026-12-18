/** Danh sách từ kèm nghĩa, ví dụ, nút nghe và mức nhớ. */
import { useState } from 'react'
import { Trash2, Volume2 } from 'lucide-react'
import { nextReviewLabel, POS_LABELS } from '../../lib/vocab'
import { speakEnglish } from '../../lib/speech'
import type { VocabWordRow } from '../../types'
import { tr } from '../../i18n.ts'

const PAGE = 40

function StatusChip({ word }: { word: VocabWordRow }) {
  if (word.status === 'new') return <span className="chip border-2 border-[var(--base-border)] bg-[var(--base-page)] text-[var(--base-muted)]">{tr('Chưa học')}</span>
  if (word.status === 'mastered') return <span className="chip status-correct">{tr('Đã thuộc')}</span>
  return <span className={`chip ${word.hard ? 'status-warning' : 'status-info'}`}>{word.hard ? tr('Hay quên') : tr('Đang học')}</span>
}

/** Năm ô mức nhớ, đầy dần sau mỗi lần ôn đúng. */
function MemoryDots({ word }: { word: VocabWordRow }) {
  const filled = word.due_at === null ? 5 : word.box
  return (
    <span role="img" aria-label={tr('Mức nhớ {0}/5', filled)} className="inline-flex gap-1">
      {[1, 2, 3, 4, 5].map((n) => <span key={n} className={`h-2.5 w-4 rounded-sm ${n <= filled ? 'bg-[var(--brick-green)]' : 'bg-[var(--base-border)]'}`} />)}
    </span>
  )
}

export function WordList({ words, onRemove }: { words: VocabWordRow[]; onRemove?: (word: string) => void }) {
  const [shown, setShown] = useState(PAGE)
  return (
    <div className="space-y-3">
      <ul className="space-y-2.5" aria-label={tr('Danh sách từ')}>
        {words.slice(0, shown).map((w) => (
          <li key={w.word} className="flex items-start gap-3 rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-surface)] p-3">
            <button type="button" onClick={() => speakEnglish(w.word)} aria-label={tr('Nghe từ {0}', w.word)}
              className="grid size-12 shrink-0 place-items-center rounded-xl border-2 border-[var(--fborder)] bg-[var(--soft)] text-[var(--strong)]">
              <Volume2 size={20} aria-hidden="true" />
            </button>
            <div className="min-w-0 flex-1 space-y-1">
              <p className="flex flex-wrap items-baseline gap-x-2">
                <strong className="font-example break-words text-lg text-[var(--base-text)]">{w.word}</strong>
                <span className="text-xs muted-text">{[POS_LABELS[w.pos], w.level].filter(Boolean).join(' · ')}</span>
              </p>
              <p className="font-semibold text-[var(--base-text)]">{w.meaning_vi}</p>
              {w.example && (
                <p className="text-sm muted-text"><span className="font-example">{w.example.en}</span>{w.example.vi && <><br />{w.example.vi}</>}</p>
              )}
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 pt-1 text-xs muted-text">
                <StatusChip word={w} />
                {w.status !== 'new' && <><MemoryDots word={w} /><span>{nextReviewLabel(w)}</span></>}
              </div>
            </div>
            {onRemove && w.own && (
              <button type="button" onClick={() => onRemove(w.word)} aria-label={tr('Bỏ lưu từ {0}', w.word)}
                className="grid size-12 shrink-0 place-items-center rounded-xl text-[var(--base-muted)] hover:text-[var(--wrong-text)]">
                <Trash2 size={18} aria-hidden="true" />
              </button>
            )}
          </li>
        ))}
      </ul>
      {words.length > shown && (
        <button type="button" className="ghost-button w-full" onClick={() => setShown((n) => n + PAGE)}>{tr('Xem thêm {0} từ', words.length - shown)}</button>
      )}
    </div>
  )
}
