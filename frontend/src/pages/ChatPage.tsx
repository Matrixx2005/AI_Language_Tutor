import { useCallback, useEffect, useRef, useState, type CSSProperties, type FormEvent, type KeyboardEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AlertTriangle, FileQuestion, History, Info, MessageSquarePlus, RotateCcw, Send, X } from 'lucide-react'
import { ApiRequestError, api } from '../api/client'
import { AnimatedBuddy } from '../components/buddy/AnimatedBuddy'
import { Buddy } from '../components/buddy/Buddy'
import { ChatTutorCards } from '../components/ChatTutorCards'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { MascotSlot } from '../components/MascotSlot'
import { NotUnderstoodPanel, TutorAside, TutorFollowUps, TutorNotice } from '../components/chat/TutorParts'
import { useCountdown } from '../hooks/useCountdown'
import { canRetry, isLimitCode, isLlmCode, messageForCode } from '../lib/apiErrors'
import { COPY } from '../copy/vi'
import { useChatQuota } from '../hooks/useChatQuota'
import { useBuddy } from '../lib/buddy'
import { useMediaQuery } from '../hooks/useMediaQuery'
import { RIGHT_RAIL_MIN_PX } from '../lib/nav'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { SESSION_SWITCH_LOCKED_REASON, charCount, collapseRetriedTurns, composerRows, followUpChips, isForCurrentSession, notUnderstoodStep, pickSession, type FollowUpChip, practiceTarget, practiceUrl, precedingUserContent, analysisErrorTypes } from '../lib/chat'
import { CHAT_SCALES, isSourceQuery, readChatScale, stepChatScale, writeChatScale, type ChatScale } from '../lib/chatCards'
import { answerBasis, orderSources, ragModeLabel } from '../lib/rag'
import { humanizeLessonCodes } from '../lib/progress'
import { formatWait, formatWaitApprox } from '../lib/time'
import { confidenceLabelVi, getQuickMode, splitHighlightSpan } from '../lib/tutorModes'
import type { ChatMessage, ChatSource, ChatSession, NotUnderstoodResponse, RagConfig, RagMode, TextAnalysisResult, TutorMode } from '../types'
import { SaveWordButton } from '../components/vocab/SaveWordButton'
import { Icon, type IconName } from '../components/Icon'
import { tr } from '../i18n.ts'

const MAX_CHARS = 2000
const FALLBACK_WAIT_SECONDS = 10

type LoadState = 'loading' | 'ready' | 'error'
interface UiError { code: string; message: string }
interface Pending { content: string; state: 'sending' | 'failed'; error?: UiError }

/** 5 chip chế độ thân thiện ánh xạ sang `tutor_mode` hiện có của backend. */
/** Chip gợi ý khi chưa có tin nhắn (tối ưu giao diện mục 5): nhãn ngắn, câu gửi đi đầy đủ như người dùng gõ. */
export const STARTER_CHIPS: readonly { label: string; text: string; icon: IconName }[] = [
  { label: tr('Giải thích in/on/at'), text: tr('Giải thích giúp mình cách dùng in, on, at nhé.'), icon: 'bulb' },
  { label: tr('Sửa câu của mình'), text: tr('Mình muốn bạn sửa giúp một câu tiếng Anh của mình.'), icon: 'pen' },
  { label: tr('Dịch giúp mình'), text: tr('Bạn dịch giúp mình một câu sang tiếng Anh nhé.'), icon: 'chat' },
  { label: tr('Cho ví dụ'), text: tr('Cho mình vài ví dụ dễ hiểu về một điểm ngữ pháp nhé.'), icon: 'book' },
]

export const CHAT_MODE_CHIPS: readonly { id: Exclude<TutorMode, 'explain_attempt'>; label: string; hint: string }[] = [
  { id: 'explain', label: tr('Giải thích'), hint: tr('Hỏi quy tắc ngữ pháp hoặc cách dùng tiếng Anh.') },
  { id: 'analyze_text', label: tr('Kiểm tra câu của mình'), hint: tr('Gõ câu tiếng Anh của bạn, mình sẽ xem giúp.') },
  { id: 'vocab', label: tr('Từ vựng'), hint: tr('Hỏi nghĩa, cách dùng và ví dụ dễ nhớ cho từ mới.') },
  { id: 'compare', label: tr('So sánh'), hint: tr('So sánh hai từ hoặc hai cấu trúc dễ nhầm lẫn.') },
  { id: 'check_translation', label: tr('Dịch'), hint: tr('Gửi câu tiếng Việt và bản dịch để mình góp ý tự nhiên hơn.') },
] as const

function toUiError(caught: unknown): UiError {
  if (caught instanceof ApiRequestError) return { code: caught.code, message: messageForCode(caught.code, caught.message) }
  return { code: 'unknown', message: messageForCode(null) }
}

