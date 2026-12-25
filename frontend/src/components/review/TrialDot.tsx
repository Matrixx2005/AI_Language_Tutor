/** Chấm "Bản thử": nội dung chưa được người duyệt. Chạm vào để xem chú giải — giữ nhãn trung thực mà không lấn thẻ. */
import { useId, useState } from 'react'
import { tr } from '../../i18n.ts'

export function TrialDot() {
  const [open, setOpen] = useState(false)
  const id = useId()
  return (
    <span className="inline-flex flex-wrap items-center gap-2 text-sm">
      <button type="button" className="trial-dot" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}>
        <span className="trial-dot__mark" aria-hidden="true" />{tr('Bản thử')}
      </button>
      <span id={id} role="status" className="muted-text">{open ? tr('Nội dung đang chờ kiểm duyệt.') : ''}</span>
    </span>
  )
}
