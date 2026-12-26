/** Một bộ từ: bức tường gạch tiến độ, học từ tiếp theo, kiểm tra, thẻ lật và danh sách từ. */
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { api } from '../api/client'
import { ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { Sparkles } from '../components/Sparkles'
import { SetIcon, setTone } from '../components/vocab/SetIcon'
import { WordBrowser } from '../components/vocab/WordBrowser'
import { COPY } from '../copy/vi'
import { LEARN_BATCH, wallBricks } from '../lib/vocab'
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
  const wall = set ? wallBricks(set.total, set.started) : null
  const study = (mode: string) => `/vocab/study?mode=${mode}&set=${encodeURIComponent(setId)}`

  return (
    <div data-feature="progress" className="mx-auto max-w-3xl space-y-5">
      <Link to="/vocab" className="inline-flex min-h-12 items-center gap-2 font-bold accent-text"><ArrowLeft size={18} aria-hidden="true" />{tr('Tất cả bộ từ')}</Link>
      {error && <ErrorState error={error} onRetry={load} />}
      {!data && !error && <LoadingState label={tr('Đang tải từ vựng…')} />}
      {set && (
        <>
          <header className="set-hero" style={setTone(set.icon)}>
            {left === 0 && <Sparkles />}
            <div className="flex items-center gap-4">
              <SetIcon icon={set.icon} className="set-hero__icon" />
              <div className="min-w-0 flex-1">
                <h1 className="font-display text-2xl font-extrabold leading-tight sm:text-3xl">{set.title_vi}</h1>
                <p className="text-sm font-semibold">{tr('{0} từ', set.total)} · {set.level} · {tr('đã học {0}, thuộc {1}', set.started, set.mastered)}</p>
              </div>
            </div>
            {wall && (
              <div className="space-y-1.5">
                <div className="set-wall" role="img" aria-label={COPY.VOCAB_WALL(wall.built, wall.bricks)}>
                  {Array.from({ length: wall.bricks }, (_, n) => <span key={n} className={n < wall.built ? 'is-built' : n === wall.built ? 'is-next' : ''} />)}
                </div>
                <p className="text-sm font-semibold">{wall.built === wall.bricks ? COPY.VOCAB_WALL_DONE : COPY.VOCAB_WALL(wall.built, wall.bricks)}</p>
              </div>
            )}
            <div className="flex flex-wrap items-center gap-3 empty:hidden">
              {batch > 0 && <Link to={study('learn')} className="feature-button">{tr('Học {0} từ tiếp theo', batch)}</Link>}
              {set.started > 0 && <Link to={study('test')} className="ghost-button">{tr('Kiểm tra bộ này')}</Link>}
            </div>
          </header>
          {left > 0 && batch === 0 && (
            <p className="text-sm muted-text">{COPY.VOCAB_DAILY_DONE(limit)} <Link to="/profile" className="font-bold accent-text underline">{tr('Đổi số từ mới mỗi ngày')}</Link></p>
          )}
          {left === 0 && <p className="text-sm font-semibold text-[var(--correct-text)]">{tr('Bạn đã học hết từ trong bộ này. Ôn đều để thuộc hẳn nhé!')}</p>}
          <WordBrowser words={set.words} pictures={set.kind === 'kids'} />
        </>
      )}
    </div>
  )
}
