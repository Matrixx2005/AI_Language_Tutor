/** Nối từ với nghĩa: chọn một ô mỗi bên. Chỉ để luyện, không đổi lịch ôn nên chấm ngay trên trình duyệt. */
import { useState } from 'react'
import { shuffle } from '../../lib/vocab'
import { tr } from '../../i18n.ts'

export function MatchBoard({ pairs, onDone }: { pairs: { word: string; meaning_vi: string }[]; onDone: () => void }) {
  const [left] = useState(() => shuffle(pairs.map((p) => p.word)))
  const [right] = useState(() => shuffle(pairs.map((p) => p.meaning_vi)))
  const [picked, setPicked] = useState<{ word?: string; meaning?: string }>({})
  const [matched, setMatched] = useState<string[]>([])
  const [message, setMessage] = useState('')
  const meaningOf = (word: string) => pairs.find((p) => p.word === word)?.meaning_vi
  const doneMeanings = new Set(matched.map(meaningOf))

  function pick(next: { word?: string; meaning?: string }) {
    const now = { ...picked, ...next }
    if (!now.word || !now.meaning) return setPicked(now)
    setPicked({})
    if (meaningOf(now.word) === now.meaning) {
      setMatched((m) => [...m, now.word!])
      setMessage(tr('Đúng: {0} – {1}', now.word, now.meaning))
    } else {
      setMessage(tr('Chưa khớp, bạn thử cặp khác nhé.'))
    }
  }

  const cell = (done: boolean) => `option-button justify-center break-words text-center ${done ? 'status-correct' : ''}`
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3" role="group" aria-label={tr('Nối từ với nghĩa')}>
        <ul className="space-y-2.5" aria-label={tr('Từ tiếng Anh')}>
          {left.map((w) => (
            <li key={w}><button type="button" disabled={matched.includes(w)} aria-pressed={picked.word === w} onClick={() => pick({ word: w })}
              className={`${cell(matched.includes(w))} font-example font-bold`}>{w}</button></li>
          ))}
        </ul>
        <ul className="space-y-2.5" aria-label={tr('Nghĩa tiếng Việt')}>
          {right.map((m) => (
            <li key={m}><button type="button" disabled={doneMeanings.has(m)} aria-pressed={picked.meaning === m} onClick={() => pick({ meaning: m })}
              className={cell(doneMeanings.has(m))}>{m}</button></li>
          ))}
        </ul>
      </div>
      <p aria-live="polite" className="min-h-6 text-center text-sm font-semibold muted-text">{message}</p>
      {matched.length === pairs.length && <button type="button" autoFocus onClick={onDone} className="feature-button w-full">{tr('Tiếp tục')}</button>}
    </div>
  )
}
