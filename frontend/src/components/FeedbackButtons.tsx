/**
 * Phản hồi 👍/👎 + bình luận ngắn (Tuần 7B, chuẩn bị pilot). Gửi lại = cập nhật. Lỗi phản hồi KHÔNG làm hỏng trang.
 * Bình luận ≤ 300 ký tự; máy chủ che email/số điện thoại trước khi lưu.
 */
import { useState } from 'react'
import { ThumbsDown, ThumbsUp } from 'lucide-react'
import { api } from '../api/client'
import { toUiError } from './States'
import { tr } from '../i18n.ts'

export function FeedbackButtons({ targetType, targetId }: { targetType: 'chat_message' | 'exercise_attempt'; targetId: string }) {
  const [rating, setRating] = useState<'up' | 'down' | null>(null)
  const [comment, setComment] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle')
  const [message, setMessage] = useState('')

  async function send(value: 'up' | 'down', text?: string) {
    setRating(value)
    setState('sending')
    try {
      await api.sendFeedback({ target_type: targetType, target_id: targetId, rating: value, comment: text?.trim() || null })
      setState('sent')
      setMessage(tr('Cảm ơn bạn đã góp ý!'))
    } catch (caught) {
      setState('error')
      setMessage(toUiError(caught).message)
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs" aria-label={tr('Phản hồi cho nội dung này')}>
      <span className="muted-text">{tr('Hữu ích không?')}</span>
      <button type="button" aria-pressed={rating === 'up'} aria-label={tr('Hữu ích')} disabled={state === 'sending'} onClick={() => send('up', comment)}
        className={`ghost-button !min-h-11 !min-w-11 !px-2.5 ${rating === 'up' ? 'status-correct' : ''}`}><ThumbsUp size={14} aria-hidden="true" /></button>
      <button type="button" aria-pressed={rating === 'down'} aria-label={tr('Chưa hữu ích')} disabled={state === 'sending'} onClick={() => send('down', comment)}
        className={`ghost-button !min-h-11 !min-w-11 !px-2.5 ${rating === 'down' ? 'status-wrong' : ''}`}><ThumbsDown size={14} aria-hidden="true" /></button>
      {rating && (
        <form className="flex flex-wrap items-center gap-2" onSubmit={(e) => { e.preventDefault(); send(rating, comment) }}>
          <label className="sr-only" htmlFor={`fb-${targetId}`}>{tr('Góp ý thêm (không bắt buộc)')}</label>
          <input id={`fb-${targetId}`} className="field-input !mt-0 !py-1.5 text-xs" maxLength={300} placeholder={tr('Góp ý thêm (không bắt buộc)')}
            value={comment} onChange={(e) => setComment(e.target.value)} />
          <button type="submit" className="ghost-button !min-h-11 text-xs" disabled={state === 'sending' || !comment.trim()}>{tr('Gửi góp ý')}</button>
        </form>
      )}
      {message && <span role="status" className={state === 'error' ? 'text-[var(--wrong-text)]' : 'muted-text'}>{message}</span>}
    </div>
  )
}
