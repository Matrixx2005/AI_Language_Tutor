/** Trạng thái tải / lỗi / trống dùng chung cho các trang tính năng (Tuần 7A). */
import { AlertCircle, Clock, RotateCcw } from 'lucide-react'
import { ApiRequestError } from '../api/client'
import { busyMessage, messageForCode } from '../lib/apiErrors'
import { formatWait } from '../lib/time'
import { useBuddy } from '../lib/buddy'
import { Buddy } from './buddy/Buddy'
import { tr } from '../i18n.ts'

/** Tối ưu giao diện mục 6: khung xương (skeleton) thay vòng quay; nhãn vẫn đọc được cho trình đọc màn hình. */
export function LoadingState({ label = tr('Đang tải…') }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-10 text-sm muted-text" role="status" aria-live="polite">
      <span className="skeleton" aria-hidden="true" data-testid="skeleton"><span /><span /><span /></span>
      {label}
    </div>
  )
}

export interface UiError { status: number; code: string; message: string; retryAfter?: number; busy: boolean }

/** Chuyển lỗi bất kỳ thành thông điệp tiếng Việt; lỗi giới hạn/AI bận được đánh dấu `busy` (không phải lỗi người học). */
export function toUiError(caught: unknown): UiError {
  if (caught instanceof ApiRequestError) {
    const busy = busyMessage(caught.status, caught.code)
    return { status: caught.status, code: caught.code, message: busy ?? messageForCode(caught.code, caught.message), retryAfter: caught.retryAfterSeconds, busy: busy !== null }
  }
  return { status: 0, code: 'unknown', message: messageForCode(null), busy: false }
}

export function ErrorState({ error, onRetry, compact = false }: { error: UiError; onRetry?: () => void; compact?: boolean }) {
  const Icon = error.busy ? Clock : AlertCircle
  return (
    <div role="alert" className={`flex flex-wrap items-start gap-3 rounded-2xl ${error.busy ? 'status-warning' : 'status-wrong'} ${compact ? 'px-4 py-3' : 'px-5 py-4'}`}>
      <Icon size={18} aria-hidden="true" className="mt-0.5 shrink-0" />
      <div className="min-w-0 flex-1 text-sm">
        <p className="font-semibold">{error.message}</p>
        {error.retryAfter ? <p className="mt-0.5">{tr('Thử lại sau khoảng {0}.', formatWait(error.retryAfter))}</p> : null}
      </div>
      {onRetry ? <button type="button" onClick={onRetry} className="ghost-button"><RotateCcw size={15} aria-hidden="true" />{tr('Thử lại')}</button> : null}
    </div>
  )
}

export function EmptyState({ title, children, action }: { title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="feature-card flex flex-col items-center gap-3 px-6 py-12 text-center">
      <EmptyBuddy />
      <h2 className="text-lg font-semibold strong-text">{title}</h2>
      {children ? <div className="max-w-md text-sm muted-text">{children}</div> : null}
      {action}
    </div>
  )
}

/** Trạng thái trống có bạn đồng hành (mục 6) — chỉ trang trí, aria-hidden. */
function EmptyBuddy() {
  const buddy = useBuddy()
  return <span aria-hidden="true"><Buddy kind={buddy.kind} color={buddy.color} size={72} /></span>
}
