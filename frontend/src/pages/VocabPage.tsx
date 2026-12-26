/** Trang Từ vựng: việc ôn hôm nay, bộ từ theo chủ đề, từ của tôi. */
import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import { api } from '../api/client'
import { MascotSlot } from '../components/MascotSlot'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { AddWordForm } from '../components/vocab/AddWordForm'
import { SetCard } from '../components/vocab/SetCard'
import { SetIcon, setTone } from '../components/vocab/SetIcon'
import { WordList } from '../components/vocab/WordList'
import { COPY } from '../copy/vi'
import { filterWords, groupSets, setInProgress, type WordFilter } from '../lib/vocab'
import type { VocabHome, VocabSetSummary, VocabWordRow } from '../types'
import { tr } from '../i18n.ts'

export function VocabPage() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'mine' ? 'mine' : 'sets'
  const [home, setHome] = useState<VocabHome | null>(null)
  const [error, setError] = useState<UiError | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try { setHome(await api.vocabHome()) } catch (caught) { setError(toUiError(caught)) }
  }, [])
  useEffect(() => { void load() }, [load])

  return (
    <div data-feature="progress" className="mx-auto max-w-4xl space-y-6">
      <header className="flex items-center gap-4">
        <MascotSlot feature="progress" />
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight strong-text">{tr('Từ vựng')}</h1>
          <p className="text-sm muted-text">{tr('Học theo chủ đề, mỗi ngày vài từ, ôn lại trước khi quên.')}</p>
        </div>
      </header>

      {error && <ErrorState error={error} onRetry={load} />}
      {!home && !error && <LoadingState label={tr('Đang tải từ vựng…')} />}
      {home && (
        <>
          <TodayBox home={home} />
          <ContinueSet sets={home.sets} />
          <div className="flex flex-wrap gap-3" role="tablist" aria-label={tr('Loại từ vựng')}>
            {([['sets', tr('Bộ từ')], ['mine', tr('Từ của tôi')]] as const).map(([id, label]) => (
              <button key={id} type="button" role="tab" id={`vocab-tab-${id}`} aria-selected={tab === id} aria-controls="vocab-panel"
                className={tab === id ? 'feature-button' : 'ghost-button'} onClick={() => setParams(id === 'mine' ? { tab: 'mine' } : {})}>{label}</button>
            ))}
          </div>
          <div role="tabpanel" id="vocab-panel" aria-labelledby={`vocab-tab-${tab}`}>
            {tab === 'sets' ? <SetsPanel sets={home.sets} /> : <MyWordsPanel onChanged={load} />}
          </div>
        </>
      )}
    </div>
  )
}

