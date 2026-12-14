/**
 * Chào mừng (/welcome) theo mẫu B (docs/design/onboarding-mau.zip).
 * Bước 1: chọn bậc (PATCH /profile/me sẵn có) · Bước 2: /buddy?first=1 · Bước 3: bạn đồng hành mời làm bài kiểm tra.
 * Chỉ người lớn/teen; nhóm bé chuyển thẳng /learn. Không đổi API, không đụng bài kiểm tra.
 */
import { useEffect, useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { AnimatedBuddy } from '../components/buddy/AnimatedBuddy'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { StepDots } from '../components/StepDots'
import { useLanguageInfo } from '../hooks/useLanguageInfo'
import { messageForCode } from '../lib/apiErrors'
import { useBuddy } from '../lib/buddy'
import { LEVEL_EXAMPLES, LEVEL_SHORT_LABELS, UNKNOWN_LEVEL, onboardingEnabled, welcomeStep } from '../lib/onboarding'
import type { Profile } from '../types'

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

export function WelcomePage() {
  const [params] = useSearchParams()
  const step = welcomeStep(params.get('step'))
  const navigate = useNavigate()
  const buddy = useBuddy()
  const { language } = useLanguageInfo()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [loadFailed, setLoadFailed] = useState(false)
  const [choice, setChoice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    api.getMyProfile()
      .then((p) => { if (active) setProfile(p) })
      .catch(() => { if (active) setLoadFailed(true) })
    return () => { active = false }
  }, [])

  if (loadFailed) return <Navigate to="/learn" replace />
  if (!profile) return <Loading label="Đang chuẩn bị…" />
  if (!onboardingEnabled(profile.age_group)) return <Navigate to="/learn" replace />

  const levels = (language?.levels ?? []).map((l) => l.code)
  const levelCodes = levels.length > 0 ? levels : ['A1', 'A2', 'B1']
  const selected = choice ?? (levelCodes.includes(profile.current_level_code) ? profile.current_level_code : levelCodes[0])
  const levelName = (code: string) =>
    LEVEL_SHORT_LABELS[code] ?? language?.levels.find((l) => l.code === code)?.display_name_vi ?? code

  async function continueFromLevel() {
    if (!profile) return
    setBusy(true)
    setError('')
    try {
      // "Mình chưa biết": giữ bậc hiện có (máy chủ mặc định A1), để bài kiểm tra gợi ý.
      if (selected !== UNKNOWN_LEVEL && selected !== profile.current_level_code) {
        setProfile(await api.updateMyProfile({ current_level_code: selected }))
      }
      navigate('/buddy?first=1')
    } catch (caught) {
      setError(caught instanceof ApiRequestError ? messageForCode(caught.code, caught.message) : messageForCode(null))
    } finally {
      setBusy(false)
    }
  }

  if (step === 3) {
    return (
      <div className="onb-shell" data-feature="learn">
        <StepDots step={3} />
        <div className="flex-grow" />
        <div className="onb-pop rounded-[24px_24px_24px_6px] border-2 border-[var(--base-border)] bg-[var(--base-surface)] p-[18px] shadow-[0_4px_0_var(--base-border)]">
          <h1 className="font-display text-2xl font-extrabold leading-tight text-[var(--base-text)]">Chào bạn! Mình muốn hiểu bạn hơn.</h1>
          <p className="mt-3 text-[15px] leading-normal text-[var(--base-text)]">30 câu ngắn thôi. Câu nào khó cứ chọn theo cảm nhận nhé.</p>
        </div>
        <div className="onb-up flex flex-col items-center gap-2" style={{ animationDelay: '.2s' }}>
          <AnimatedBuddy kind={buddy.kind} color={buddy.color} size={190} title={`Bạn đồng hành ${buddy.name}`} />
          <span aria-hidden="true" className="h-3 w-[130px] rounded-[50%] bg-[var(--base-border)]" />
        </div>
        <div className="flex-grow" />
        <div className="onb-up flex flex-col gap-4" style={{ animationDelay: '.4s' }}>
          <Link to="/placement" className="brick-btn brick-btn--green w-full">Thử sức nào!</Link>
          <Link to="/learn" className="brick-btn brick-btn--soft w-full">Để sau</Link>
        </div>
      </div>
    )
  }

  const options = [...levelCodes, UNKNOWN_LEVEL]
  return (
    <div className="onb-shell" data-feature="learn">
      <StepDots step={1} />
      <h1 className="onb-up font-display text-[30px] font-extrabold leading-tight text-[var(--base-text)]">Bạn đang ở bậc nào?</h1>
      <p className="onb-up -mt-2 text-[15px] text-[var(--base-muted)]">Chạm vào thẻ nghe giống bạn nhất.</p>
      <div role="group" aria-label="Trình độ" className="flex flex-col gap-3">
        {options.map((code, i) => {
          const unknown = code === UNKNOWN_LEVEL
          return (
            <div key={code} className="onb-up" style={{ animationDelay: `${0.1 * (i + 1)}s` }}>
              <button
                type="button"
                aria-pressed={selected === code}
                onClick={() => setChoice(code)}
                className="choice-card flex items-center gap-3.5 px-4 py-3 text-left"
              >
                <LevelBars filled={unknown ? 0 : i + 1} />
                <span className="flex min-w-0 flex-col gap-0.5">
                  <strong className="font-display text-lg font-extrabold">{unknown ? '? · Mình chưa biết' : `${code} · ${levelName(code)}`}</strong>
                  <span className="text-sm text-[var(--base-muted)]">{unknown ? 'Làm bài thử để xem nhé.' : LEVEL_EXAMPLES[code] ?? ''}</span>
                </span>
              </button>
            </div>
          )
        })}
      </div>
      {error && <FormMessage>{error}</FormMessage>}
      <div className="flex-grow" />
      <button type="button" className="brick-btn brick-btn--green w-full" onClick={continueFromLevel} disabled={busy}>
        {busy ? 'Đang lưu…' : 'Tiếp tục'}
      </button>
    </div>
  )
}
