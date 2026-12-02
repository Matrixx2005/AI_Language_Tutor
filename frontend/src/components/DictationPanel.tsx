/** Tuần 10 (C3): Tab Chép chính tả — Web Speech API (ưu tiên giọng cục bộ), nghe chậm 0.7x, diff theo từ, Báo câu lạ. */
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Flag, Turtle, Volume2 } from 'lucide-react'
import { api } from '../api/client'
import { COPY } from '../copy/vi'
import { isSpeechSupported, speakEnglish } from '../lib/speech'
import type { DictationItem, DictationResult } from '../types'

export function DictationPanel() {
  const [item, setItem] = useState<DictationItem | null>(null)
  const [text, setText] = useState('')
  const [listenCount, setListenCount] = useState(0)
  const [speechFallback, setSpeechFallback] = useState(false)
  const [result, setResult] = useState<DictationResult | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')

  const loadNext = useCallback(async () => {
    setLoading(true)
    setResult(null)
    setText('')
    setListenCount(0)
    setNotice('')
    try {
      setItem(await api.dictationNext())
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Chưa tải được câu chép chính tả.')
      setItem(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void loadNext() }, [loadNext])

  function play(rate: number) {
    if (!item) return
    const ok = speakEnglish(item.speak_text, rate)
    setListenCount((c) => c + 1)
    if (!ok) setSpeechFallback(true)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!item || !text.trim() || busy) return
    setBusy(true)
    setNotice('')
    try {
      setResult(await api.dictationSubmit({ pair_id: item.pair_id, user_text: text.trim(), listen_count: Math.max(1, listenCount) }))
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Không chấm được bài lúc này.')
    } finally {
      setBusy(false)
    }
  }

  async function reportStrange() {
    if (!item || busy) return
    setBusy(true)
    try {
      await api.dictationFlag({ pair_id: item.pair_id, reason: 'Người học báo câu lạ' })
      setNotice('Đã ẩn câu này và chuyển sang câu khác.')
      await loadNext()
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Chưa gửi được báo cáo.')
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <p className="py-6 text-sm muted-text">Đang chọn câu chép chính tả…</p>
  if (!item) {
    return (
      <div className="brick-card p-6 text-center space-y-2">
        <p className="font-display text-lg font-extrabold text-[var(--base-text)]">{COPY.CONTENT_PREPARING}</p>
        {notice && <p className="text-sm text-[var(--base-muted)]">{notice}</p>}
      </div>
    )
  }

  const noSpeech = !isSpeechSupported() || speechFallback

  return (
    <section aria-label="Chép chính tả" className="card space-y-4 px-5 py-6 sm:px-7">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold strong-text">Nghe và chép lại câu tiếng Anh</h2>
          <p className="text-xs muted-text">
            Mức {item.level} · {item.word_count} từ · Nguồn: {item.source}
          </p>
        </div>
        <button type="button" onClick={reportStrange} disabled={busy} className="ghost-button min-h-12 text-xs">
          <Flag size={14} aria-hidden="true" /> Báo câu lạ
        </button>
      </div>

      <p className="rounded-xl bg-[var(--base-page)] px-4 py-2.5 text-sm text-[var(--base-text)]">
        <strong>Gợi ý nghĩa:</strong> {item.vi_hint}
      </p>

      <div className="flex flex-wrap items-center gap-3">
        <button type="button" onClick={() => play(1.0)} className="feature-button min-h-12 gap-2">
          <Volume2 size={17} aria-hidden="true" /> Nghe
        </button>
        <button type="button" onClick={() => play(0.7)} className="secondary-button min-h-12 gap-2">
          <Turtle size={17} aria-hidden="true" /> Nghe chậm (0,7×)
        </button>
        <span className="text-xs muted-text">Số lượt nghe: <strong>{listenCount}</strong></span>
      </div>

      {noSpeech && (
        <div role="status" className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-soft)] px-4 py-3 text-xs text-[var(--warning-text)]">
          <p className="font-semibold">Trình duyệt chưa hỗ trợ giọng đọc tiếng Anh — chuyển sang chế độ "đọc rồi gõ lại":</p>
          <p className="mt-1 font-mono text-sm text-[var(--base-text)]">{item.speak_text}</p>
        </div>
      )}

      <form onSubmit={submit} className="space-y-3">
        <label htmlFor="dictation-input" className="field-label">Câu bạn nghe được</label>
        <input
          id="dictation-input"
          className="field-input min-h-12"
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={300}
          placeholder="Gõ lại câu tiếng Anh bạn nghe được…"
          autoComplete="off"
          spellCheck={false}
        />
        <div className="flex flex-wrap gap-3">
          <button type="submit" disabled={busy || !text.trim()} className="primary-button min-h-12">
            {busy ? 'Đang chấm…' : 'Kiểm tra'}
          </button>
          {result && (
            <button type="button" onClick={loadNext} className="secondary-button min-h-12">
              Câu tiếp theo
            </button>
          )}
        </div>
      </form>

      {notice && <p role="status" className="text-xs text-[var(--chat-accent)]">{notice}</p>}

      {result && (
        <div className="space-y-3 rounded-2xl border border-[var(--base-border)] bg-[var(--base-page)] p-4 text-sm" data-testid="dictation-result">
          <p className="font-semibold strong-text">
            {result.is_correct ? 'Chính xác hoàn toàn! 🎉' : `Độ chính xác: ${Math.round(result.score * 100)}%`}
          </p>
          <div className="flex flex-wrap gap-1.5" aria-label="So sánh từng từ">
            {result.diff.map((tok, i) => {
              if (tok.status === 'ok') {
                return <span key={i} className="rounded-lg bg-[var(--chat-soft)] px-2 py-0.5 text-[var(--chat-strong)]">✓ {tok.expected}</span>
              }
              if (tok.status === 'wrong') {
                return (
                  <span key={i} className="rounded-lg bg-[var(--wrong-soft)] px-2 py-0.5 text-[var(--wrong-text)]">
                    ✗ <span className="line-through">{tok.actual}</span> → <strong className="underline">{tok.expected}</strong>
                  </span>
                )
              }
              if (tok.status === 'missing') {
                return <span key={i} className="rounded-lg bg-[var(--warning-soft)] px-2 py-0.5 text-[var(--warning-text)]">[thiếu: <strong className="underline">{tok.expected}</strong>]</span>
              }
              return <span key={i} className="rounded-lg bg-[var(--review-soft)] px-2 py-0.5 text-[var(--review-strong)]">[thừa: <span className="line-through">{tok.actual}</span>]</span>
            })}
          </div>
          <p className="text-xs text-[var(--base-text)]"><strong>Câu chuẩn:</strong> {result.expected_text}</p>
        </div>
      )}
    </section>
  )
}
