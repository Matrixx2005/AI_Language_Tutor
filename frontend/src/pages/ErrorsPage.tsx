/** "Lỗi của tôi" (Tuần 7A): loại lỗi theo bảng phân loại, ví dụ từ CHÍNH bài làm đã chấm của người dùng, nút luyện lại. */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { MessageCircle, RefreshCw } from 'lucide-react'
import { api } from '../api/client'
import { MascotSlot } from '../components/MascotSlot'
import { EmptyState, ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { COPY } from '../copy/vi'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { groupErrors, lessonTitle, type ErrorGroup } from '../lib/progress'

export function ErrorsPage() {
  const navigate = useNavigate()
  const { errorTypes, lessons } = useLanguageInfo()
  const [groups, setGroups] = useState<ErrorGroup[] | null>(null)
  const [raw, setRaw] = useState<Parameters<typeof groupErrors> | null>(null)
  const [loadError, setLoadError] = useState<UiError | null>(null)
  const [practiceNotice, setPracticeNotice] = useState<string | null>(null)

  async function startPractice5(errorId: string, practiceTopic: string | null) {
    setPracticeNotice(null)
    try {
      const res = await api.createPracticeSet({
        target_error_type: errorId,
        target_lesson_id: practiceTopic,
        size: 5,
      })
      if (res.total === 0 && res.notice_vi) {
        setPracticeNotice(res.notice_vi)
        return
      }
      if (res.notice_vi) setPracticeNotice(res.notice_vi)
      const nextTopic = practiceTopic || res.exercises[0]?.document_id
      navigate(nextTopic ? `/learn?topic=${encodeURIComponent(nextTopic)}` : '/learn')
    } catch {
      if (practiceTopic) navigate(`/learn?topic=${encodeURIComponent(practiceTopic)}`)
    }
  }

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const [history, summary] = await Promise.all([api.exerciseHistory(), api.errorSummary()])
      setRaw([history, [], summary.top_error_types])
    } catch (caught) {
      setLoadError(toUiError(caught))
    }
  }, [])

  useEffect(() => { load() }, [load])
  // Tên loại lỗi có thể về sau lịch sử: nhóm lại khi đủ dữ liệu.
  useEffect(() => { if (raw) setGroups(groupErrors(raw[0], errorTypes, raw[2])) }, [raw, errorTypes])

  return (
    <div data-feature="learn" className="mx-auto max-w-3xl space-y-6">
      <header className="flex items-center gap-4">
        <MascotSlot feature="learn" mood="think" />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight strong-text">Lỗi của tôi</h1>
          <p className="text-sm muted-text">Sai là một phần của học. Đây là những lỗi bạn hay gặp và cách luyện lại.</p>
        </div>
      </header>

      {loadError && <ErrorState error={loadError} onRetry={load} />}
      {practiceNotice && (
        <div role="status" className="rounded-xl border border-[var(--base-border)] bg-[var(--chat-soft)] px-4 py-3 text-sm font-medium text-[var(--base-text)]">
          {practiceNotice}
        </div>
      )}
      {!loadError && !groups && <LoadingState />}
      {groups && groups.length === 0 && (
        <EmptyState title="Chưa có lỗi nào" action={<button type="button" className="feature-button" onClick={() => navigate('/learn')}>Làm bài ngay</button>}>
          Khi bạn làm sai một bài đã chấm, lỗi sẽ được ghi lại ở đây kèm ví dụ của chính bạn.
        </EmptyState>
      )}

      {groups?.map((g) => (
        <section key={g.id} className="card px-5 py-5" aria-labelledby={`err-${g.id}`}>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <h2 id={`err-${g.id}`} className="text-lg font-semibold">{g.name}</h2>
              {g.description && <p className="mt-1 text-sm muted-text">{g.description}</p>}
            </div>
            <span className="chip status-warning">{g.count} lần</span>
          </div>
          {g.example && <p className="mt-3 text-sm"><span className="muted-text">Ví dụ chung: </span><s>{g.example.wrong}</s> → <strong>{g.example.right}</strong></p>}
          {g.examples.length > 0 && (
            <ul className="mt-3 space-y-2 text-sm" aria-label="Ví dụ từ bài làm của bạn">
              {g.examples.map((e, i) => (
                <li key={`${e.at}-${i}`} className="feature-card px-3 py-2">
                  {e.prompt && <p className="muted-text">{e.prompt}</p>}
                  <p>Bạn viết: <span className="font-medium">{e.answer}</span>{e.correct && <> · Đúng là: <strong>{e.correct}</strong></>}</p>
                </li>
              ))}
            </ul>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            {g.practiceTopic && (
              <button
                type="button"
                className="feature-button"
                onClick={() => startPractice5(g.id, g.practiceTopic)}
              >
                <RefreshCw size={15} aria-hidden="true" />
                {COPY.PRACTICE_5_FOR_ERROR}
                <span className="sr-only"> ({lessonTitle(lessons, g.practiceTopic)})</span>
              </button>
            )}
            <button
              type="button"
              className="secondary-button inline-flex items-center gap-1.5 text-sm"
              onClick={() => navigate(`/chat?mode=explain`)}
            >
              <MessageCircle size={15} aria-hidden="true" />
              {COPY.ASK_TUTOR_ABOUT_ERROR}
            </button>
          </div>
        </section>
      ))}
    </div>
  )
}
