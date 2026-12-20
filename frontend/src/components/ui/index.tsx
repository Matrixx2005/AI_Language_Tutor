/**
 * Bộ thành phần dùng chung phong cách "Khối xếp đồ chơi" (Tuần 11 — Mục 3).
 * Mọi nút là <button>/<a> thật, vùng bấm >= 48px, :focus-visible viền đậm 4px.
 */
import { useId, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode } from 'react'
import { AlertTriangle } from 'lucide-react'
import { tr } from '../../i18n.ts'

export type BrickVariant = 'green' | 'blue' | 'orange' | 'yellow' | 'red' | 'soft'

export interface BrickButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: BrickVariant
  fullWidth?: boolean
}

export function BrickButton({
  variant = 'green',
  fullWidth = false,
  className = '',
  type = 'button',
  children,
  ...rest
}: BrickButtonProps) {
  return (
    <button
      type={type}
      className={`brick-btn brick-btn--${variant} ${fullWidth ? 'w-full' : ''} ${className}`.trim()}
      {...rest}
    >
      {children}
    </button>
  )
}

export interface BrickCardProps {
  studs?: boolean
  studColor?: string
  className?: string
  children: ReactNode
  as?: 'div' | 'section' | 'article'
  'aria-label'?: string
  'aria-labelledby'?: string
}

export function BrickCard({
  studs = false,
  studColor,
  className = '',
  children,
  as: Tag = 'div',
  ...aria
}: BrickCardProps) {
  return (
    <Tag className={`brick-card overflow-hidden ${className}`.trim()} {...aria}>
      {studs && (
        <div
          className="studs"
          aria-hidden="true"
          style={studColor ? ({ '--stud-color': studColor } as React.CSSProperties) : undefined}
        />
      )}
      {children}
    </Tag>
  )
}

export interface BrickInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'id'> {
  id?: string
  label: string
  hint?: string
  error?: string
  rightSlot?: ReactNode
}

export function BrickInput({
  id,
  label,
  hint,
  error,
  rightSlot,
  className = '',
  ...rest
}: BrickInputProps) {
  const autoId = useId()
  const inputId = id ?? autoId
  const hintId = hint ? `${inputId}-hint` : undefined
  const errorId = error ? `${inputId}-error` : undefined
  const describedBy = [errorId, hintId].filter(Boolean).join(' ') || undefined

  return (
    <div className="block">
      <label htmlFor={inputId} className="block text-base font-extrabold text-[var(--base-text)]">
        {label}
      </label>
      <div className="relative mt-1.5 flex items-center">
        <input
          id={inputId}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={`auth-input mt-0 ${rightSlot ? 'pr-14' : ''} ${className}`.trim()}
          {...rest}
        />
        {rightSlot}
      </div>
      {error && (
        <p id={errorId} role="alert" className="mt-1.5 text-sm font-bold text-[var(--wrong-text)]">
          {error}
        </p>
      )}
      {hint && !error && (
        <p id={hintId} className="mt-1.5 text-sm font-semibold text-[var(--base-muted)]">
          {hint}
        </p>
      )}
    </div>
  )
}

const BADGE_CLASS: Record<BrickVariant, string> = {
  green: 'bg-[var(--chat-soft)] text-[var(--chat-strong)] border-[var(--chat-border)]',
  blue: 'bg-[var(--review-soft)] text-[var(--review-strong)] border-[var(--review-border)]',
  orange: 'bg-[var(--learn-soft)] text-[var(--learn-strong)] border-[var(--learn-border)]',
  yellow: 'bg-[var(--progress-soft)] text-[var(--progress-strong)] border-[var(--progress-border)]',
  red: 'bg-[var(--wrong-soft)] text-[var(--wrong-text)] border-[var(--wrong-border)]',
  soft: 'bg-[var(--base-page)] text-[var(--base-text)] border-[var(--base-border)]',
}

export function BrickBadge({
  variant = 'soft',
  className = '',
  children,
}: {
  variant?: BrickVariant
  className?: string
  children: ReactNode
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border-2 px-3 py-1 text-sm font-extrabold ${BADGE_CLASS[variant]} ${className}`.trim()}
    >
      {children}
    </span>
  )
}

export function ProgressBar({
  value,
  max = 100,
  label,
  className = '',
}: {
  value: number
  max?: number
  label: string
  className?: string
}) {
  const safeMax = Math.max(1, max)
  const clamped = Math.max(0, Math.min(safeMax, value))
  const pct = Math.round((clamped / safeMax) * 100)
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={safeMax}
      aria-valuenow={clamped}
      className={`h-4 w-full overflow-hidden rounded-full border-2 border-[var(--base-border)] bg-[var(--base-page)] ${className}`.trim()}
    >
      <div
        className="h-full rounded-full bg-[var(--brick-yellow)] transition-[width] duration-200"
        style={{ width: `${pct}%` }}
      />
    </div>
  )
}

export function SpeechBubble({
  children,
  live = false,
  className = '',
}: {
  children: ReactNode
  live?: boolean
  className?: string
}) {
  return (
    <div
      className={`speech-bubble ${className}`.trim()}
      aria-live={live ? 'polite' : undefined}
    >
      {children}
    </div>
  )
}

export function DemoNotice({
  text = tr('Bản demo học tập: đừng nhập thông tin cá nhân thật (số điện thoại, địa chỉ, mật khẩu dùng nơi khác).'),
  className = '',
}: {
  text?: string
  className?: string
}) {
  return (
    <div
      role="note"
      className={`flex items-start gap-2.5 rounded-2xl border-2 border-[var(--brick-demo-border)] bg-[var(--brick-demo-bg)] px-4 py-3 text-sm font-bold text-[var(--ink-on-brick)] ${className}`.trim()}
    >
      <AlertTriangle size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-[var(--warning-text)]" />
      <span>{text}</span>
    </div>
  )
}
