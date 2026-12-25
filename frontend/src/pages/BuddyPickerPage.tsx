/**
 * Màn hình "Chọn bạn đồng hành" (/buddy — Tuần 11 Mục 5.4).
 * - Trái: sân khấu với nhân vật lớn + bong bóng "Mình là <tên>!"
 * - Phải: 3 bước: (1) chọn bạn (3 thẻ đúng màu đang chọn), (2) chọn màu (6 nút vuông), (3) đặt tên (≤ 14 ký tự).
 * - Nút "Ngẫu nhiên" và "Chọn bạn này" → gọi PATCH /me/buddy, lưu và về /learn (lần đầu ?first=1: sang /welcome?step=5, có nút Quay lại bước 4).
 */
import { messageForError } from '../lib/apiErrors'
import { useState, type FormEvent } from 'react'
import { Shuffle, Sparkles } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { AnimatedBuddy } from '../components/buddy/AnimatedBuddy'
import {
  BUDDY_DEFAULT_NAME,
  BUDDY_LABEL,
  BUDDY_PALETTE,
  Buddy,
  type BuddyColor,
  type BuddyKind,
} from '../components/buddy/Buddy'
import { BrickButton, BrickCard, BrickInput, SpeechBubble } from '../components/ui'
import { readStoredBuddy, saveStoredBuddy } from '../lib/buddy'
import { tr } from '../i18n.ts'

const KINDS: BuddyKind[] = ['dino', 'turtle', 'bunny']
const COLORS = Object.keys(BUDDY_PALETTE) as BuddyColor[]
const MAX_NAME_LEN = 14

