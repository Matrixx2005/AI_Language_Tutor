/**
 * Luồng người mới (/welcome) theo docs/design/onboarding-day-du.zip:
 * 1 Main (bậc) → 2 MucTieu (mục tiêu) → 3 MoiNgay (số bài mỗi ngày) → 4 RiengTu (dữ liệu gửi cho AI)
 * → /buddy?first=1 (có sẵn) → 5 MauB (bạn đồng hành mời làm bài, kèm 3 lựa chọn vừa chọn).
 * Lưu bằng PATCH /profile/me sẵn có (current_level_code, learning_goal, daily_goal); chưa chọn thì không ghi đè.
 * Bước nằm trên URL (?step=n) + bước xa nhất đã tới lưu theo phiên → tải lại không nhảy bước sai.
 * Chỉ người lớn/teen; nhóm bé chuyển thẳng /learn.
 */
import { useEffect, useState, type ReactNode } from 'react'
import { Briefcase, GraduationCap, MessageSquare, Navigation } from 'lucide-react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { AnimatedBuddy } from '../components/buddy/AnimatedBuddy'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { StepDots } from '../components/StepDots'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { messageForCode } from '../lib/apiErrors'
import { useBuddy } from '../lib/buddy'
import {
  DAILY_OPTIONS, GOAL_OPTIONS, LEVEL_EXAMPLES, LEVEL_SHORT_LABELS, UNKNOWN_LEVEL, WELCOME_STEPS, allowedStep,
  onboardingEnabled, profilePatch, readChoices, saveChoices, summaryChips, welcomeStep, type WelcomeChoices,
} from '../lib/onboarding'
import type { Profile } from '../types'
import { tr } from '../i18n.ts'

const GOAL_ICONS = [
  { Icon: MessageSquare, bg: 'var(--review-soft)' },
  { Icon: Navigation, bg: 'var(--learn-soft)' },
  { Icon: GraduationCap, bg: 'var(--progress-soft)' },
  { Icon: Briefcase, bg: 'var(--chat-soft)' },
]

const stepPath = (n: number) => (n <= 1 ? '/welcome' : `/welcome?step=${n}`)

/** Ba cột tăng dần (trang trí): số cột tô xanh = thứ tự bậc. */
function LevelBars({ filled }: { filled: number }) {
  return (
    <span aria-hidden="true" className="flex h-9 flex-none items-end gap-[3px]">
      {[12, 24, 36].map((h, i) => (
        <span key={h} className="w-[9px] rounded-[3px]" style={{ height: h, background: i < filled ? 'var(--brick-blue)' : 'var(--base-border)' }} />
      ))}
    </span>
  )
}

/** Chân màn: "Tiếp tục" (hoặc nút chờ) + "Quay lại". */
function Footer({ children, onBack }: { children: ReactNode; onBack?: () => void }) {
  return (
    <div className="onb-up mt-4 flex flex-col items-center gap-3" style={{ animationDelay: '.4s' }}>
      {children}
      {onBack && (
        <button type="button" className="inline-touch-link font-display font-extrabold text-[var(--base-muted)] underline" onClick={onBack}>
          {tr('Quay lại')}
        </button>
      )}
    </div>
  )
}

