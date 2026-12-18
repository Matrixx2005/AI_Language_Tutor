/** Một bộ từ: tiến độ, học từ tiếp theo, kiểm tra, danh sách từ. */
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { api } from '../api/client'
import { ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { ProgressBar } from '../components/ui'
import { SetIcon } from '../components/vocab/SetIcon'
import { WordList } from '../components/vocab/WordList'
import { COPY } from '../copy/vi'
import { LEARN_BATCH } from '../lib/vocab'
import type { VocabSetDetail, VocabSummary } from '../types'
import { tr } from '../i18n.ts'

export function VocabSetPage() {
  const { setId = '' } = useParams()
  const [data, setData] = useState<{ set: VocabSetDetail; summary: VocabSummary } | null>(null)
  const [error, setError] = useState<UiError | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [set, summary] = await Promise.all([api.vocabSet(setId), api.vocabSummary()])
      setData({ set, summary })
    } catch (caught) { setError(toUiError(caught)) }
  }, [setId])
  useEffect(() => { void load() }, [load])

  const set = data?.set
  const limit = data?.summary.daily_new_limit ?? 0
  const left = set ? set.total - set.started : 0
  const batch = Math.min(LEARN_BATCH, left, Math.max(0, limit - (data?.summary.new_today ?? 0)))
  const study = (mode: string) => `/vocab/study?mode=${mode}&set=${encodeURIComponent(setId)}`

  return (
    <div data-feature="progress" className="mx-auto max-w-3xl space-y-5">
      <Link to="/vocab" className="inline-flex min-h-12 items-center gap-2 font-bold accent-text"><ArrowLeft size={18} aria-hidden="true" />{tr('Tất cả bộ từ')}</Link>
      {error && <ErrorState error={error} onRetry={load} />}
      {!data && !error && <LoadingState label={tr('Đang tải từ vựng…')} />}
      {set && (
        <>
          <header className="brick-card overflow-hidden">
            <div className="flex items-stretch">
              <SetIcon icon={set.icon} className="w-24 shrink-0 sm:w-32" />
              <div className="min-w-0 flex-1 space-y-2 p-4">
                <h1 className="font-display text-2xl font-extrabold leading-tight text-[var(--base-text)]">{set.title_vi}</h1>
                <p className="text-sm muted-text">{tr('{0} từ', set.total)} · {set.level} · {tr('đã học {0}, thuộc {1}', set.started, set.mastered)}</p>
                <div className="flex items-center gap-2">
                  <ProgressBar value={set.percent} label={tr('Mức thuộc bộ {0}', set.title_vi)} /><strong className="text-sm">{set.percent}%</strong>
                </div>
              </div>
            </div>
          </header>
          <div className="flex flex-wrap items-center gap-3 empty:hidden">
            {batch > 0 && <Link to={study('learn')} className="feature-button">{tr('Học {0} từ tiếp theo', batch)}</Link>}
            {set.started > 0 && <Link to={study('test')} className="ghost-button">{tr('Kiểm tra bộ này')}</Link>}
          </div>
          {left > 0 && batch === 0 && (
            <p className="text-sm muted-text">{COPY.VOCAB_DAILY_DONE(limit)} <Link to="/profile" className="font-bold accent-text underline">{tr('Đổi số từ mới mỗi ngày')}</Link></p>
          )}
          {left === 0 && <p className="text-sm font-semibold text-[var(--correct-text)]">{tr('Bạn đã học hết từ trong bộ này. Ôn đều để thuộc hẳn nhé!')}</p>}
          <WordList words={set.words} />
        </>
      )}
    </div>
  )
}
