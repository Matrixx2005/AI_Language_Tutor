/**
 * Tuần 13 (B4 — sau đăng ký, sản phẩm, KHÔNG thuộc thí nghiệm): Giáo viên ảo, hội thoại nhiều lượt bản chữ.
 * Màn: chọn kịch bản (thẻ khối xếp) → hội thoại (bong bóng như chat, mục tiêu, bộ đếm lượt, chip sửa lỗi, nút nghe)
 * → tóm tắt (≤ 3 lỗi "gợi ý", từ mục tiêu, "Luyện 5 câu"). Cờ TEACHER_ENABLED tắt → "Tính năng chưa mở".
 * Không micro, không nhận giọng. Dùng lại thang cỡ chữ A-/A+ của chat.
 */
import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Flag, Lightbulb, Send, Volume2 } from 'lucide-react'
import { api, ApiRequestError } from '../api/client'
import { Buddy } from '../components/buddy/Buddy'
import { ErrorState, LoadingState, toUiError, type UiError } from '../components/States'
import { BrickBadge, BrickCard } from '../components/ui'
import { useBuddy } from '../lib/buddy'
import { CHAT_SCALES, readChatScale, stepChatScale, writeChatScale, type ChatScale } from '../lib/chatCards'
import { isSpeechSupported, speakEnglish } from '../lib/speech'
import {
  correctionChipText,
  isInputLocked,
  practiceLink,
  safeTeacherText,
  touchClass,
  turnCounterText,
  type TeacherScenarioList,
  type TeacherSessionState,
} from '../lib/teacher'
import { tr } from '../i18n.ts'

type View = 'loading' | 'disabled' | 'error' | 'pick' | 'talk' | 'summary'

