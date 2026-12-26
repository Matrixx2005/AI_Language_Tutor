/**
 * Thẻ từ để lướt và tự nhớ: chạm thẻ thì lật ra nghĩa và câu ví dụ, chạm lần nữa thì úp lại.
 * Chỉ để xem, không đổi lịch ôn. Nghĩa chỉ có trong DOM khi thẻ đã lật.
 */
import { useState } from 'react'
import { Volume2 } from 'lucide-react'
import { POS_LABELS } from '../../lib/vocab'
import { speakEnglish } from '../../lib/speech'
import type { VocabWordRow } from '../../types'
import { tr } from '../../i18n.ts'
import { isTopicIconName, TopicBlockSvg } from '../buddy/TopicBlockSvg'

const PAGE = 12
const STATUS: Record<VocabWordRow['status'], string> = { new: tr('Chưa học'), learning: tr('Đang học'), mastered: tr('Đã thuộc') }

function WordCard({ word: w, pictures }: { word: VocabWordRow; pictures: boolean }) {
  const [open, setOpen] = useState(false)
  return (
    <li className={`word-card${open ? ' is-open' : ''}`}>
      <button type="button" className="word-card__face" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        {open ? (
          <span key="back" className="word-card__side">
            <span className="font-example text-sm font-bold" lang="en">{w.word}</span>
            <strong className="font-display text-lg font-extrabold leading-tight">{w.meaning_vi}</strong>
            {w.example && <span className="text-sm"><span className="font-example" lang="en">{w.example.en}</span>{w.example.vi && <span className="block muted-text">{w.example.vi}</span>}</span>}
          </span>
        ) : (
          <span key="front" className="word-card__side">
            {pictures && isTopicIconName(w.word) && <span aria-hidden="true"><TopicBlockSvg name={w.word} size={44} /></span>}
            <strong className="font-example break-words text-xl font-bold" lang="en">{w.word}</strong>
            <span className="text-xs muted-text">{[POS_LABELS[w.pos], w.level].filter(Boolean).join(' · ')}</span>
            <span className={`word-card__status is-${w.status}`}>{w.status === 'mastered' && <span aria-hidden="true">★ </span>}{STATUS[w.status]}</span>
          </span>
        )}
      </button>
      <button type="button" className="word-card__speak" onClick={() => speakEnglish(w.word)} aria-label={tr('Nghe từ {0}', w.word)}><Volume2 size={18} aria-hidden="true" /></button>
    </li>
  )
}

export function WordCards({ words, pictures = false }: { words: VocabWordRow[]; pictures?: boolean }) {
  const [shown, setShown] = useState(PAGE)
  return (
    <div className="space-y-3">
      <ul className="word-cards" aria-label={tr('Thẻ từ')}>{words.slice(0, shown).map((w) => <WordCard key={w.word} word={w} pictures={pictures} />)}</ul>
      {words.length > shown && <button type="button" className="ghost-button w-full" onClick={() => setShown((n) => n + PAGE)}>{tr('Xem thêm {0} từ', words.length - shown)}</button>}
    </div>
  )
}