export function ChatPage() {
  const navigate = useNavigate()
  const buddy = useBuddy()
  const { errorNames } = useLanguageInfo()
  const [userLevel, setUserLevel] = useState('A1')
  const [chatScale, setChatScale] = useState<ChatScale>(() => readChatScale())
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [sessionsState, setSessionsState] = useState<LoadState>('loading')
  const wide = useMediaQuery(`(min-width: ${RIGHT_RAIL_MIN_PX}px)`)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  /** Thẻ giải thích soạn sẵn; `messageId` null = mở từ dải "hết lượt". */
  const [notUnderstood, setNotUnderstood] = useState<{ messageId: string | null; data: NotUnderstoodResponse } | null>(null)
  /** Số lần bấm "Chưa hiểu", đếm riêng từng câu trả lời. */
  const [stuckCounts, setStuckCounts] = useState<Record<string, number>>({})
  const [notUnderstoodBusy, setNotUnderstoodBusy] = useState(false)
  const [forceSourcesForId, setForceSourcesForId] = useState<string | null>(null)
  const [selectedId, setSelectedIdState] = useState<string | null>(null)
  const selectedIdRef = useRef<string | null>(null)
  const sendingRef = useRef(false)

  const setSelectedId = useCallback((id: string | null) => {
    selectedIdRef.current = id
    setSelectedIdState(id)
  }, [])

  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [messagesState, setMessagesState] = useState<LoadState>('ready')
  const [pending, setPending] = useState<Pending | null>(null)
  const [retryingMessageId, setRetryingMessageId] = useState<string | null>(null)
  const [text, setText] = useState('')
  const [composerFocused, setComposerFocused] = useState(false)
  const [composerError, setComposerError] = useState('')
  const [limitError, setLimitError] = useState<UiError | null>(null)
  const [showSessions, setShowSessions] = useState(false)
  const [creating, setCreating] = useState(false)
  const [ragConfig, setRagConfig] = useState<RagConfig | null>(null)
  const [ragMode, setRagMode] = useState<RagMode | ''>('')
  const [tutorMode, setTutorMode] = useState<TutorMode>('explain')
  const [turnMeta, setTurnMeta] = useState<Record<string, { mode?: TutorMode; analysis?: TextAnalysisResult | null; vocabWord?: string | null }>>({})
  const [savedErrors, setSavedErrors] = useState<Record<string, boolean>>({})
  const [safetyNotice, setSafetyNotice] = useState('')
  const countdown = useCountdown()
  const { quota, exhausted, refresh: refreshQuota } = useChatQuota()
  const [searchParams, setSearchParams] = useSearchParams()
  const attemptId = searchParams.get('attempt')
  const clearAttempt = useCallback(() => setSearchParams({}, { replace: true }), [setSearchParams])
  const endRef = useRef<HTMLDivElement>(null)
  const createdWhileSendingRef = useRef<string | null>(null)
  const skipNextSelectLoadRef = useRef<string | null>(null)

  useEffect(() => {
    if (attemptId) setText((t) => t || tr('Vì sao bài này mình chưa đúng? Giải thích giúp mình nhé.'))
  }, [attemptId])

  useEffect(() => {
    let active = true
    Promise.resolve(api.getMyProfile?.()).then((p) => {
      if (active && p?.current_level_code) setUserLevel(p.current_level_code)
    }).catch(() => {})
    return () => { active = false }
  }, [])

  function changeScale(delta: -1 | 1) {
    setChatScale((prev) => {
      const next = stepChatScale(prev, delta)
      writeChatScale(next)
      return next
    })
  }

  /** Thẻ giải thích soạn sẵn (0 LLM). Trả false khi bài chưa có ví dụ soạn sẵn. */
  async function showPrepared(tier: 1 | 2 | 3, lessonId: string, messageId: string | null): Promise<boolean> {
    setNotUnderstoodBusy(true)
    setComposerError('')
    try {
      const data = await api.chatNotUnderstood({ tier, lesson_id: lessonId })
      if (data.tier === 2 && (data.examples ?? []).length === 0) return false
      setNotUnderstood({ messageId, data })
    } catch {
      setComposerError(COPY.QUICK_CARD_ERROR)
    } finally {
      setNotUnderstoodBusy(false)
    }
    return true
  }

  /** Hết lượt hỏi: thẻ học nhanh tất định (0 LLM) của bài vừa trò chuyện, không có thì bài được gợi ý. */
  async function openQuickCard(messageId: string | null = null) {
    const lessonId = lastCited?.document_id ?? await Promise.resolve(api.learnRecommendations()).then((res) => res.recommendations[0]?.lesson_id).catch(() => undefined)
    if (lessonId) await showPrepared(3, lessonId, messageId)
    else navigate('/learn')
  }

  /** Điền câu cố định vào ô nhập; người học tự bấm Gửi nên chip không bao giờ tự gọi LLM. */
  function fillComposer(content: string) {
    if (content) setText(content)
    inputRef.current?.focus()
  }

  async function onNotUnderstood(messageId: string, lessonId: string | null) {
    const count = stuckCounts[messageId] ?? 0
    const step = notUnderstoodStep(count, lessonId, exhausted)
    if (!step) return
    if (step.kind === 'ask') {
      if (sending || waiting) return
      setStuckCounts((prev) => ({ ...prev, [messageId]: count + 1 }))
      void send(step.tier === 1 ? COPY.TUTOR_ASK_SIMPLER : COPY.TUTOR_ASK_EXAMPLES)
      return
    }
    setStuckCounts((prev) => ({ ...prev, [messageId]: count + 1 }))
    if (step.kind === 'quota_card') await openQuickCard(messageId)
    // Bài chưa có ví dụ soạn sẵn thì sang luôn thẻ học nhanh của bài, vẫn 0 LLM.
    else if (!(await showPrepared(step.tier, step.lessonId, messageId))) await showPrepared(3, step.lessonId, messageId)
  }

  async function onFollowUp(chip: FollowUpChip, messageId: string, lessonId: string | null, practiceTo: string | null) {
    if (chip === 'practice') { if (practiceTo) navigate(practiceTo) }
    else if (chip === 'check') { setTutorMode('analyze_text'); fillComposer('') }
    else if (!lessonId || !(await showPrepared(2, lessonId, messageId))) fillComposer(COPY.TUTOR_ASK_EXAMPLES)
  }

  const loadSessions = useCallback(async (preferredId: string | null) => {
    try {
      const list = await api.listChatSessions()
      setSessions(list)
      setSessionsState('ready')
      return pickSession(list, preferredId)
    } catch {
      setSessionsState('error')
      return preferredId
    }
  }, [])

  const loadMessages = useCallback(async (sessionId: string) => {
    setMessagesState('loading')
    try {
      const list = await api.listChatMessages(sessionId)
      if (!isForCurrentSession(sessionId, selectedIdRef.current)) return
      setMessages(list)
      setMessagesState('ready')
    } catch {
      if (isForCurrentSession(sessionId, selectedIdRef.current)) setMessagesState('error')
    }
  }, [])

  useEffect(() => {
    let active = true
    setMessagesState('loading')
    loadSessions(null).then((id) => {
      if (!active || selectedIdRef.current) return
      if (id) {
        skipNextSelectLoadRef.current = id
        setSelectedId(id)
        void loadMessages(id)
      } else {
        setMessagesState('ready')
        setSelectedId(null)
      }
    })
    return () => { active = false }
  }, [loadSessions, loadMessages, setSelectedId])

  useEffect(() => {
    let active = true
    api.getRagConfig().then((cfg) => { if (active) setRagConfig(cfg) }).catch(() => { if (active) setRagConfig(null) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (selectedId && selectedId === createdWhileSendingRef.current) {
      createdWhileSendingRef.current = null
      return
    }
    if (selectedId && selectedId === skipNextSelectLoadRef.current) {
      skipNextSelectLoadRef.current = null
      return
    }
    setPending(null)
    setComposerError('')
    setForceSourcesForId(null)
    if (selectedId) loadMessages(selectedId)
    else setMessages([])
  }, [selectedId, loadMessages])

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end' })
  }, [messages, pending])

  async function newSession() {
    setCreating(true)
    try {
      const created = await api.createChatSession()
      setSessions((list) => [created, ...list.filter((s) => s.session_id !== created.session_id)])
      setSelectedId(created.session_id)
      setShowSessions(false)
    } catch (caught) {
      setComposerError(toUiError(caught).message)
    } finally {
      setCreating(false)
    }
  }

  async function send(content: string, retryOfMessageId: string | null = null) {
    const trimmed = content.trim()
    if (!trimmed || sendingRef.current || sessionsState === 'loading' || messagesState === 'loading') return

    // Mục 2.5: Nếu người dùng hỏi "nguồn ở đâu / lấy từ đâu / sao bạn biết" và đã có nguồn ở phản hồi trước → mở nguồn, KHÔNG gọi lại LLM
    if (!retryOfMessageId && isSourceQuery(trimmed)) {
      const lastWithSources = [...messages].reverse().find((m) => m.role === 'assistant' && m.sources && m.sources.length > 0)
      if (lastWithSources) {
        setForceSourcesForId(lastWithSources.message_id)
        return
      }
    }

    if (exhausted) return // máy chủ cũng sẽ từ chối; đã có dải "hết lượt" kèm thẻ học nhanh

    sendingRef.current = true
    setComposerError('')
    setLimitError(null)
    setRetryingMessageId(retryOfMessageId)
    setPending({ content: trimmed, state: 'sending' })

    let sessionId = selectedId
    try {
      if (!sessionId) {
        const created = await api.createChatSession()
        sessionId = created.session_id
        createdWhileSendingRef.current = sessionId
        setSessions((list) => [created, ...list])
        setSelectedId(sessionId)
      }
      const turn = await api.sendChatMessage(sessionId, trimmed, ragMode || undefined, attemptId ?? undefined, tutorMode)
      if (turn.pii_redacted && turn.output_filtered) {
        setSafetyNotice(tr('Thông tin cá nhân trong câu hỏi đã được che trước khi gửi AI, và câu trả lời đã được lọc an toàn.'))
      } else if (turn.pii_redacted) {
        setSafetyNotice(tr('Email hoặc số điện thoại/CCCD trong câu hỏi đã được tự động che trước khi gửi AI.'))
      } else if (turn.output_filtered) {
        setSafetyNotice(tr('Câu trả lời gốc đã được bộ lọc an toàn thay thế để phù hợp việc học tiếng Anh.'))
      } else {
        setSafetyNotice('')
      }
      setTurnMeta((prev) => ({
        ...prev,
        [turn.assistant_message.message_id]: { mode: turn.tutor_mode, analysis: turn.analysis ?? null, vocabWord: turn.vocab_word ?? null },
      }))
      if (attemptId) clearAttempt()
      if (!isForCurrentSession(sessionId, selectedIdRef.current)) {
        loadSessions(selectedIdRef.current)
        return
      }
      if (retryOfMessageId) await loadMessages(sessionId)
      else setMessages((list) => [...list, turn.user_message, turn.assistant_message])
      setPending(null)
      loadSessions(sessionId)
    } catch (caught) {
      const error = toUiError(caught)
      const retryAfter = caught instanceof ApiRequestError ? caught.retryAfterSeconds : undefined
      const current = isForCurrentSession(sessionId, selectedIdRef.current)
      if (isLlmCode(error.code) || error.code === 'internal_error') {
        if (sessionId) await loadMessages(sessionId)
        if (current) setPending(null)
        if (error.code === 'llm_rate_limited' || error.code === 'llm_quota_exhausted') {
          countdown.start(retryAfter ?? FALLBACK_WAIT_SECONDS)
        }
      } else if (isLimitCode(error.code)) {
        setLimitError(error)
        countdown.start(retryAfter ?? FALLBACK_WAIT_SECONDS)
        if (current) setPending({ content: trimmed, state: 'failed', error })
      } else if (error.code === 'attempt_not_graded' || error.code === 'exercise_attempt_not_found') {
        if (current) setPending(null)
        clearAttempt()
        setText(trimmed)
        setComposerError(error.message)
      } else if (!canRetry(error.code)) {
        if (current) setPending(null)
        setText(trimmed)
        setComposerError(error.message)
      } else {
        if (error.code === 'chat_session_not_found') loadSessions(null).then(setSelectedId)
        if (current) setPending({ content: trimmed, state: 'failed', error })
      }
    } finally {
      sendingRef.current = false
      setRetryingMessageId(null)
      void refreshQuota()
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (sendBlocked) return
    const content = text
    setText('')
    void send(content)
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  const sending = pending?.state === 'sending'
  const waiting = countdown.remaining > 0
  const dailyLimit = limitError?.code === 'chat_daily_limit_reached'
  const waitText = dailyLimit ? formatWaitApprox(countdown.remaining) : formatWait(countdown.remaining)
  const quickMode = getQuickMode(tutorMode)
  const activeChip = CHAT_MODE_CHIPS.find((c) => c.id === tutorMode) ?? CHAT_MODE_CHIPS[0]
  const effectiveMaxChars = quickMode.maxChars || MAX_CHARS
  const historyLoading = sessionsState === 'loading' || messagesState === 'loading'
  const sendBlocked = sending || waiting || exhausted || historyLoading || !text.trim()
  const blockedReason = exhausted ? COPY.QUOTA_OUT : sending ? tr('{0} đang nghĩ…', buddy.name) : waiting ? tr('Đợi {0}', waitText) : ''
  const counter = charCount(text.length, effectiveMaxChars)
  const isComposerCompact = !composerFocused && text.length === 0
  const activeRows = composerRows(text, composerFocused)

  async function saveErrorFromCard(key: string, errorType: string, documentId?: string | null) {
    if (savedErrors[key]) return
    try {
      await api.saveAnalysisError({ error_type: errorType, document_id: documentId ?? null })
      setSavedErrors((prev) => ({ ...prev, [key]: true }))
    } catch (caught) {
      setComposerError(toUiError(caught).message)
    }
  }

  const answers = messages.filter((m) => m.role === 'assistant' && m.status === 'ok')
  const latestAnswerId = answers.length > 0 ? answers[answers.length - 1].message_id : null
  // Chỉ nguồn được trích dẫn và có tên bài thật; mã bài thô thì bỏ.
  const lastCited = [...answers].reverse().flatMap((m) => orderSources(m.sources ?? [])).find((s) => s.cited) ?? null

  const visible = collapseRetriedTurns(messages).filter((_, index, list) => {
    if (!retryingMessageId) return true
    const retryIndex = list.findIndex((m) => m.message_id === retryingMessageId)
    return index !== retryIndex && index !== retryIndex - 1
  })
  const lastFailedId = (() => {
    const last = visible[visible.length - 1]
    return last && last.role === 'assistant' && last.status === 'error' ? last.message_id : null
  })()

  return (
    <div
      data-feature="chat"
      style={{ '--chat-scale': String(chatScale) } as CSSProperties}
      className={`chat-scaled mx-auto ${wide ? 'learn-layout max-w-[1180px]' : ''}`}
    >
    <div className="mx-auto flex min-h-[calc(100vh-8rem)] w-full min-w-0 max-w-[860px] flex-col">
      {/* Header gọn: avatar bạn đồng hành + tên + trình độ + A-/A+ + Lịch sử */}
      <header className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-3xl border-2 border-[var(--base-border)] bg-[var(--base-surface)] px-4 py-3 shadow-[0_5px_0_var(--base-border)]">
        <div className="flex min-w-0 items-center gap-3">
          <div className="relative shrink-0">
            <MascotSlot
              feature="chat"
              character
              still
              state={{ expression: sending ? 'think' : 'idle', reaction: null, bubble: null }}
              reactKey={sending ? 1 : 0}
            />
            <span className={`tutor-status ${exhausted ? '' : 'is-ready'}`} title={exhausted ? COPY.TUTOR_STATUS_OUT : COPY.TUTOR_STATUS_READY}>
              <span className="sr-only">{exhausted ? COPY.TUTOR_STATUS_OUT : COPY.TUTOR_STATUS_READY}</span>
            </span>
          </div>
          <div className="min-w-0">
            <h1 className="font-display truncate text-xl font-extrabold text-[var(--base-text)] sm:text-2xl">
              {COPY.TUTOR_TITLE}
            </h1>
            <p className="text-xs font-semibold text-[var(--base-muted)] sm:text-sm">
              {COPY.TUTOR_SUBTITLE(buddy.name, userLevel)}
            </p>
            {quota && !exhausted && (
              <p data-testid="quota-card" title={COPY.QUOTA_LEFT_HINT(quota.remaining!, quota.limit!)} className="inline-flex mt-1 min-h-7 items-center gap-1.5 rounded-full border border-[var(--fborder)] bg-[var(--soft)] px-2.5 text-xs font-extrabold text-[var(--base-text)]">
                <Icon name="chat" size={16} />{COPY.QUOTA_LEFT(quota.remaining!)}
              </p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <div className="inline-flex items-center gap-1" role="group" aria-label={tr('Điều chỉnh cỡ chữ')}>
            <button
              type="button"
              onClick={() => changeScale(-1)}
              disabled={chatScale <= CHAT_SCALES[0]}
              aria-label={tr('Giảm cỡ chữ')}
              className="grid size-12 place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] font-display text-sm font-extrabold text-[var(--base-text)] disabled:opacity-45"
            >
              A-
            </button>
            <button
              type="button"
              onClick={() => changeScale(1)}
              disabled={chatScale >= CHAT_SCALES[CHAT_SCALES.length - 1]}
              aria-label={tr('Tăng cỡ chữ')}
              className="grid size-12 place-items-center rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] font-display text-sm font-extrabold text-[var(--base-text)] disabled:opacity-45"
            >
              A+
            </button>
          </div>
          <button
            type="button"
            aria-expanded={showSessions}
            onClick={() => setShowSessions((v) => !v)}
            className="min-h-12 inline-flex items-center gap-1.5 rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-page)] px-3 text-xs font-bold text-[var(--base-text)]"
          >
            <History size={16} aria-hidden="true" />
            <span className="hidden sm:inline">{tr('Lịch sử')}</span> ({sessions.length})
          </button>
        </div>
      </header>

      <TutorNotice latestAnswerId={latestAnswerId} />

      {/* Ngăn kéo lịch sử trò chuyện (mở khi cần, không chiếm cột riêng) */}
      {showSessions && (
        <aside className="mb-4 rounded-2xl border-2 border-[var(--base-border)] bg-[var(--base-surface)] p-4 space-y-3" aria-label={tr('Danh sách cuộc trò chuyện')}>
          <div className="flex items-center justify-between gap-2">
            <button
              type="button"
              className="brick-btn brick-btn--green text-sm"
              onClick={newSession}
              disabled={creating || sending}
              title={sending ? SESSION_SWITCH_LOCKED_REASON : undefined}
            >
              <MessageSquarePlus size={16} aria-hidden="true" /> {creating ? tr('Đang tạo…') : tr('Cuộc trò chuyện mới')}
            </button>
            <button type="button" onClick={() => setShowSessions(false)} className="min-h-11 px-3 text-xs font-bold text-[var(--base-muted)]">
              {tr('Đóng')}
            </button>
          </div>
          {sessionsState === 'loading' && <Loading label={tr('Đang tải cuộc trò chuyện…')} />}
          {sessionsState === 'ready' && sessions.length > 0 && (
            <ul className="grid max-h-48 gap-1.5 overflow-y-auto sm:grid-cols-2">
              {sessions.map((s) => (
                <li key={s.session_id}>
                  <button
                    type="button"
                    disabled={sending}
                    onClick={() => { setSelectedId(s.session_id); setShowSessions(false) }}
                    className={`min-h-11 w-full rounded-xl px-3 py-2 text-left text-xs font-bold ${
                      s.session_id === selectedId
                        ? 'bg-[var(--soft)] text-[var(--strong)]'
                        : 'bg-[var(--base-page)] text-[var(--base-text)]'
                    }`}
                  >
                    <span className="block truncate">{s.title || tr('Cuộc trò chuyện mới')}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>
      )}

      {safetyNotice && <p role="status" aria-live="polite" className="status-info mb-3 rounded-2xl px-4 py-2.5 text-sm">{safetyNotice}</p>}
      {attemptId && (
        <div role="status" className="status-info mb-3 flex flex-wrap items-start gap-3 rounded-2xl px-4 py-3 text-sm">
          <FileQuestion size={18} aria-hidden="true" className="mt-0.5 shrink-0" />
          <p className="min-w-0 flex-1">{tr('Câu hỏi tiếp theo sẽ kèm')}{' '}<strong>{tr('bài làm đã chấm')}</strong>{' '}{tr('của bạn.')}</p>
          <button type="button" className="ghost-button min-h-11" onClick={clearAttempt}><X size={14} aria-hidden="true" />{' '}{tr('Bỏ đính kèm')}</button>
        </div>
      )}

      {/* Vùng hội thoại chính */}
      <section className="flex flex-1 flex-col rounded-3xl border-2 border-[var(--base-border)] bg-[var(--base-page)]/60">
        <div className="flex-1 space-y-5 overflow-y-auto px-3 py-5 sm:px-5" aria-live="polite" aria-label={tr('Nội dung hội thoại')}>
          {messagesState === 'loading' && <Loading label={tr('Đang tải lịch sử trò chuyện…')} />}
          {messagesState === 'error' && (
            <div className="space-y-3 py-8 text-center">
              <FormMessage>{tr('Không tải được lịch sử trò chuyện.')}</FormMessage>
              {selectedId && <button type="button" className="secondary-button min-h-11" onClick={() => loadMessages(selectedId)}>{tr('Thử lại')}</button>}
            </div>
          )}
          {messagesState === 'ready' && visible.length === 0 && !pending && (
            <div className="mx-auto max-w-md py-10 text-center space-y-3">
              <AnimatedBuddy kind={buddy.kind} color={buddy.color} size={84} title={buddy.name} />
              <h2 className="font-display text-xl font-extrabold text-[var(--base-text)]">
                {tr('Chào bạn! Mình là {0}', buddy.name)}
              </h2>
              <p className="text-sm text-[var(--base-muted)]">
                {tr('Hỏi mình bất kỳ điểm ngữ pháp, từ vựng hay câu tiếng Anh nào bạn đang băn khoăn nhé.')}
              </p>
              {/* Tối ưu giao diện mục 5: chip gợi ý — bấm = gửi đúng câu đó như người dùng tự gõ (cùng hàm send). */}
              <ul className="flex flex-wrap justify-center gap-2 pt-2" aria-label={tr('Gợi ý câu hỏi')}>
                {STARTER_CHIPS.map((c) => (
                  <li key={c.label}>
                    <button type="button" className="starter-chip" disabled={sending || waiting || exhausted || historyLoading} onClick={() => void send(c.text)}><Icon name={c.icon} size={20} />{c.label}</button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {visible.map((m, idx) => {
            if (m.role === 'user') {
              return (
                <div key={m.message_id} className="flex justify-end">
                  <p className="chat-bubble-user max-w-[85%] whitespace-pre-wrap break-words px-4 py-3 text-sm font-bold">
                    {m.content}
                  </p>
                </div>
              )
            }
            if (m.status === 'error') {
              const prevText = m.message_id === lastFailedId && !pending ? precedingUserContent(visible, idx) : null
              return (
                <div key={m.message_id} className="flex items-start gap-2.5">
                  <span className="mt-1 shrink-0" aria-hidden="true"><Buddy kind={buddy.kind} color={buddy.color} size={36} /></span>
                  <div role="alert" className="max-w-[85%] rounded-2xl border-2 border-[var(--wrong-border)] bg-[var(--wrong-soft)] px-4 py-3 text-sm text-[var(--wrong-text)]">
                    <p className="flex items-start gap-2"><AlertTriangle size={16} className="mt-0.5 shrink-0" />{messageForCode(m.error_code)}</p>
                    {prevText && !waiting && !exhausted && (
                      <button type="button" onClick={() => void send(prevText, m.message_id)} className="mt-2 min-h-11 inline-flex items-center gap-1 text-xs font-bold underline">
                        <RotateCcw size={13} />{' '}{tr('Thử lại')}
                      </button>
                    )}
                  </div>
                </div>
              )
            }

            const orderedSources = orderSources(m.sources ?? [])
            // Bài tìm được nhưng câu trả lời không dùng tới thì không đem làm chủ đề luyện tập.
            const firstSrc = orderedSources.find((s) => s.cited) ?? null
            const basis = answerBasis(m)
            const meta = turnMeta[m.message_id]
            const lessonId = firstSrc?.document_id ?? null
            const lessonName = sourceTitle(firstSrc)
            const kind = CHAT_MODE_CHIPS.find((c) => c.id === (meta?.mode === 'explain_attempt' ? 'explain' : meta?.mode))?.label
            const stuck = notUnderstoodStep(stuckCounts[m.message_id] ?? 0, lessonId, exhausted)
            // Luyện đúng điều vừa hỏi: loại lỗi trong câu vừa phân tích, nếu không thì bài học đã dùng để trả lời.
            const practice = practiceTarget({
              errorTypes: meta?.analysis
                ? meta.analysis.sentences.flatMap((s) => s.errors.map((e) => e.error_type))
                : analysisErrorTypes(m.content),
              lessonId,
            })

            return (
              <div key={m.message_id} className="flex items-start gap-2.5">
                <span className="mt-1 shrink-0" aria-hidden="true">
                  <Buddy kind={buddy.kind} color={buddy.color} size={36} />
                </span>
                <div className="min-w-0 max-w-[90%] flex-1">
                <div className="chat-bubble-tutor px-4 py-4">
                  {(kind || lessonName) && (
                    <p className="mb-3 flex flex-wrap gap-2 text-xs font-extrabold">
                      {kind && <span className="tutor-kind"><Icon name="bulb" size={14} />{kind}</span>}
                      {lessonName && <span className="tutor-source">{COPY.TUTOR_SOURCE(lessonName)}</span>}
                    </p>
                  )}
                  {meta?.analysis ? (
                    <AnalysisCards
                      messageId={m.message_id}
                      analysis={meta.analysis}
                      defaultDocId={firstSrc?.document_id ?? null}
                      savedErrors={savedErrors}
                      onSaveError={saveErrorFromCard}
                    />
                  ) : (
                    <ChatTutorCards
                      messageId={m.message_id}
                      content={m.content}
                      sources={orderedSources}
                      forceOpenSources={forceSourcesForId === m.message_id}
                    />
                  )}
                  {basis && !lessonName && <p className="mt-3 flex items-start gap-1.5 text-xs font-semibold text-[var(--base-muted)]"><Info size={14} aria-hidden="true" className="mt-0.5 shrink-0" />{basis}</p>}
                  {meta?.vocabWord && <div className="mt-3"><SaveWordButton word={meta.vocabWord} /></div>}
                </div>
                <TutorFollowUps
                  chips={followUpChips(meta?.mode, practice?.errorType ?? practice?.lessonId)}
                  disabled={notUnderstoodBusy || sending}
                  onChip={(chip) => void onFollowUp(chip, m.message_id, lessonId, practice ? practiceUrl(practice) : null)}
                  notUnderstood={stuck && {
                    label: stuck.kind === 'card' && stuck.tier === 3 ? COPY.TUTOR_STUCK_CARD : tr('Chưa hiểu'),
                    onClick: () => void onNotUnderstood(m.message_id, lessonId),
                  }}
                />
                {notUnderstood?.messageId === m.message_id && <NotUnderstoodPanel data={notUnderstood.data} onClose={() => setNotUnderstood(null)} />}
                </div>
              </div>
            )
          })}

          {pending && (
            <>
              <div className="flex justify-end">
                <p className="chat-bubble-user max-w-[85%] whitespace-pre-wrap break-words px-4 py-3 text-sm font-bold">
                  {pending.content}
                </p>
              </div>
              {pending.state === 'sending' ? (
                <div className="flex items-start gap-2.5" role="status" aria-live="polite">
                  <span className="mt-1 shrink-0" aria-hidden="true"><Buddy kind={buddy.kind} color={buddy.color} size={36} /></span>
                  <div className="chat-bubble-tutor chat-thinking-pulse px-4 py-3 text-sm font-bold text-[var(--base-muted)]">
                    {tr('{0} đang nghĩ…', buddy.name)}
                  </div>
                </div>
              ) : (
                <div className="flex items-start gap-2.5">
                  <span className="mt-1 shrink-0" aria-hidden="true"><Buddy kind={buddy.kind} color={buddy.color} size={36} /></span>
                  <div role="alert" className="max-w-[85%] rounded-2xl border-2 border-[var(--wrong-border)] bg-[var(--wrong-soft)] px-4 py-3 text-sm text-[var(--wrong-text)]">
                    <p className="flex items-start gap-2"><AlertTriangle size={16} className="mt-0.5 shrink-0" />{pending.error?.message}</p>
                    <button type="button" disabled={waiting} onClick={() => void send(pending.content)} className="mt-2 min-h-11 inline-flex items-center gap-1 text-xs font-bold underline disabled:opacity-50">
                      <RotateCcw size={13} /> {waiting ? tr('Thử lại sau {0}', waitText) : tr('Thử lại')}
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
          <div ref={endRef} className="chat-end" />
        </div>

        {/* Khung nhập cố định ở đáy trên mobile (hỗ trợ safe-area, chừa khoảng cho tab đáy) */}
        <form
          onSubmit={submit}
          // Theo dõi focus ở cả khung: nếu thu gọn ngay khi ô gõ mất focus thì chip/ô chọn xê dịch giữa lúc bấm → bấm trượt.
          onFocus={() => setComposerFocused(true)}
          onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setComposerFocused(false) }}
          data-testid="chat-composer-form"
          data-compact={isComposerCompact ? 'true' : 'false'}
          className="chat-composer rounded-b-3xl border-t-2 border-[var(--base-border)] bg-[var(--base-surface)] px-3 pt-2.5 sm:px-5"
        >
          {exhausted && (
            <div role="status" data-testid="quota-out" className="mb-2.5 flex flex-wrap items-center justify-between gap-2 rounded-2xl border-2 border-[var(--fborder)] bg-[var(--soft)] p-3 text-sm font-bold text-[var(--base-text)]">
              <p className="min-w-0 flex-1">{COPY.QUOTA_OUT}</p>
              <button type="button" disabled={notUnderstoodBusy} onClick={() => void openQuickCard()} className="secondary-button min-h-11">{COPY.QUOTA_OUT_ACTION}</button>
            </div>
          )}
          {limitError && waiting && !(exhausted && dailyLimit) && (
            <div className="mb-2.5">
              <FormMessage>
                {limitError.message} {dailyLimit ? tr('Bạn có thể hỏi tiếp sau {0}.', waitText) : tr('Vui lòng thử lại sau {0}.', waitText)}
              </FormMessage>
            </div>
          )}
          {composerError && <div className="mb-2.5"><FormMessage>{composerError}</FormMessage></div>}
          {notUnderstood && notUnderstood.messageId === null && <div className="mb-3"><NotUnderstoodPanel data={notUnderstood.data} onClose={() => setNotUnderstood(null)} /></div>}

          {/* 5 chip chế độ cuộn ngang trên mobile */}
          <div className="chat-modes mb-1.5 flex gap-2 overflow-x-auto pb-1" role="group" aria-label={tr('Chế độ gia sư')}>
            {CHAT_MODE_CHIPS.map((m) => (
              <button
                key={m.id}
                type="button"
                aria-pressed={tutorMode === m.id}
                onClick={() => setTutorMode(m.id)}
                className={`min-h-11 shrink-0 rounded-full px-3.5 py-1.5 text-xs font-extrabold transition ${
                  tutorMode === m.id
                    ? 'bg-[var(--brick-green)] text-white shadow-[0_3px_0_var(--brick-green-shadow)]'
                    : 'border-2 border-[var(--base-border)] bg-[var(--base-page)] text-[var(--base-text)] hover:bg-[var(--soft)]'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <label htmlFor="chat-input" className="mb-1 block truncate text-xs font-bold text-[var(--base-muted)]">
            {activeChip.hint}
          </label>
          <div className="flex items-end gap-2">
            <textarea
              id="chat-input"
              ref={inputRef}
              rows={activeRows}
              className={`field-input mt-0 min-h-12 flex-1 resize-none px-3.5 py-2.5 leading-6 ${
                isComposerCompact ? 'h-12 max-h-12 overflow-hidden' : 'max-h-[6.25rem] overflow-y-auto'
              }`}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder={isComposerCompact ? tr('Nhập tin nhắn…') : quickMode.placeholder}
              aria-describedby="chat-privacy-hint"
            />
            <button
              type="submit"
              disabled={sendBlocked}
              title={blockedReason || undefined}
              className="brick-btn brick-btn--green min-h-12 min-w-12 shrink-0 px-4 text-sm"
            >
              <Send size={16} aria-hidden="true" />
              <span>{tr('Gửi')}</span>
            </button>
          </div>
          <div
            className={
              isComposerCompact
                ? 'sr-only'
                : 'mt-1.5 flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--base-muted)]'
            }
          >
            <p id="chat-privacy-hint">
              {tr('Đừng gõ thông tin cá nhân nhé. · Enter để gửi ·')}{' '}
              <span className={counter.over ? 'font-bold text-[var(--wrong-text)]' : ''}>{counter.label}</span>
            </p>
            {ragConfig?.show_picker && !isComposerCompact && (
              <label className="inline-flex items-center gap-1.5">
                <span className="sr-only">{tr('Chế độ tìm kiếm')}</span>
                <select
                  aria-label={tr('Chế độ trả lời')}
                  value={ragMode}
                  onChange={(e) => setRagMode(e.target.value as RagMode | '')}
                  className="min-h-11 rounded-xl border-2 border-[var(--base-border)] bg-[var(--base-surface)] px-2.5 py-1.5 text-xs font-bold text-[var(--base-text)]"
                >
                  <option value="">{tr('Máy tự chọn')}</option>
                  {ragConfig.modes.map((m) => <option key={m} value={m}>{ragModeLabel(m)}</option>)}
                </select>
              </label>
            )}
          </div>
        </form>
      </section>
    </div>
    {wide && <TutorAside lesson={sourceTitle(lastCited)} errorNames={errorNames} />}
    </div>
  )
}

/** Tên bài để hiển thị; máy chủ trả mã bài thay cho tên thì trả rỗng. */
function sourceTitle(source: ChatSource | null): string {
  return source?.title && source.title !== source.document_id ? humanizeLessonCodes(source.title, {}) : ''
}

function AnalysisCards({
  messageId,
  analysis,
  defaultDocId,
  savedErrors,
  onSaveError,
}: {
  messageId: string
  analysis: TextAnalysisResult
  defaultDocId: string | null
  savedErrors: Record<string, boolean>
  onSaveError?: (key: string, errorType: string, documentId?: string | null) => void
}) {
  return (
    <div className="space-y-2.5 text-sm text-[var(--base-text)]" data-testid="analysis-cards">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-display font-extrabold">{tr('Phân tích từng câu')}</p>
        <span className="rounded-full border border-[var(--chat-border)] bg-[var(--chat-soft)] px-2.5 py-0.5 text-xs font-bold text-[var(--chat-strong)]">
          {tr('Ước lượng CEFR: {0} · {1}', analysis.cefr_estimate.level, confidenceLabelVi(analysis.cefr_estimate.confidence))}
        </span>
      </div>
      <p className="text-xs text-[var(--base-muted)]">{analysis.cefr_estimate.disclaimer_vi}</p>
      <div className="space-y-2">
        {analysis.sentences.map((s, idx) => {
          const firstWrong = !s.is_correct && s.errors[0] ? s.errors[0].wrong_span : ''
          const segments = firstWrong ? splitHighlightSpan(s.sentence, firstWrong) : [{ text: s.sentence, wrong: false }]
          return (
            <div key={idx} className="rounded-xl border border-[var(--base-border)] bg-[var(--base-page)] p-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="font-example font-medium">
                  {segments.map((seg, i) =>
                    seg.wrong ? (
                      <span key={i} className="underline decoration-[var(--wrong-text)] decoration-wavy underline-offset-2 text-[var(--wrong-text)]">{seg.text}</span>
                    ) : (
                      <span key={i}>{seg.text}</span>
                    ),
                  )}
                </p>
                <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${s.is_correct ? 'bg-[var(--chat-soft)] text-[var(--chat-strong)]' : 'bg-[var(--wrong-soft)] text-[var(--wrong-text)]'}`}>
                  {s.is_correct ? tr('Câu này đúng') : tr('{0} lỗi cần sửa', s.errors.length)}
                </span>
              </div>
              {s.is_correct && s.note_vi && <p className="mt-1 text-xs">{s.note_vi}</p>}
              {!s.is_correct && (
                <ul className="mt-2 space-y-1.5 text-xs">
                  {s.errors.map((err, eIdx) => {
                    const key = `${messageId}:${idx}:${eIdx}`
                    const saved = Boolean(savedErrors[key])
                    return (
                      <li key={key} className="rounded-lg bg-[var(--base-surface)] p-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span>
                            <span className="font-bold text-[var(--wrong-text)]">{err.wrong_span}</span> →{' '}
                            <span className="font-bold text-[var(--chat-strong)]">{err.correction}</span>
                          </span>
                          {onSaveError && (
                            <button
                              type="button"
                              disabled={saved}
                              onClick={() => onSaveError(key, err.error_type, defaultDocId)}
                              className="min-h-11 rounded-lg border border-[var(--chat-border)] bg-[var(--chat-soft)] px-2.5 py-1 text-xs font-bold text-[var(--chat-strong)] disabled:opacity-60"
                            >
                              {saved ? tr('Đã lưu sổ lỗi') : tr('Lưu lỗi')}
                            </button>
                          )}
                        </div>
                        <p className="mt-1">{humanizeLessonCodes(err.explanation_vi, {})}</p>
                      </li>
                    )
                  })}
                </ul>
              )}
              {!s.is_correct && s.corrected_sentence && (
                <p className="mt-2 text-xs text-[var(--chat-strong)]"><strong>{tr('Câu sửa:')}</strong> {s.corrected_sentence}</p>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