export function TeacherPage() {
  const navigate = useNavigate()
  const buddy = useBuddy()
  const [view, setView] = useState<View>('loading')
  const [list, setList] = useState<TeacherScenarioList | null>(null)
  const [session, setSession] = useState<TeacherSessionState | null>(null)
  const [error, setError] = useState<UiError | null>(null)
  const [draft, setDraft] = useState('')
  const [sending, setSending] = useState(false)
  const [scale, setScale] = useState<ChatScale>(() => readChatScale())
  const [announce, setAnnounce] = useState('')
  const endRef = useRef<HTMLDivElement>(null)
  const age = list?.age_group
  const touch = touchClass(age)
  // Đã dùng hết số phiên trong ngày: khóa thẻ kịch bản và nói rõ lý do (trước đây bấm vào mới báo "gia sư AI đang bận").
  const dayFull = !!list && list.sessions_today >= list.max_sessions_per_day
  const speech = isSpeechSupported()

  useEffect(() => {
    let active = true
    api.teacherScenarios()
      .then((data) => { if (active) { setList(data); setView('pick') } })
      .catch((caught) => {
        if (!active) return
        if (caught instanceof ApiRequestError && caught.code === 'teacher_disabled') setView('disabled')
        else { setError(toUiError(caught)); setView('error') }
      })
    return () => { active = false }
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end' })
  }, [session?.turns.length])

  function changeScale(delta: -1 | 1) {
    setScale((prev) => { const next = stepChatScale(prev, delta); writeChatScale(next); return next })
  }

  async function start(scenarioId: string) {
    setError(null)
    try {
      const s = await api.createTeacherSession(scenarioId)
      setSession(s)
      setView('talk')
      setAnnounce(tr('Bắt đầu: {0}', s.scenario_title_vi))
    } catch (caught) {
      setError(toUiError(caught))
    }
  }

  async function send(content: string) {
    if (!session || sending || isInputLocked(session)) return
    setSending(true)
    setError(null)
    const text = content.trim()
    setSession({ ...session, turns: [...session.turns, { role: 'user', content: text || tr('(Mình bí rồi)'), corrections: [] }] })
    try {
      const r = await api.sendTeacherTurn(session.session_id, text)
      setSession((prev) => prev && {
        ...prev,
        turn_count: r.turn_count,
        max_turns: r.max_turns,
        locked: r.locked,
        turns: [...prev.turns, { role: 'teacher', content: r.reply, corrections: r.corrections }],
      })
      setDraft('')
      setAnnounce(tr('Giáo viên: {0}', safeTeacherText(r.reply)))
    } catch (caught) {
      setSession((prev) => prev && { ...prev, turns: prev.turns.slice(0, -1) })
      const ui = toUiError(caught)
      setError(ui)
      if (caught instanceof ApiRequestError && (caught.code === 'teacher_session_closed' || caught.code === 'teacher_turn_limit')) {
        setSession((prev) => prev && { ...prev, locked: true, status: caught.code === 'teacher_session_closed' ? 'expired' : prev.status })
      }
    } finally {
      setSending(false)
    }
  }

  async function finish() {
    if (!session) return
    try {
      const s = await api.endTeacherSession(session.session_id)
      setSession(s)
      setView('summary')
      setAnnounce(tr('Đã kết thúc phiên. Xem tóm tắt bên dưới.'))
    } catch (caught) {
      setError(toUiError(caught))
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    if (draft.trim()) void send(draft)
  }

  const scaleControls = (
    <div className="inline-flex items-center gap-1" role="group" aria-label={tr('Điều chỉnh cỡ chữ')}>
      <button type="button" onClick={() => changeScale(-1)} disabled={scale <= CHAT_SCALES[0]} aria-label={tr('Giảm cỡ chữ')}
        className={`grid ${touch} place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] font-display tscale-sm font-extrabold disabled:opacity-45`}>A-</button>
      <button type="button" onClick={() => changeScale(1)} disabled={scale >= CHAT_SCALES[CHAT_SCALES.length - 1]} aria-label={tr('Tăng cỡ chữ')}
        className={`grid ${touch} place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] font-display tscale-sm font-extrabold disabled:opacity-45`}>A+</button>
    </div>
  )

  const locked = isInputLocked(session)

  return (
    <div data-feature="chat" style={{ '--chat-scale': String(scale) } as CSSProperties}
      className="chat-scaled mx-auto flex max-w-[860px] flex-col gap-4 px-1">
      <p className="sr-only" aria-live="polite" role="status">{announce}</p>

      {view === 'loading' && <LoadingState label={tr('Đang tải kịch bản…')} />}

      {view === 'disabled' && (
        <BrickCard className="p-6 text-center" aria-label={tr('Tính năng chưa mở')}>
          <h1 className="font-display tscale-2xl font-extrabold">{tr('Tính năng chưa mở')}</h1>
          <p className="mt-2 tscale-sm muted-text">{tr('Giáo viên ảo đang được chuẩn bị. Bạn quay lại sau nhé! Trong lúc chờ, hãy hỏi gia sư hoặc làm bài tập.')}</p>
          <button type="button" className={`brick-btn brick-btn--blue mt-4 ${touch}`} onClick={() => navigate('/chat')}>{tr('Hỏi gia sư')}</button>
        </BrickCard>
      )}

      {view === 'error' && error && <ErrorState error={error} />}

      {age === 'child' && (view === 'pick' || view === 'talk') && (
        <p
          data-testid="teacher-child-mode-hint"
          className="status-info flex flex-wrap items-center gap-1.5 rounded-2xl px-4 py-2 tscale-sm"
        >
          <span>{tr('Đang dùng chế độ cho bé. Muốn đổi sang người lớn?')}</span>
          <Link
            to="/profile"
            className="inline-flex min-h-12 items-center rounded-xl px-2 font-extrabold underline underline-offset-2"
          >
            {tr('Vào Hồ sơ.')}
          </Link>
        </p>
      )}

      {view === 'pick' && list && (
        <section aria-labelledby="teacher-pick-title" className="space-y-4">
          <header className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 id="teacher-pick-title" className="font-display tscale-2xl font-extrabold">{tr('Nói chuyện với giáo viên')}</h1>
              <p className="tscale-sm muted-text">
                {tr('Chọn một tình huống. Mỗi phiên tối đa {0} lượt · hôm nay {1}/{2} phiên.', list.max_turns, list.sessions_today, list.max_sessions_per_day)}
              </p>
            </div>
            {scaleControls}
          </header>
          {error && <ErrorState error={error} compact />}
          {dayFull && !error && (
            <p role="status" className="status-info rounded-2xl px-4 py-3 tscale-sm font-semibold" data-testid="teacher-day-full">
              {tr('Hôm nay bạn đã luyện đủ {0} phiên rồi. Mai mình nói tiếp nhé!', list.max_sessions_per_day)}
            </p>
          )}
          <ul className="grid gap-3 sm:grid-cols-2">
            {list.scenarios.map((s) => (
              <li key={s.scenario_id}>
                <button type="button" onClick={() => void start(s.scenario_id)} data-testid={`scenario-${s.scenario_id}`} disabled={dayFull}
                  className={`brick-card w-full p-4 text-left ${touch}`} aria-label={tr('Bắt đầu kịch bản {0}', s.title_vi)}>
                  <span className="flex items-center gap-3">
                    <span className="tscale-3xl" aria-hidden="true">{s.emoji}</span>
                    <span className="min-w-0">
                      <strong className="block font-display tscale-lg">{s.title_vi}</strong>
                      <span className="block tscale-xs muted-text">{tr('Trình độ {0}', s.levels.join(', '))}</span>
                    </span>
                    {s.suitable && <BrickBadge>{tr('Hợp trình độ')}</BrickBadge>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {view === 'talk' && session && (
        <section aria-label={tr('Hội thoại với giáo viên')} className="flex flex-col gap-3">
          <header className="flex flex-wrap items-center justify-between gap-2 rounded-3xl border-2 border-[var(--base-border)] bg-[var(--base-surface)] px-4 py-3">
            <div className="min-w-0">
              <h1 className="font-display truncate tscale-xl font-extrabold">{session.scenario_title_vi}</h1>
              <p className="tscale-sm font-bold" aria-label={tr('Lượt {0} trên {1}', session.turn_count, session.max_turns)} data-testid="turn-counter">
                {tr('Lượt {0}', turnCounterText(session.turn_count, session.max_turns))}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {scaleControls}
              <button type="button" onClick={() => void finish()} className={`brick-btn brick-btn--orange ${touch}`}>
                <Flag size={16} aria-hidden="true" />{' '}{tr('Kết thúc')}
              </button>
            </div>
          </header>

          {session.goals.length > 0 && (
            <div className="status-info rounded-2xl px-4 py-2.5 tscale-sm" aria-label={tr('Mục tiêu phiên')}>
              <strong>{tr('Mục tiêu:')}</strong>
              <ul className="ml-4 list-disc">
                {session.goals.map((g) => <li key={g.label_vi}>{g.label_vi}{g.words.length > 0 ? ` (${g.words.join(', ')})` : ''}</li>)}
              </ul>
            </div>
          )}

          <div className="space-y-4 rounded-3xl border-2 border-[var(--base-border)] bg-[var(--base-page)]/60 px-3 py-4" aria-live="polite" aria-label={tr('Nội dung hội thoại')}>
            {session.turns.map((t, i) => t.role === 'user' ? (
              <div key={i} className="flex justify-end">
                <p className="chat-bubble-user max-w-[85%] whitespace-pre-wrap break-words px-4 py-3 tscale-sm font-bold">{t.content}</p>
              </div>
            ) : (
              <div key={i} className="flex items-start gap-2.5">
                <span className="mt-1 shrink-0" aria-hidden="true"><Buddy kind={buddy.kind} color={buddy.color} size={36} /></span>
                <div className="chat-bubble-tutor min-w-0 max-w-[90%] px-4 py-3 tscale-sm">
                  <p className="whitespace-pre-wrap break-words">{safeTeacherText(t.content)}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    {speech && (
                      <button type="button" onClick={() => speakEnglish(safeTeacherText(t.content), 0.9)} aria-label={tr('Nghe câu của giáo viên')}
                        className={`inline-flex ${touch} items-center justify-center gap-1 rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] px-2 tscale-xs font-bold`}>
                        <Volume2 size={16} aria-hidden="true" /> {tr('Nghe')}
                      </button>
                    )}
                  </div>
                  {t.corrections.length > 0 && (
                    <ul className="mt-2 space-y-2" aria-label={tr('Sửa lỗi nhẹ nhàng')}>
                      {t.corrections.map((c) => (
                        <li key={`${c.code}-${c.right}`} data-testid="correction-card"
                          className="rounded-2xl border-2 border-[var(--info-border)] bg-[var(--info-soft)] px-3 py-2 tscale-sm text-[var(--info-text)]">
                          <p data-testid="correction-chip" className="font-bold">{correctionChipText(c)}</p>
                          <p className="mt-0.5">
                            <span className="muted-text">{tr('Bạn viết:')}{' '}</span><span className="line-through decoration-1">{c.wrong}</span>
                            <span aria-hidden="true"> → </span><span className="sr-only">{' '}{tr('nên nói')}{' '}</span><strong>{c.right}</strong>
                          </p>
                          {c.explain_vi && <p data-testid="correction-explain" className="mt-0.5">💡 {c.explain_vi}</p>}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            ))}
            {sending && <p role="status" className="tscale-sm font-bold muted-text">{tr('Giáo viên đang nghĩ…')}</p>}
            <div ref={endRef} />
          </div>

          {error && <ErrorState error={error} compact />}
          {locked && <p className="status-info rounded-2xl px-4 py-2.5 tscale-sm" role="status">{tr('Hết lượt rồi! Bấm “Kết thúc” để xem tóm tắt nhé.')}</p>}

          <form onSubmit={submit} className="flex flex-wrap items-end gap-2 rounded-3xl border-2 border-[var(--base-border)] bg-[var(--base-surface)] p-3">
            <label htmlFor="teacher-input" className="sr-only">{tr('Câu trả lời của bạn (tiếng Anh)')}</label>
            <textarea id="teacher-input" value={draft} onChange={(e) => setDraft(e.target.value)} disabled={locked || sending}
              maxLength={list?.max_message_chars ?? 300} rows={2} placeholder={locked ? tr('Đã hết lượt') : tr('Trả lời bằng tiếng Anh…')}
              className="min-w-0 flex-1 basis-56 rounded-xl border-2 border-[var(--base-border)] px-3 py-2 tscale-base disabled:opacity-60" />
            <button type="button" onClick={() => void send('')} disabled={locked || sending}
              className={`brick-btn brick-btn--yellow ${touch}`} aria-label={tr('Mình bí rồi, gợi ý giúp mình')}>
              <Lightbulb size={16} aria-hidden="true" />{' '}{tr('Bí rồi')}
            </button>
            <button type="submit" disabled={locked || sending || !draft.trim()} className={`brick-btn brick-btn--green ${touch}`}>
              <Send size={16} aria-hidden="true" />{' '}{tr('Gửi')}
            </button>
          </form>
        </section>
      )}

      {view === 'summary' && session?.summary && (
        <section aria-labelledby="teacher-summary-title" className="space-y-4">
          <header className="flex flex-wrap items-center justify-between gap-2">
            <h1 id="teacher-summary-title" className="font-display tscale-2xl font-extrabold">{tr('Tóm tắt phiên: {0}', session.scenario_title_vi)}</h1>
            {scaleControls}
          </header>
          <BrickCard className="space-y-3 p-4">
            <p className="font-bold">{tr('Bạn đã nói {0}/{1} lượt. Giỏi lắm!', session.summary.turns, session.summary.max_turns)}</p>
            <div>
              <h2 className="font-display tscale-lg font-extrabold">{tr('Điểm cần luyện thêm')}</h2>
              {session.summary.top_errors.length === 0 && <p className="tscale-sm muted-text">{tr('Chưa thấy lỗi nào cần luyện thêm.')}</p>}
              <ul className="mt-2 space-y-2">
                {session.summary.top_errors.slice(0, 3).map((e) => (
                  <li key={e.code} className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-[var(--info-soft)] px-3 py-2 tscale-sm">
                    <span>
                      <strong>{e.code}</strong>{' '}{tr('({0}) · {1} lần', e.label, e.count)}
                      {e.example && <span className="block tscale-xs">{tr('Nói tự nhiên hơn: “{0}”{1}', e.example.right, e.example.explain_vi ? ` — ${e.example.explain_vi}` : '')}</span>}
                    </span>
                    <button type="button" className={`brick-btn brick-btn--blue ${touch}`} onClick={() => navigate(practiceLink(e.code))}>{tr('Luyện 5 câu')}</button>
                  </li>
                ))}
              </ul>
              <p className="mt-1 tscale-xs muted-text">{session.summary.taxonomy_note}</p>
            </div>
            <div>
              <h2 className="font-display tscale-lg font-extrabold">{tr('Từ mục tiêu')}</h2>
              <ul className="mt-1 space-y-1 tscale-sm">
                {session.summary.goals.map((g) => (
                  <li key={g.label_vi}>
                    {g.achieved === true ? '✅' : g.achieved === false ? '⏳' : '•'} {g.label_vi}
                    {g.words.length > 0 && <span className="muted-text">{' '}{tr('— đã dùng: {0}', g.used_words.length ? g.used_words.join(', ') : tr('chưa'))}</span>}
                  </li>
                ))}
              </ul>
            </div>
          </BrickCard>
          <button type="button" className={`brick-btn brick-btn--green ${touch}`}
            onClick={() => { setSession(null); setView('pick'); setError(null); api.teacherScenarios().then(setList).catch(() => undefined) }}>
            {tr('Phiên mới')}
          </button>
        </section>
      )}
    </div>
  )
}