export function WelcomePage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const buddy = useBuddy()
  const { language } = useLanguageInfo()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [choices, setChoices] = useState<WelcomeChoices | null>(null)
  const [loadFailed, setLoadFailed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    api.getMyProfile()
      .then((p) => { if (active) { setProfile(p); setChoices(readChoices(p.user_id)) } })
      .catch(() => { if (active) setLoadFailed(true) })
    return () => { active = false }
  }, [])

  const requested = welcomeStep(params.get('step'))
  useEffect(() => { setError('') }, [requested])

  if (loadFailed) return <Navigate to="/learn" replace />
  if (!profile || !choices) return <Loading label={tr('Đang chuẩn bị…')} />
  if (!onboardingEnabled(profile.age_group)) return <Navigate to="/learn" replace />
  const step = allowedStep(requested, choices.reached)
  if (step !== requested) return <Navigate to={stepPath(step)} replace />

  const userId = profile.user_id
  function choose(patch: Partial<WelcomeChoices>) {
    setChoices((current) => {
      const next = { ...(current ?? { reached: 1 }), ...patch }
      saveChoices(userId, next)
      return next
    })
  }

  /** Lưu các lựa chọn đã chạm (khác giá trị cũ) rồi sang bước sau. Lỗi thì ở lại, báo lỗi. */
  async function goNext(nextStep: number, to = stepPath(nextStep)) {
    if (!profile || !choices) return
    setBusy(true)
    setError('')
    try {
      const patch = profilePatch(choices, profile)
      if (Object.keys(patch).length > 0) setProfile(await api.updateMyProfile(patch))
      const next = { ...choices, reached: Math.max(choices.reached, nextStep) }
      setChoices(next)
      saveChoices(userId, next)
      navigate(to)
    } catch (caught) {
      setError(caught instanceof ApiRequestError ? messageForCode(caught.code, caught.message) : messageForCode(null))
    } finally {
      setBusy(false)
    }
  }
  const goBack = () => navigate(stepPath(step - 1))
  const continueBtn = (onClick: () => void, label = tr('Tiếp tục')) => (
    <button type="button" className="brick-btn brick-btn--green w-full" onClick={onClick} disabled={busy}>
      {busy ? tr('Đang lưu…') : label}
    </button>
  )
  const errorBox = error ? <FormMessage>{error}</FormMessage> : null
  const title = (text: string) => <h1 className="onb-up font-display text-[28px] font-extrabold leading-tight text-[var(--base-text)]">{text}</h1>

  // ---------- Bước 5 (MauB): bạn đồng hành mời làm bài + 3 lựa chọn vừa chọn ----------
  if (step === 5) {
    const chips = summaryChips(choices, profile)
    return (
      <div className="onb-shell" data-feature="learn">
        <StepDots step={5} total={WELCOME_STEPS} />
        <ul aria-label={tr('Bạn đã chọn')} className="onb-up mt-2 flex flex-wrap gap-2" style={{ animationDelay: '.1s' }}>
          {chips.map((c) => (
            <li key={c} className="rounded-full border-2 border-[var(--base-border)] bg-[var(--base-surface)] px-3 py-1 text-[13px] font-extrabold">{c}</li>
          ))}
        </ul>
        <div className="onb-pop rounded-[24px_24px_24px_6px] border-2 border-[var(--base-border)] bg-[var(--base-surface)] p-[18px] shadow-[0_4px_0_var(--base-border)]">
          <h1 className="font-display text-2xl font-extrabold leading-tight text-[var(--base-text)]">{tr('Chào bạn! Mình muốn hiểu bạn hơn.')}</h1>
          <p className="mt-3 text-[15px] leading-normal text-[var(--base-text)]">{tr('30 câu ngắn thôi. Câu nào khó cứ chọn theo cảm nhận nhé.')}</p>
        </div>
        <div className="onb-up flex justify-center" style={{ animationDelay: '.2s' }}>
          <AnimatedBuddy kind={buddy.kind} color={buddy.color} size={150} title={tr('Bạn đồng hành {0}', buddy.name)} />
        </div>
        <div className="onb-up flex flex-col gap-4" style={{ animationDelay: '.4s' }}>
          <Link to="/placement" className="brick-btn brick-btn--green w-full">{tr('Thử sức nào!')}</Link>
          <Link to="/learn" className="brick-btn brick-btn--soft w-full">{tr('Để sau')}</Link>
        </div>
      </div>
    )
  }

  // ---------- Bước 4 (RiengTu): dữ liệu gửi cho AI ----------
  if (step === 4) {
    const read = Boolean(choices.privacyRead)
    const card = (bg: string, head: string, body: string) => (
      <div className="onb-up flex flex-col gap-1 rounded-[20px] px-4 py-3" style={{ background: bg }}>
        <strong className="font-display text-base font-extrabold">{head}</strong>
        <span className="text-sm leading-normal">{body}</span>
      </div>
    )
    return (
      <div className="onb-shell" data-feature="learn">
        <StepDots step={4} total={WELCOME_STEPS} />
        {title(tr('Dữ liệu gửi cho AI'))}
        {card('var(--review-soft)', tr('Có gửi'), tr('Câu bạn hỏi gia sư, câu trả lời cần chấm và trình độ học.'))}
        {card('var(--chat-soft)', tr('Không gửi'), tr('Email, tên hiển thị và mật khẩu.'))}
        {card('var(--progress-soft)', tr('Bạn nhớ nhé'), tr('Đây là bản thử dùng AI gói miễn phí, nội dung gửi đi có thể được xem xét. Đừng nhập thông tin cá nhân.'))}
        <button
          type="button"
          aria-pressed={read}
          onClick={() => choose({ privacyRead: !read })}
          className="choice-card onb-up flex !min-h-[52px] items-center gap-3 !rounded-2xl !border-2 px-3.5 text-left text-base !shadow-none"
        >
          <span aria-hidden="true" className="w-5 text-center">{read ? '✓' : '○'}</span>
          <strong className="font-extrabold">{tr('Mình đã đọc và hiểu')}</strong>
        </button>
        {errorBox}
        <Footer onBack={goBack}>
          {read ? continueBtn(() => goNext(5, '/buddy?first=1'))
            : <button type="button" className="brick-btn w-full !bg-[var(--base-border)] !text-[var(--base-muted)] !opacity-100 !shadow-none" disabled>{tr('Đánh dấu ô trên để tiếp tục')}</button>}
        </Footer>
      </div>
    )
  }

  // ---------- Bước 3 (MoiNgay): số bài mỗi ngày ----------
  if (step === 3) {
    const selected = choices.daily ?? (DAILY_OPTIONS.some((o) => o.value === profile.daily_goal) ? profile.daily_goal : undefined)
    const shown = choices.daily ?? profile.daily_goal ?? 10
    return (
      <div className="onb-shell" data-feature="learn">
        <StepDots step={3} total={WELCOME_STEPS} />
        {title(tr('Mỗi ngày bạn làm mấy bài?'))}
        <div className="onb-pop flex justify-center">
          <div aria-live="polite" className="flex size-[190px] flex-col items-center justify-center rounded-full border-[14px] border-[var(--brick-green)] bg-[var(--base-surface)] shadow-[0_6px_0_var(--brick-green-shadow)]">
            <strong className="font-display text-[64px] font-extrabold leading-none">{shown}</strong>
            <span className="text-sm font-extrabold">{tr('bài mỗi ngày')}</span>
          </div>
        </div>
        <div role="group" aria-label={tr('Số bài')} className="grid grid-cols-3 gap-3">
          {DAILY_OPTIONS.map((o, k) => (
            <div key={o.value} className="onb-up" style={{ animationDelay: `${0.1 * (k + 1)}s` }}>
              <button type="button" aria-pressed={selected === o.value} onClick={() => choose({ daily: o.value })}
                className="choice-card flex h-full flex-col items-center justify-center gap-1 !rounded-[22px] p-3.5">
                <strong className="font-display text-2xl font-extrabold">{o.value}</strong>
                <span className="text-sm">{o.label}</span>
              </button>
            </div>
          ))}
        </div>
        <p className="text-[15px] text-[var(--base-muted)]">{tr('Đổi được bất cứ lúc nào trong Hồ sơ.')}</p>
        {errorBox}
        <Footer onBack={goBack}>{continueBtn(() => goNext(4))}</Footer>
      </div>
    )
  }

  // ---------- Bước 2 (MucTieu): học để làm gì ----------
  if (step === 2) {
    const selected = choices.goal ?? (GOAL_OPTIONS.some((g) => g.label === profile.learning_goal) ? profile.learning_goal : undefined)
    return (
      <div className="onb-shell" data-feature="learn">
        <StepDots step={2} total={WELCOME_STEPS} />
        {title(tr('Bạn học tiếng Anh để làm gì?'))}
        <div role="group" aria-label={tr('Mục tiêu')} className="grid grid-cols-2 gap-3">
          {GOAL_OPTIONS.map((g, k) => {
            const { Icon, bg } = GOAL_ICONS[k]
            return (
              <div key={g.label} className="onb-up" style={{ animationDelay: `${0.1 * (k + 1)}s` }}>
                <button type="button" aria-pressed={selected === g.label} onClick={() => choose({ goal: g.label })}
                  className="choice-card flex h-full flex-col items-center gap-2 !rounded-[22px] p-3.5 text-center">
                  <span aria-hidden="true" className="flex size-14 items-center justify-center rounded-[18px]" style={{ background: bg }}>
                    <Icon size={26} strokeWidth={2.2} />
                  </span>
                  <strong className="font-display text-lg font-extrabold">{g.label}</strong>
                  <span className="text-sm text-[var(--base-muted)]">{g.hint}</span>
                </button>
              </div>
            )
          })}
        </div>
        {errorBox}
        <Footer onBack={goBack}>{continueBtn(() => goNext(3))}</Footer>
      </div>
    )
  }

  // ---------- Bước 1 (Main): bậc ----------
  const levels = (language?.levels ?? []).map((l) => l.code)
  const levelCodes = levels.length > 0 ? levels : ['A1', 'A2', 'B1']
  const selectedLevel = choices.level ?? (levelCodes.includes(profile.current_level_code) ? profile.current_level_code : levelCodes[0])
  const levelName = (code: string) =>
    LEVEL_SHORT_LABELS[code] ?? language?.levels.find((l) => l.code === code)?.display_name_vi ?? code
  const options = [...levelCodes, UNKNOWN_LEVEL]
  return (
    <div className="onb-shell" data-feature="learn">
      <StepDots step={1} total={WELCOME_STEPS} />
      {title(tr('Bạn đang ở bậc nào?'))}
      <p className="onb-up -mt-2 text-[15px] text-[var(--base-muted)]">{tr('Chạm vào thẻ nghe giống bạn nhất.')}</p>
      <div role="group" aria-label={tr('Trình độ')} className="flex flex-col gap-3">
        {options.map((code, i) => {
          const unknown = code === UNKNOWN_LEVEL
          return (
            <div key={code} className="onb-up" style={{ animationDelay: `${0.1 * (i + 1)}s` }}>
              <button type="button" aria-pressed={selectedLevel === code} onClick={() => choose({ level: code })}
                className="choice-card flex items-center gap-3.5 px-4 py-3 text-left">
                <LevelBars filled={unknown ? 0 : i + 1} />
                <span className="flex min-w-0 flex-col gap-0.5">
                  <strong className="font-display text-lg font-extrabold">{unknown ? tr('? · Mình chưa biết') : `${code} · ${levelName(code)}`}</strong>
                  <span className="text-sm text-[var(--base-muted)]">{unknown ? tr('Làm bài thử để xem nhé.') : LEVEL_EXAMPLES[code] ?? ''}</span>
                </span>
              </button>
            </div>
          )
        })}
      </div>
      {errorBox}
      <Footer>{continueBtn(() => goNext(2))}</Footer>
    </div>
  )
}
