/** Xem từ trong một bộ: tìm, lọc theo tình trạng học, đổi giữa thẻ lật và danh sách (nhớ theo thiết bị). */
import { useState } from 'react'
import { LayoutGrid, List, Search } from 'lucide-react'
import { searchWords } from '../../lib/vocab'
import { readFlag, writePref } from '../../lib/prefs'
import type { VocabWordRow } from '../../types'
import { COPY } from '../../copy/vi'
import { tr } from '../../i18n.ts'
import { WordCards } from './WordCards'
import { WordList } from './WordList'

type Status = 'all' | VocabWordRow['status']
const STATUSES: [Status, string][] = [['all', tr('Tất cả')], ['new', tr('Chưa học')], ['learning', tr('Đang học')], ['mastered', tr('Đã thuộc')]]

export function WordBrowser({ words, pictures }: { words: VocabWordRow[]; pictures: boolean }) {
  const [status, setStatus] = useState<Status>('all')
  const [query, setQuery] = useState('')
  const [asList, setAsList] = useState(() => readFlag('vocabList'))
  const count = (s: Status) => (s === 'all' ? words.length : words.filter((w) => w.status === s).length)
  const found = searchWords(status === 'all' ? words : words.filter((w) => w.status === status), query)
  const view = (list: boolean) => { setAsList(list); writePref('vocabList', list ? '1' : '0') }
  // Đổi bộ lọc hoặc từ tìm thì danh sách bắt đầu lại từ đầu, thẻ nào cũng úp.
  const key = `${status}|${query}`
  return (
    <section aria-label={COPY.VOCAB_BROWSE} className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.VOCAB_BROWSE}</h2>
        <div className="view-toggle" role="group" aria-label={tr('Cách xem')}>
          <button type="button" aria-pressed={!asList} onClick={() => view(false)}><LayoutGrid size={18} aria-hidden="true" />{tr('Thẻ lật')}</button>
          <button type="button" aria-pressed={asList} onClick={() => view(true)}><List size={18} aria-hidden="true" />{tr('Danh sách')}</button>
        </div>
      </div>
      <label className="word-search">
        <Search size={18} aria-hidden="true" />
        <span className="sr-only">{COPY.VOCAB_SEARCH}</span>
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={COPY.VOCAB_SEARCH} autoComplete="off" />
      </label>
      <div className="flex flex-wrap gap-2" role="group" aria-label={tr('Lọc từ')}>
        {STATUSES.filter(([s]) => s === 'all' || s === status || count(s) > 0).map(([s, label]) => (
          <button key={s} type="button" className="level-pill" aria-pressed={status === s} onClick={() => setStatus(s)}>{label}<span className="level-pill__count">{count(s)}</span></button>
        ))}
      </div>
      {!asList && <p className="text-sm muted-text">{COPY.VOCAB_CARD_HINT}</p>}
      {found.length === 0 ? <p className="rounded-2xl border-2 border-dashed border-[var(--base-border)] p-5 text-center font-semibold muted-text" role="status">{COPY.VOCAB_NO_MATCH}</p>
        : asList ? <WordList key={key} words={found} /> : <WordCards key={key} words={found} pictures={pictures} />}
    </section>
  )
}