export function BuddyPickerPage() {
  const navigate = useNavigate()
  // ?first=1: nằm giữa bước 4 (Riêng tư) và bước 5 (lời mời) của /welcome (chỉ người lớn/teen tới đây với cờ này).
  const firstRun = useSearchParams()[0].get('first') === '1'
  const initial = readStoredBuddy()
  const [kind, setKind] = useState<BuddyKind>(initial.kind)
  const [color, setColor] = useState<BuddyColor>(initial.color)
  const [name, setName] = useState<string>(initial.name)
  const [customName, setCustomName] = useState<boolean>(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const trimmed = name.trim()
  const displayName = trimmed || BUDDY_DEFAULT_NAME[kind]

  function selectKind(nextKind: BuddyKind) {
    setKind(nextKind)
    if (!customName) {
      setName(BUDDY_DEFAULT_NAME[nextKind])
    }
    setError('')
  }

  function handleRandom() {
    const rk = KINDS[Math.floor(Math.random() * KINDS.length)]
    const rc = COLORS[Math.floor(Math.random() * COLORS.length)]
    setKind(rk)
    setColor(rc)
    if (!customName) setName(BUDDY_DEFAULT_NAME[rk])
    setError('')
  }

  async function handleSave(event: FormEvent) {
    event.preventDefault()
    if (!trimmed) {
      setError(tr('Hãy đặt một cái tên thật dễ thương cho bạn đồng hành (1–14 ký tự).'))
      return
    }
    if (trimmed.length > MAX_NAME_LEN) {
      setError(tr('Tên bạn đồng hành tối đa {0} ký tự thôi nhé.', MAX_NAME_LEN))
      return
    }
    setBusy(true)
    setError('')
    try {
      const updated = await api.updateBuddy({
        buddy_kind: kind,
        buddy_color: color,
        buddy_name: trimmed,
      })
      saveStoredBuddy({
        kind: updated.buddy_kind ?? kind,
        color: updated.buddy_color ?? color,
        name: updated.buddy_name ?? trimmed,
      })
      navigate(firstRun ? '/welcome?step=5' : '/learn', { replace: true })
    } catch (caught) {
      if (caught instanceof ApiRequestError) {
        setError(messageForError(caught, tr('Chưa lưu được bạn đồng hành. Hãy thử lại nhé.')))
      } else {
        setError(tr('Chưa lưu được bạn đồng hành. Hãy thử lại nhé.'))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6" data-feature="explore">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-[var(--base-text)] sm:text-4xl">
          {tr('Chọn bạn đồng hành')}
        </h1>
        <p className="mt-1 text-base text-[var(--base-muted)]">
          {tr('Chọn nhân vật, màu sắc và đặt tên cho người bạn sẽ học tiếng Anh cùng bạn mỗi ngày.')}
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        {/* Sân khấu bên trái */}
        <BrickCard studs className="flex flex-col items-center justify-center p-6 text-center space-y-5 bg-[var(--brick-sky)]/35">
          <SpeechBubble live className="text-lg sm:text-xl">
            {tr('Mình là')}{' '}<strong>{displayName}</strong>!
          </SpeechBubble>
          <AnimatedBuddy kind={kind} color={color} size={220} title={tr('Bạn đồng hành {0}', displayName)} />
          <p className="text-sm font-bold text-[var(--base-muted)]">
            {tr('{0} ({1}) · Màu {2}', BUDDY_DEFAULT_NAME[kind], BUDDY_LABEL[kind], BUDDY_PALETTE[color].label)}
          </p>
        </BrickCard>

        {/* 3 bước bên phải */}
        <BrickCard studs className="p-6 sm:p-7">
          <form onSubmit={handleSave} className="space-y-6" noValidate>
            {/* Bước 1: Chọn bạn */}
            <fieldset className="space-y-3">
              <legend className="font-display text-xl font-extrabold text-[var(--base-text)]">
                {tr('1. Chọn bạn đồng hành')}
              </legend>
              <div className="grid grid-cols-3 gap-3">
                {KINDS.map((k) => {
                  const selected = kind === k
                  return (
                    <button
                      key={k}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => selectKind(k)}
                      className={`flex min-h-28 flex-col items-center justify-center gap-2 rounded-2xl border-2 p-3 font-display font-extrabold transition-transform ${
                        selected
                          ? 'border-[var(--brick-green)] bg-[var(--chat-soft)] text-[var(--chat-strong)] shadow-[0_5px_0_var(--brick-green-shadow)]'
                          : 'border-[var(--base-border)] bg-[var(--base-surface)] text-[var(--base-text)] shadow-[0_4px_0_var(--base-border)]'
                      }`}
                    >
                      <Buddy kind={k} color={color} size={64} title={BUDDY_DEFAULT_NAME[k]} />
                      <span className="text-base">{BUDDY_DEFAULT_NAME[k]}</span>
                    </button>
                  )
                })}
              </div>
            </fieldset>

            {/* Bước 2: Chọn màu */}
            <fieldset className="space-y-3">
              <legend className="font-display text-xl font-extrabold text-[var(--base-text)]">
                {tr('2. Chọn màu yêu thích')}
              </legend>
              <div className="flex flex-wrap gap-3">
                {COLORS.map((c) => {
                  const pal = BUDDY_PALETTE[c]
                  const selected = color === c
                  return (
                    <button
                      key={c}
                      type="button"
                      aria-label={tr('Màu {0}', pal.label)}
                      aria-pressed={selected}
                      onClick={() => setColor(c)}
                      className="grid size-14 place-items-center rounded-2xl border-4 font-display text-sm font-extrabold text-white"
                      style={{
                        background: pal.c,
                        borderColor: selected ? '#2B2A33' : pal.d,
                        boxShadow: `0 5px 0 ${pal.d}`,
                      }}
                    >
                      {selected ? '✓' : ''}
                    </button>
                  )
                })}
              </div>
            </fieldset>

            {/* Bước 3: Đặt tên */}
            <BrickInput
              label={tr('3. Đặt tên cho bạn (tối đa 14 ký tự)')}
              value={name}
              onChange={(e) => {
                setName(e.target.value)
                setCustomName(true)
                setError('')
              }}
              hint={tr('Còn {0} ký tự · Đừng nhập tên thật, email hay số điện thoại nhé.', Math.max(0, MAX_NAME_LEN - trimmed.length))}
              error={error || undefined}
              placeholder={BUDDY_DEFAULT_NAME[kind]}
            />

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <BrickButton type="button" variant="yellow" onClick={handleRandom}>
                <Shuffle size={18} aria-hidden="true" />
                {tr('Ngẫu nhiên')}
              </BrickButton>
              <BrickButton type="submit" variant="green" disabled={busy} className="flex-1">
                <Sparkles size={18} aria-hidden="true" />
                {busy ? tr('Đang lưu…') : tr('Chọn bạn này')}
              </BrickButton>
            </div>
            {firstRun && (
              <div className="flex justify-center">
                <Link to="/welcome?step=4" className="inline-touch-link font-display font-extrabold text-[var(--base-muted)] underline">{tr('Quay lại')}</Link>
              </div>
            )}
          </form>
        </BrickCard>
      </div>
    </div>
  )
}