function TodayBox({ home }: { home: VocabHome }) {
  const { summary, recent_due: recent, hard } = home
  const due = summary.due_today
  const newLeft = Math.max(0, summary.daily_new_limit - (summary.new_today ?? 0))
  return (
    <section aria-label={tr('Ôn từ hôm nay')} className="feature-card space-y-4 p-5">
      <div>
        <h2 className="font-display text-xl font-extrabold text-[var(--base-text)]">
          {due > 0 ? tr('Hôm nay có {0} từ cần ôn', due) : newLeft > 0 ? tr('Chưa có từ nào cần ôn, học vài từ mới nhé') : tr('Xong phần từ vựng hôm nay rồi!')}
        </h2>
        <p className="text-sm muted-text">
          {due > 0
            ? recent > 0 ? tr('Trong đó có {0} từ mới học hoặc vừa quên, nên ôn trước.', recent) : tr('Ôn vài phút bây giờ là nhớ được lâu hơn nhiều.')
            : newLeft > 0 ? tr('Hôm nay còn học được {0} từ mới.', newLeft) : COPY.VOCAB_DAILY_DONE(summary.daily_new_limit)}
        </p>
      </div>
      <div className="flex flex-wrap gap-3 empty:hidden">
        {due > 0 && <Link to="/vocab/study?mode=review" className="feature-button">{tr('Ôn ngay')}</Link>}
        {newLeft > 0 && home.sets.length > 0 && <Link to="/vocab/study?mode=learn" className={due > 0 ? 'ghost-button' : 'feature-button'}>{tr('Học từ mới')}</Link>}
        {hard > 0 && <Link to="/vocab/study?mode=hard" className="ghost-button">{tr('Luyện {0} từ hay quên', hard)}</Link>}
      </div>
      <dl className="grid grid-cols-3 gap-2 text-center">
        {[[tr('Đã học'), summary.total_started], [tr('Đã thuộc'), summary.mastered], [tr('Từ mới hôm nay'), `${summary.new_today ?? 0}/${summary.daily_new_limit}`]].map(([label, value]) => (
          <div key={label} className="flex flex-col-reverse rounded-xl bg-[var(--base-surface)] px-2 py-2">
            <dt className="text-xs muted-text">{label}</dt>
            <dd className="text-xl font-bold strong-text">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

/** Bộ đang học dở: một chạm là vào học tiếp. Chưa có bộ nào đang học thì ẩn. */
function ContinueSet({ sets }: { sets: VocabSetSummary[] }) {
  const s = setInProgress(sets)
  if (!s) return null
  return (
    <Link to={`/vocab/sets/${encodeURIComponent(s.id)}`} className="continue-set" style={setTone(s.icon)}>
      <SetIcon icon={s.icon} className="h-16 w-16 shrink-0 rounded-2xl" />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-bold">{COPY.VOCAB_CONTINUE}</span>
        <strong className="block font-display text-lg font-extrabold leading-tight">{s.title_vi}</strong>
        <span className="block text-sm">{tr('Đã học {0}/{1} từ', s.started, s.total)}</span>
      </span>
      <ChevronRight size={24} aria-hidden="true" />
    </Link>
  )
}

function SetsPanel({ sets }: { sets: VocabSetSummary[] }) {
  if (sets.length === 0) return <EmptyState title={COPY.CONTENT_PREPARING} />
  return (
    <div className="space-y-6">
      {groupSets(sets).map((group) => (
        <section key={group.title} aria-label={group.title} className="space-y-3">
          <h2 className="font-display text-lg font-extrabold text-[var(--base-text)]">{group.title}</h2>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {group.sets.map((s) => (
              <li key={s.id}>
                <SetCard set={s} />
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}

const FILTERS: [WordFilter, string][] = [
  ['all', tr('Tất cả')], ['learning', tr('Đang học')], ['mastered', tr('Đã thuộc')], ['hard', tr('Hay quên')], ['own', tr('Tự lưu')],
]

function MyWordsPanel({ onChanged }: { onChanged: () => void }) {
  const [words, setWords] = useState<VocabWordRow[] | null>(null)
  const [filter, setFilter] = useState<WordFilter>('all')
  const [error, setError] = useState<UiError | null>(null)
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setError(null)
    try { setWords(await api.vocabWords()) } catch (caught) { setError(toUiError(caught)) }
  }, [])
  useEffect(() => { void load() }, [load])

  async function remove(word: string) {
    if (!window.confirm(tr('Bỏ lưu từ "{0}"?', word))) return
    try {
      await api.vocabRemoveWord(word)
      setNotice(tr('Đã bỏ lưu từ {0}.', word))
      await load()
      onChanged()
    } catch (caught) { setError(toUiError(caught)) }
  }

  const list = words ? filterWords(words, filter) : []
  return (
    <div className="space-y-5">
      <details className="card p-4">
        <summary className="min-h-12 cursor-pointer content-center font-display text-base font-extrabold text-[var(--base-text)]">{tr('Thêm từ của bạn')}</summary>
        <div className="pt-3">
          <AddWordForm onAdded={(w) => { setNotice(tr('Đã lưu từ {0}.', w.word)); void load(); onChanged() }} />
        </div>
      </details>
      <p aria-live="polite" className="text-sm font-semibold text-[var(--correct-text)] empty:hidden">{notice}</p>
      {error && <ErrorState error={error} onRetry={load} compact />}
      {!words && !error && <LoadingState label={tr('Đang tải từ vựng…')} />}
      {words && (
        <>
          <div className="flex flex-wrap gap-2" role="group" aria-label={tr('Lọc từ')}>
            {FILTERS.map(([id, label]) => (
              <button key={id} type="button" aria-pressed={filter === id} onClick={() => setFilter(id)}
                className={`min-h-12 rounded-full border-2 px-4 text-sm font-bold ${filter === id ? 'border-[var(--accent)] bg-[var(--soft)] text-[var(--strong)]' : 'border-[var(--base-border)] bg-[var(--base-surface)] text-[var(--base-text)]'}`}>
                {label} ({filterWords(words, id).length})
              </button>
            ))}
          </div>
          {list.length === 0
            ? <EmptyState title={words.length === 0 ? tr('Bạn chưa học từ nào') : tr('Không có từ nào ở mục này')}>{words.length === 0 ? tr('Chọn một bộ từ và học 5 từ đầu tiên nhé.') : null}</EmptyState>
            : <WordList key={filter} words={list} onRemove={(w) => void remove(w)} />}
        </>
      )}
    </div>
  )
}
