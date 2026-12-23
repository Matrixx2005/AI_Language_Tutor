/**
 * Luyện đề: danh sách đề admin đã xuất bản. Mọi người học làm được đề ở mọi bậc: mặc định hiện TẤT CẢ đề, gom theo bậc
 * (A1 → B1); các ô bậc chỉ để lọc, ô bậc hiện tại của người học có ghi "bậc của bạn".
 * Đề có số phút thì làm được theo hai cách: luyện tự do, hoặc thi thử có giờ (đếm ngược, hết giờ tự nộp).
 */
import { useEffect, useState } from 'react'
import { BookOpen, Clock, ListChecks, Star, Timer, Trophy } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { LevelBadge } from '../components/ExamBits'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { messageForCode } from '../lib/apiErrors'
import type { ExamHistoryItem, ExamPaper } from '../types'
import { dateLocale, tr } from '../i18n.ts'

const LEVELS = ['A1', 'A2', 'B1']
/** Ô "Tất cả": không lọc theo bậc (mặc định). */
const ALL = 'all'

const errorText = (e: unknown) => (e instanceof ApiRequestError ? messageForCode(e.code, e.message) : messageForCode(null))

export function ExamsPage() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [papers, setPapers] = useState<ExamPaper[] | null>(null)
  const [history, setHistory] = useState<ExamHistoryItem[]>([])
  const [myLevel, setMyLevel] = useState(LEVELS[0])
  const [busyId, setBusyId] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    const mine = api.getMyProfile().then((p) => p.current_level_code).catch(() => LEVELS[0])
    Promise.all([api.listExams(), mine]).then(([list, level]) => {
      if (!active) return
      setMyLevel(level)
      setPapers(list)
    }).catch((e) => { if (active) { setError(errorText(e)); setPapers([]) } })
    api.examHistory().then((h) => { if (active) setHistory(h) }).catch(() => { /* lịch sử là phần phụ */ })
    return () => { active = false }
  }, [])

  async function open(paper: ExamPaper, timed = false) {
    setBusyId(`${paper.paper_id}:${timed}`)
    setError('')
    try {
      const attempt = await (timed ? api.startExam(paper.paper_id, true) : api.startExam(paper.paper_id))
      navigate(`/exams/${attempt.attempt_id}`)
    } catch (e) {
      setError(errorText(e))
      setBusyId('')
    }
  }

  if (papers === null) return <Loading label={tr('Đang tải đề…')} />

  const levels = [...new Set([...LEVELS, ...papers.map((p) => p.level_code)])]
  const count = (l: string) => papers.filter((p) => p.level_code === l).length
  const asked = params.get('level')
  const level = asked && levels.includes(asked) ? asked : ALL
  // Gom theo bậc (A1 → B1); trong cùng bậc giữ thứ tự máy chủ (mới xuất bản trước). "Tất cả" bỏ qua bậc chưa có đề.
  const groups = (level === ALL ? levels.filter((l) => count(l) > 0) : [level])
    .map((l) => ({ level: l, items: papers.filter((p) => p.level_code === l) }))
  const empty = level === ALL ? papers.length === 0 : count(level) === 0

  return (
    <div data-feature="learn" className="mx-auto flex max-w-4xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <h1 className="font-display text-3xl font-extrabold tracking-tight strong-text">{tr('Luyện đề')}</h1>
        <p className="muted-text">{tr('Đề trắc nghiệm cho mọi trình độ. Nộp bài xong mới xem đáp án và lời giải từng câu.')}</p>
      </header>

      <section aria-label={tr('Hai cách làm đề')} className="grid gap-3 sm:grid-cols-2">
        <div className="feature-card flex items-start gap-3 p-4">
          <BookOpen size={22} aria-hidden="true" className="mt-0.5 shrink-0 accent-text" />
          <p className="text-[15px]"><strong className="font-display text-base">{tr('Luyện tự do')}</strong><br />{tr('Không tính giờ, câu trả lời tự lưu. Thoát ra lúc nào cũng làm tiếp được.')}</p>
        </div>
        <div className="flex items-start gap-3 rounded-[22px] border-2 border-[var(--progress-border)] bg-[var(--progress-soft)] p-4 text-[var(--progress-strong)]">
          <Timer size={22} aria-hidden="true" className="mt-0.5 shrink-0" />
          <p className="text-[15px]"><strong className="font-display text-base">{tr('Thi thử')}</strong><br />{tr('Đồng hồ đếm ngược như thi thật, hết giờ bài tự nộp.')}</p>
        </div>
      </section>

      <div role="group" aria-label={tr('Chọn trình độ')} className="flex flex-wrap gap-2">
        <button type="button" aria-pressed={level === ALL} onClick={() => setParams({}, { replace: true })} className="level-pill"
          aria-label={tr('Tất cả, {0} đề', papers.length)}>
          {tr('Tất cả')}<span className="level-pill__count">{papers.length}</span>
        </button>
        {levels.map((l) => (
          <button key={l} type="button" aria-pressed={l === level} onClick={() => setParams({ level: l }, { replace: true })} className="level-pill"
            aria-label={l === myLevel ? tr('{0}, bậc của bạn, {1} đề', l, count(l)) : tr('{0}, {1} đề', l, count(l))}>
            {l}
            {l === myLevel && <span className="inline-flex items-center gap-1 text-sm"><Star size={14} aria-hidden="true" fill="currentColor" />{tr('bậc của bạn')}</span>}
            <span className="level-pill__count">{count(l)}</span>
          </button>
        ))}
      </div>

      {error && <FormMessage>{error}</FormMessage>}

      {empty && !error && (
        <p className="brick-card p-6 text-center font-bold text-[var(--base-text)]">
          {level === ALL ? tr('Chưa có đề nào. Bạn quay lại sau nhé!') : tr('Chưa có đề {0}. Bạn thử trình độ khác nhé!', level)}
        </p>
      )}

      {!empty && groups.map((g) => (
        <section key={g.level} aria-labelledby={`exam-level-${g.level}`} className="flex flex-col gap-3">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h2 id={`exam-level-${g.level}`} className="font-display text-xl font-extrabold">{tr('Bậc {0}', g.level)}</h2>
            <span className="text-sm muted-text">{tr('{0} đề', g.items.length)}{g.level === myLevel ? tr(' · bậc của bạn') : ''}</span>
          </div>
          <ul className="flex flex-col gap-3">
            {g.items.map((p) => <PaperCard key={p.paper_id} paper={p} busyId={busyId} onOpen={open} />)}
          </ul>
        </section>
      ))}

      {history.length > 0 && (
        <details className="brick-card p-5">
          <summary className="flex min-h-11 cursor-pointer items-center font-display text-lg font-extrabold">{tr('Các lần đã làm ({0})', history.length)}</summary>
          <ul className="mt-2 divide-y divide-[var(--base-border)]">
            {history.map((h) => (
              <li key={h.attempt_id}>
                <Link to={`/exams/${h.attempt_id}`} className="flex min-h-14 items-center gap-3 py-2 text-sm">
                  <LevelBadge level={h.level_code} size="sm" />
                  <span className="min-w-0 flex-1">
                    <span className="block break-words font-bold">{h.title}</span>
                    <span className="block muted-text">
                      {new Date(h.completed_at).toLocaleDateString(dateLocale)}{h.kind === 'review' ? tr(' · làm lại các câu chưa đúng') : ''}
                    </span>
                  </span>
                  <span className="chip status-info tabular-nums">{h.score}/{h.max_score}</span>
                </Link>
              </li>
            ))}
          </ul>
        </details>
      )}
      <Link to="/explore" className="secondary-button min-h-12 self-start">{tr('Về Khám phá')}</Link>
    </div>
  )
}

