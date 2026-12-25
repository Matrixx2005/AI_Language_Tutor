/** Tuần 8: Xóa vĩnh viễn tài khoản và toàn bộ dữ liệu học tập qua POST /api/v1/account/delete. */
import { useId, useRef, useState, type FormEvent } from 'react'
import { AlertTriangle, ArrowLeft, Trash2 } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { clearClientState } from '../components/AppLayout'
import { useCountdown } from '../hooks/useCountdown'
import { messageForCode, messageForError } from '../lib/apiErrors'
import { formatWait } from '../lib/time'
import { tr } from '../i18n.ts'

export function AccountDeletePage() {
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submittingRef = useRef(false)
  const countdown = useCountdown()
  const waiting = countdown.remaining > 0
  const baseId = useId()
  const passwordId = `${baseId}-password`
  const confirmId = `${baseId}-confirm`
  const errorId = `${baseId}-error`

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (submittingRef.current || busy || waiting) return
    setError('')
    if (!password) {
      setError(tr('Vui lòng nhập mật khẩu hiện tại để xác nhận.'))
      return
    }
    if (!confirmed) {
      setError(tr('Vui lòng đánh dấu xác nhận rằng bạn hiểu hành động này không thể hoàn tác.'))
      return
    }
    submittingRef.current = true
    setBusy(true)
    try {
      await api.deleteAccount(password)
      clearClientState()
      navigate('/login', {
        replace: true,
        state: { message: tr('Tài khoản và toàn bộ dữ liệu học tập đã được xóa.') },
      })
    } catch (caught) {
      if (caught instanceof ApiRequestError && caught.code === 'auth_rate_limited') {
        countdown.start(caught.retryAfterSeconds ?? 60)
      } else if (caught instanceof ApiRequestError && caught.code === 'password_incorrect') {
        setError(tr('Mật khẩu không đúng. Tài khoản chưa bị xóa.'))
      } else {
        setError(messageForError(caught, tr('Chưa xóa được tài khoản. Vui lòng thử lại.')))
      }
    } finally {
      submittingRef.current = false
      setBusy(false)
    }
  }

  return (
    <section className="mx-auto max-w-2xl space-y-6" data-feature="explore">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">{tr('Xóa tài khoản')}</h1>
        <Link to="/profile" className="ghost-button"><ArrowLeft size={16} aria-hidden="true" />{tr('Về trang Hồ sơ')}</Link>
      </div>

      <div className="status-wrong flex items-start gap-3 rounded-2xl px-5 py-4" role="note">
        <AlertTriangle size={22} aria-hidden="true" className="mt-0.5 shrink-0" />
        <div className="space-y-1.5 text-sm">
          <p className="font-bold">{tr('Hành động này xóa vĩnh viễn tài khoản và không thể hoàn tác.')}</p>
          <p>{tr('Toàn bộ hồ sơ học tập, lịch sử trò chuyện với gia sư, bài làm, lịch ôn tập, kết quả kiểm tra đầu vào và phản hồi sẽ bị xóa khỏi hệ thống.')}</p>
          <p>{tr('Bạn nên tải bản sao dữ liệu trước bằng mục')}{' '}<strong>{tr('Xem thêm → Xuất dữ liệu')}</strong>.</p>
        </div>
      </div>

      <form onSubmit={onSubmit} noValidate className="card space-y-5 p-6">
        {waiting && (
          <p role="alert" aria-live="assertive" className="status-wrong rounded-2xl px-4 py-3 text-sm font-semibold">
            {tr('{0} Vui lòng thử lại sau {1}.', messageForCode('auth_rate_limited'), formatWait(countdown.remaining))}
          </p>
        )}

        {error && !waiting && (
          <p id={errorId} role="alert" aria-live="assertive" className="status-wrong rounded-2xl px-4 py-3 text-sm font-semibold">
            {error}
          </p>
        )}

        <div>
          <label htmlFor={passwordId} className="block text-base font-bold">{tr('Nhập lại mật khẩu để xác nhận')}</label>
          <input
            id={passwordId}
            name="current-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? errorId : undefined}
            placeholder={tr('Mật khẩu hiện tại của bạn')}
            className="auth-input"
          />
        </div>

        <label htmlFor={confirmId} className="flex min-h-12 cursor-pointer items-start gap-3 rounded-2xl border border-[var(--base-border)] bg-[var(--base-page)] px-4 py-3 text-sm">
          <input
            id={confirmId}
            type="checkbox"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
            className="mt-0.5 size-5 shrink-0 accent-[var(--wrong-text)]"
          />
          <span>{tr('Tôi hiểu rằng tài khoản và toàn bộ dữ liệu học tập sẽ bị xóa vĩnh viễn và không thể khôi phục.')}</span>
        </label>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <button
            type="submit"
            disabled={busy || waiting}
            className="inline-flex min-h-12 items-center justify-center gap-2 rounded-full border-0 bg-[var(--brick-red-shadow)] px-6 py-3 text-base font-bold text-white"
          >
            <Trash2 size={18} aria-hidden="true" />
            {waiting ? tr('Đợi {0}', formatWait(countdown.remaining)) : busy ? tr('Đang xóa…') : tr('Xóa vĩnh viễn tài khoản')}
          </button>
          <Link to="/profile" className="ghost-button">{tr('Hủy bỏ')}</Link>
        </div>
      </form>
    </section>
  )
}
