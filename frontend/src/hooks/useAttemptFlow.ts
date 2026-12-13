/**
 * Nộp bài + luồng sửa lỗi 2 lần thử lại (Tuần 12B) + xử lý bài "pending" (Tuần 7A).
 * Không spam: tối đa MAX_AUTO_REGRADES lần, lùi 5 → 10 → 20 giây, tôn trọng Retry-After; sau đó chỉ chấm lại khi người học bấm.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiRequestError, api } from '../api/client'
import { toUiError, type UiError } from '../components/States'
import type { PendingInfo } from '../components/ResultPanel'
import { isRegradeRetryable, MAX_AUTO_REGRADES, nextRegradeDelay, pendingAttemptId } from '../lib/exercises'
import type { Attempt, RetryAttemptResponse } from '../types'

interface PendingState { attemptId: string; tries: number; nextIn: number | null; checking: boolean; retryable: boolean; message?: string }

export interface RetryHintState {
  attemptIndex: number
  hintLevel: number
  hintVi: string
  retriesLeft: number
  errorType: string | null
  lessonCardPath: string
}

function pendingPlaceholder(attemptId: string, exerciseId: string, text: string): Attempt {
  return {
    attempt_id: attemptId, exercise_id: exerciseId, grading_status: 'pending', graded_by: 'pending',
    is_correct: null, score: null, feedback: {}, error_types: [], answer: { text },
    created_at: new Date().toISOString(), solution: null,
  }
}

function retryResponseToAttempt(res: RetryAttemptResponse, answerLabel: string): Attempt {
  return {
    attempt_id: res.attempt_id,
    exercise_id: res.exercise_id,
    grading_status: 'graded',
    graded_by: 'rule',
    is_correct: res.is_correct,
    score: res.score,
    feedback: res.explain_vi ? { feedback_vi: res.explain_vi } : {},
    error_types: res.error_type ? [res.error_type] : [],
    answer: answerLabel ? { text: answerLabel } : {},
    created_at: new Date().toISOString(),
    solution: res.solution,
  }
}

export function useAttemptFlow() {
  const [result, setResult] = useState<Attempt | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<UiError | null>(null)
  const [pending, setPending] = useState<PendingState | null>(null)
  const [attemptIndex, setAttemptIndex] = useState(1)
  const [retryHint, setRetryHint] = useState<RetryHintState | null>(null)
  const [focusTick, setFocusTick] = useState(0)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const alive = useRef(true)

  const clearTimer = () => {
    if (timer.current) clearTimeout(timer.current)
    timer.current = null
  }

  useEffect(() => {
    alive.current = true
    return () => { alive.current = false; clearTimer() }
  }, [])

  const regrade = useCallback(async (attemptId: string, tries: number) => {
    clearTimer()
    setPending((p) => (p ? { ...p, checking: true, nextIn: null } : p))
    try {
      const res = await api.regradeAttempt(attemptId)
      if (!alive.current) return
      if (res.grading_status === 'graded') {
        setResult(res)
        setPending(null)
        return
      }
      schedule(attemptId, tries + 1, undefined, true)
    } catch (caught) {
      if (!alive.current) return
      const ui = toUiError(caught)
      const retryAfter = caught instanceof ApiRequestError ? caught.retryAfterSeconds : undefined
      schedule(attemptId, tries + 1, retryAfter, isRegradeRetryable(ui.code), ui.message)
    }
  }, [])

  function schedule(attemptId: string, tries: number, retryAfter: number | undefined, retryable: boolean, message?: string) {
    clearTimer()
    const delay = nextRegradeDelay(tries, retryAfter, retryable)
    setPending({ attemptId, tries, nextIn: delay, checking: false, retryable, message })
    if (delay == null) return
    let left = delay
    const tick = () => {
      if (!alive.current) return
      left -= 1
      if (left <= 0) { regrade(attemptId, tries); return }
      setPending((p) => (p && p.attemptId === attemptId ? { ...p, nextIn: left } : p))
      timer.current = setTimeout(tick, 1000)
    }
    timer.current = setTimeout(tick, 1000)
  }

  const submit = useCallback(async (exerciseId: string, text: string) => {
    setSubmitting(true)
    setError(null)
    try {
      const res = await api.submitAttempt(exerciseId, text)
      if (alive.current) setResult(res)
    } catch (caught) {
      if (!alive.current) return
      const ui = toUiError(caught)
      const attemptId = caught instanceof ApiRequestError ? pendingAttemptId(caught.details) : null
      if (attemptId) {
        setResult(pendingPlaceholder(attemptId, exerciseId, text))
        schedule(attemptId, 0, caught instanceof ApiRequestError ? caught.retryAfterSeconds : undefined, isRegradeRetryable(ui.code), ui.message)
      } else {
        setError(ui)
      }
    } finally {
      if (alive.current) setSubmitting(false)
    }
  }, [])

  const submitRetry = useCallback(
    async (exerciseId: string, answerPayload: Record<string, unknown>, answerLabel = '') => {
      setSubmitting(true)
      setError(null)
      try {
        const res = await api.submitRetryAttempt(exerciseId, answerPayload, attemptIndex)
        if (!alive.current) return
        if (!res.is_final && res.can_retry) {
          const left = res.retries_left ?? Math.max(0, 3 - res.attempt_index)
          setRetryHint({
            attemptIndex: res.attempt_index,
            hintLevel: res.hint_level,
            hintVi: res.hint_vi,
            retriesLeft: left,
            errorType: res.error_type,
            lessonCardPath: res.lesson_card_path,
          })
          setAttemptIndex(res.attempt_index + 1)
        } else {
          setRetryHint(null)
          setResult(retryResponseToAttempt(res, answerLabel))
        }
      } catch (caught) {
        if (!alive.current) return
        setError(toUiError(caught))
      } finally {
        if (alive.current) setSubmitting(false)
      }
    },
    [attemptIndex],
  )

  const triggerRetryFocus = useCallback(() => {
    setFocusTick((n) => n + 1)
  }, [])

  const reset = useCallback(() => {
    clearTimer()
    setResult(null)
    setPending(null)
    setError(null)
    setAttemptIndex(1)
    setRetryHint(null)
  }, [])

  /** Đưa lại kết quả đã có (quay lại lượt học sau khi sang trang khác). Bài còn chờ chấm thì chấm lại như lúc vừa nộp. */
  const restore = useCallback((attempt: Attempt) => {
    clearTimer()
    setError(null)
    setRetryHint(null)
    setResult(attempt)
    if (attempt.grading_status === 'pending') schedule(attempt.attempt_id, 0, undefined, true)
    else setPending(null)
  }, [])

  /** Đưa lại trạng thái thử lại (lần thử thứ mấy + gợi ý) sau khi tải lại trang. Không có đáp án trong đó. */
  const restoreRetry = useCallback((index: number, hint: RetryHintState) => {
    setAttemptIndex(index)
    setRetryHint(hint)
  }, [])

  const pendingInfo: PendingInfo | null = pending
    ? { nextInSeconds: pending.nextIn, autoTriesLeft: Math.max(0, MAX_AUTO_REGRADES - pending.tries), checking: pending.checking, message: pending.message }
    : null

  return {
    result, submitting, error, pending: pendingInfo,
    attemptIndex, retryHint, focusTick,
    submit, submitRetry, triggerRetryFocus, reset, restore, restoreRetry,
    regradeNow: pending ? () => regrade(pending.attemptId, pending.tries) : undefined,
  }
}
