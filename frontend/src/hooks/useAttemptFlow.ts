/**
 * Nộp bài + xử lý bài "pending" (AI chưa chấm được) với số lần TỰ ĐỘNG chấm lại có giới hạn (Tuần 7A).
 * Không spam: tối đa MAX_AUTO_REGRADES lần, lùi 5 → 10 → 20 giây, tôn trọng Retry-After; sau đó chỉ chấm lại khi người học bấm.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiRequestError, api } from '../api/client'
import { toUiError, type UiError } from '../components/States'
import type { PendingInfo } from '../components/ResultPanel'
import { isRegradeRetryable, MAX_AUTO_REGRADES, nextRegradeDelay, pendingAttemptId } from '../lib/exercises'
import type { Attempt } from '../types'

interface PendingState { attemptId: string; tries: number; nextIn: number | null; checking: boolean; retryable: boolean; message?: string }

function pendingPlaceholder(attemptId: string, exerciseId: string, text: string): Attempt {
  return { attempt_id: attemptId, exercise_id: exerciseId, grading_status: 'pending', graded_by: 'pending', is_correct: null, score: null,
    feedback: {}, error_types: [], answer: { text }, created_at: new Date().toISOString(), solution: null }
}

export function useAttemptFlow() {
  const [result, setResult] = useState<Attempt | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<UiError | null>(null)
  const [pending, setPending] = useState<PendingState | null>(null)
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
        // AI chưa chấm được nhưng bài làm ĐÃ được lưu: hiện "đang chờ chấm", không hiện đáp án.
        setResult(pendingPlaceholder(attemptId, exerciseId, text))
        schedule(attemptId, 0, caught instanceof ApiRequestError ? caught.retryAfterSeconds : undefined, isRegradeRetryable(ui.code), ui.message)
      } else {
        setError(ui)
      }
    } finally {
      if (alive.current) setSubmitting(false)
    }
  }, [])

  const reset = useCallback(() => {
    clearTimer()
    setResult(null)
    setPending(null)
    setError(null)
  }, [])

  const pendingInfo: PendingInfo | null = pending
    ? { nextInSeconds: pending.nextIn, autoTriesLeft: Math.max(0, MAX_AUTO_REGRADES - pending.tries), checking: pending.checking, message: pending.message }
    : null

  return {
    result, submitting, error, pending: pendingInfo,
    submit, reset,
    regradeNow: pending ? () => regrade(pending.attemptId, pending.tries) : undefined,
  }
}
