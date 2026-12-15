/**
 * Luyện đề: danh sách đề admin đã xuất bản, chia tab theo bậc. Mở sẵn bậc hiện tại của người học nhưng họ chọn bậc nào cũng được.
 * Máy chủ chặn tài khoản trẻ em (exam_not_for_child).
 */
import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { messageForCode } from '../lib/apiErrors'
import type { ExamHistoryItem, ExamPaper } from '../types'

const LEVELS = ['A1', 'A2', 'B1']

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

  async function open(paper: ExamPaper) {
    setBusyId(paper.paper_id)
    setError('')
    try {
      const attempt = await api.startExam(paper.paper_id)
      navigate(`/exams/${attempt.attempt_id}`)
    } catch (e) {
      setError(errorText(e))
      setBusyId('')
    }
  }

  if (papers === null) return <Loading label="Đang tải đề…" />

  const levels = [...new Set([...LEVELS, ...papers.map((p) => p.level_code)])]
  const asked = params.get('level')
  const level = asked && levels.includes(asked) ? asked : levels.includes(myLevel) ? myLevel : levels[0]
  const shown = papers.filter((p) => p.level_code === level)

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight strong-text">Luyện đề</h1>
        <p className="text-sm muted-text">Chọn trình độ hợp với bạn rồi làm đề. Nộp bài xong mới xem đáp án.</p>
      </header>

      <div role="group" aria-label="Chọn trình độ" className="grid grid-cols-3 gap-3">
        {levels.map((l) => (
          <button key={l} type="button" aria-pressed={l === level} onClick={() => setParams({ level: l }, { replace: true })}
            className="choice-card px-2 py-2 text-center">
            <strong className="block text-xl">{l}</strong>
            <span className="block text-sm muted-text">{l === myLevel ? 'Bậc của bạn' : `${papers.filter((p) => p.level_code === l).length} đề`}</span>
          </button>
        ))}
      </div>

      {error && <FormMessage>{error}</FormMessage>}

      {shown.length === 0 && !error && (
        <p className="brick-card p-6 text-center font-bold text-[var(--base-text)]">Chưa có đề {level}. Bạn thử trình độ khác nhé!</p>
      )}

      <ul className="grid gap-4 sm:grid-cols-2" aria-label={`Đề ${level}`}>
        {shown.map((p) => (
          <li key={p.paper_id} className="brick-card flex flex-col gap-3 p-5">
            <div className="min-w-0 flex-1">
              <h2 className="break-words font-display text-lg font-extrabold text-[var(--base-text)]">{p.title}</h2>
              <p className="mt-1 text-sm muted-text">
                {p.question_count} câu{p.duration_minutes ? ` · gợi ý ${p.duration_minutes} phút` : ''}
              </p>
              {p.source && <p className="mt-1 break-words text-xs muted-text">Nguồn: {p.source}</p>}
              {p.best_score !== null && <p className="mt-2 text-sm font-bold text-[var(--learn-strong,var(--base-text))]">Điểm cao nhất: {p.best_score}/{p.question_count}</p>}
            </div>
            <button type="button" className="brick-btn brick-btn--green w-full" disabled={busyId !== ''} onClick={() => void open(p)}
              aria-label={`${p.in_progress_attempt_id ? 'Làm tiếp' : p.times_done > 0 ? 'Làm lại' : 'Bắt đầu'}: ${p.title}`}>
              {busyId === p.paper_id ? 'Đang mở…' : p.in_progress_attempt_id ? 'Làm tiếp' : p.times_done > 0 ? 'Làm lại' : 'Bắt đầu'}
            </button>
          </li>
        ))}
      </ul>

      {history.length > 0 && (
        <details className="brick-card p-5">
          <summary className="flex min-h-11 cursor-pointer items-center font-display text-lg font-extrabold">Các lần đã làm</summary>
          <ul className="mt-2 divide-y divide-[var(--base-border)]">
            {history.map((h) => (
              <li key={h.attempt_id}>
                <Link to={`/exams/${h.attempt_id}`} className="flex min-h-12 flex-wrap items-center justify-between gap-2 py-2 text-sm">
                  <span className="min-w-0 break-words font-bold">{h.title} · {h.level_code}</span>
                  <span className="muted-text">{h.score}/{h.max_score} · {new Date(h.completed_at).toLocaleDateString('vi-VN')}</span>
                </Link>
              </li>
            ))}
          </ul>
        </details>
      )}
      <Link to="/explore" className="secondary-button min-h-12">Về Khám phá</Link>
    </div>
  )
}