function PaperCard({ paper: p, busyId, onOpen }: { paper: ExamPaper; busyId: string; onOpen: (p: ExamPaper, timed?: boolean) => void }) {
  const main = p.in_progress_attempt_id ? tr('Làm tiếp') : p.times_done > 0 ? tr('Làm lại') : tr('Bắt đầu')
  const timing = p.in_progress_attempt_id && (p.in_progress_kind === 'review' || p.in_progress_deadline_at)
  return (
    <li className="brick-card flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:p-5">
      <div className="flex min-w-0 flex-1 gap-4">
        <LevelBadge level={p.level_code} />
        <div className="min-w-0 flex-1">
          <h3 className="break-words font-display text-lg font-extrabold leading-snug text-[var(--base-text)]">{p.title}</h3>
          <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm muted-text">
            <span className="inline-flex items-center gap-1.5"><ListChecks size={16} aria-hidden="true" />{tr('{0} câu', p.question_count)}</span>
            {!!p.duration_minutes && <span className="inline-flex items-center gap-1.5"><Clock size={16} aria-hidden="true" />{tr('{0} phút', p.duration_minutes)}</span>}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {p.best_score !== null && (
              <span className="chip status-correct"><Trophy size={14} aria-hidden="true" />{tr('Điểm cao nhất: {0}/{1}', p.best_score, p.question_count)}</span>
            )}
            {timing && (
              <span className="chip status-warning">{p.in_progress_kind === 'review' ? tr('Đang làm lại các câu chưa đúng') : tr('Đang thi thử, đồng hồ vẫn chạy')}</span>
            )}
            {p.in_progress_attempt_id && !timing && <span className="chip status-info">{tr('Đang làm dở')}</span>}
          </div>
          {p.source && (
            <details className="mt-1 text-xs muted-text">
              <summary className="inline-touch-link cursor-pointer font-bold">{tr('Nguồn đề')}</summary>
              <p className="break-words pb-1">{p.source}</p>
            </details>
          )}
        </div>
      </div>
      <div className="flex flex-col gap-3 sm:w-60 sm:shrink-0">
        <button type="button" className="brick-btn brick-btn--green w-full" disabled={busyId !== ''} onClick={() => onOpen(p)}
          aria-label={`${main}: ${p.title}`}>
          {busyId === `${p.paper_id}:false` ? tr('Đang mở…') : main}
        </button>
        {!!p.duration_minutes && !p.in_progress_attempt_id && (
          <button type="button" className="brick-btn brick-btn--soft w-full" disabled={busyId !== ''} onClick={() => onOpen(p, true)}
            aria-label={`${tr('Thi thử {0} phút', p.duration_minutes)}: ${p.title}`}>
            <Timer size={18} aria-hidden="true" />{busyId === `${p.paper_id}:true` ? tr('Đang mở…') : tr('Thi thử {0} phút', p.duration_minutes)}
          </button>
        )}
      </div>
    </li>
  )
}
