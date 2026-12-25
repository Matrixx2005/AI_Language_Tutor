/**
 * Trang Đăng nhập / Tạo tài khoản — Phong cách "Khối xếp đồ chơi" 2D (Tuần 11 — Mục 5.1).
 * - Nền trời + mây bo tròn, đế cỏ có núm, hai tháp khối màu hai bên (trang trí, aria-hidden).
 * - Nhân vật SVG 2D (mặc định Bé Mèo cam) + bong bóng lời thoại. Không còn 3D/WebGL.
 * - Giữ nguyên toàn bộ luồng cookie HttpOnly + CSRF + mã mời + đếm ngược rate limit + chuyển hướng nội bộ.
 * - KHÔNG ghi mật khẩu hay token vào storage hay console.
 */
import { useCallback, useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { AlertCircle, Eye, EyeOff, RefreshCw, WifiOff } from 'lucide-react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { AnimatedBuddy } from '../components/buddy/AnimatedBuddy'
import { BrickButton, BrickCard, DemoNotice, SpeechBubble } from '../components/ui'
import { useCountdown } from '../hooks/useCountdown'
import { useIdle } from '../hooks/useIdle'
import { useMediaQuery } from '../hooks/useMediaQuery'
import {
  evaluatePasswordStrength,
  GENERIC_INVITE_ERROR,
  mapAuthError,
  nextAuthTab,
  parseAuthMode,
  PASSWORD_MAX_LENGTH,
  PASSWORD_MIN_LENGTH,
  sanitizeRedirect,
  SERVER_OFFLINE_TITLE,
  type AuthMode,
} from '../lib/auth'
import { messageForCode } from '../lib/apiErrors'
import { useBuddy } from '../lib/buddy'
import { afterRegisterPath } from '../lib/onboarding'
import { IDLE_LONG_MS, REACTION_MS } from '../lib/mascot'
import { formatWait } from '../lib/time'
import { LanguageSelect } from '../components/LanguageSelect'
import { tr } from '../i18n.ts'

function BlockTower({ side }: { side: 'left' | 'right' }) {
  const colors = side === 'left'
    ? ['var(--brick-orange)', 'var(--brick-blue)', 'var(--brick-yellow)', 'var(--brick-green)']
    : ['var(--brick-red)', 'var(--brick-yellow)', 'var(--review-accent)', 'var(--brick-blue)']
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none hidden lg:flex flex-col items-center gap-1.5 fixed bottom-12 z-0 opacity-85 ${
        side === 'left' ? 'left-4' : 'right-4'
      }`}
    >
      {colors.map((bg, i) => (
        <div
          key={bg + i}
          className="rounded-xl border-2 border-black/15"
          style={{
            width: 56 + (i % 2) * 14,
            height: 28,
            background: bg,
            boxShadow: '0 4px 0 rgba(0,0,0,0.18)',
          }}
        />
      ))}
    </div>
  )
}

export function AuthPage({ defaultMode = 'login' }: { defaultMode?: AuthMode }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const mode: AuthMode = parseAuthMode(searchParams.get('mode'), defaultMode)
  const redirectTarget = sanitizeRedirect(searchParams.get('next'), '/learn')
  const narrow = useMediaQuery('(max-width: 720px)')
  const buddy = useBuddy()

  const [serverOnline, setServerOnline] = useState(true)
  const [checkingHealth, setCheckingHealth] = useState(false)
  const [inviteRequired, setInviteRequired] = useState(false)

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [ageGroup, setAgeGroup] = useState<'adult' | 'child' | ''>('')
  const [inviteCode, setInviteCode] = useState('')
  const [consent, setConsent] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [passwordFocused, setPasswordFocused] = useState(false)

  const submittingRef = useRef(false)
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [statusNotice, setStatusNotice] = useState(() => {
    const state = location.state as { message?: string } | null
    return state?.message || ''
  })

  const countdown = useCountdown()
  const waiting = countdown.remaining > 0
  const idle = useIdle(IDLE_LONG_MS)
  const [authEvent, setAuthEvent] = useState<'none' | 'error' | 'success'>('none')
  const redirectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const loginTabRef = useRef<HTMLButtonElement>(null)
  const registerTabRef = useRef<HTMLButtonElement>(null)
  const baseId = useId()

  const loadConfig = useCallback(async () => {
    setCheckingHealth(true)
    try {
      const cfg = await api.getPublicAuthConfig()
      setServerOnline(cfg.serverOnline)
      setInviteRequired(cfg.inviteRequired)
    } finally {
      setCheckingHealth(false)
    }
  }, [])

  useEffect(() => {
    void loadConfig()
    return () => {
      if (redirectTimerRef.current) clearTimeout(redirectTimerRef.current)
    }
  }, [loadConfig])

  const passwordCheck = evaluatePasswordStrength(password, email)

  const buddyExpression = authEvent === 'success'
    ? 'happy'
    : authEvent === 'error'
      ? 'oops'
      : passwordFocused && !showPassword
        ? 'cover_eyes'
        : idle
          ? 'sleepy'
          : 'idle'

  const buddyBubble = authEvent === 'success'
    ? tr('Vào lớp thôi nào!')
    : authEvent === 'error'
      ? tr('Không sao đâu, mình kiểm tra lại thông tin một chút nhé!')
      : passwordFocused && !showPassword
        ? tr('Mình che mắt lại rồi, bạn cứ yên tâm nhập mật khẩu nhé!')
        : idle
          ? tr('Khi nào sẵn sàng thì vào học cùng mình nhé!')
          : tr('Chào bạn nhỏ! Mình là {0}. Cùng xếp từng khối tiếng Anh nào!', buddy.name)

  function switchMode(next: AuthMode, moveFocus = false, nextPath?: string) {
    if (next === mode && !nextPath) return
    setFormError('')
    setFieldErrors({})
    setAuthEvent('none')
    const updated = new URLSearchParams(searchParams)
    updated.set('mode', next)
    if (nextPath) updated.set('next', nextPath)
    setSearchParams(updated, { replace: true })
    if (moveFocus) {
      queueMicrotask(() => (next === 'login' ? loginTabRef : registerTabRef).current?.focus())
    }
  }

  function onTabKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const target = nextAuthTab(mode, event.key)
    if (!target) return
    event.preventDefault()
    switchMode(target, true)
  }

  function finishWithSuccess(destination: string) {
    setAuthEvent('success')
    const reduced = typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduced) {
      navigate(destination, { replace: true })
      return
    }
    redirectTimerRef.current = setTimeout(() => {
      navigate(destination, { replace: true })
    }, REACTION_MS)
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (submittingRef.current || busy || waiting) return

    setFormError('')
    setFieldErrors({})
    setStatusNotice('')

    if (mode === 'register') {
      const localErrors: Record<string, string> = {}
      if (!passwordCheck.valid) localErrors.password = passwordCheck.label
      if (!ageGroup) localErrors.age_group = tr('Bạn chọn giúp mình chế độ Người lớn hay Bé để bắt đầu học phù hợp nhé.')
      if (inviteRequired && !inviteCode.trim()) localErrors.invite_code = GENERIC_INVITE_ERROR
      if (!consent) localErrors.consent = tr('Bạn cần đồng ý với chính sách riêng tư để tạo tài khoản.')
      if (Object.keys(localErrors).length > 0) {
        setFieldErrors(localErrors)
        setFormError(tr('Vui lòng kiểm tra lại các mục được đánh dấu.'))
        setAuthEvent('error')
        return
      }
    }

    submittingRef.current = true
    setBusy(true)
    try {
      if (mode === 'login') {
        await api.login({ email, password })
        finishWithSuccess(redirectTarget)
      } else {
        if (!ageGroup) return
        await api.register({
          email,
          password,
          age_group: ageGroup,
          ...(inviteRequired ? { invite_code: inviteCode.trim() } : {}),
        })
        const nextPath = afterRegisterPath(ageGroup)
        setPassword('')
        setAgeGroup('')
        setInviteCode('')
        setStatusNotice(tr('Tài khoản đã được tạo! Hãy đăng nhập để chọn bạn đồng hành và vào học.'))
        // Người lớn/teen: /welcome (chọn bậc → bạn đồng hành → mời kiểm tra). Bé: chọn bạn đồng hành rồi vào học.
        switchMode('login', false, nextPath)
      }
    } catch (caught) {
      const errObj = caught instanceof ApiRequestError
        ? { status: caught.status, code: caught.code, message: caught.message, details: caught.details, retryAfterSeconds: caught.retryAfterSeconds }
        : { status: 0, code: 'network_error', message: caught instanceof Error ? caught.message : undefined }
      const mapped = mapAuthError(mode, errObj)
      if (mapped.serverDown) {
        setServerOnline(false)
      } else if (mapped.rateLimited) {
        countdown.start(mapped.retryAfterSeconds ?? 60)
        setFormError(mapped.formError)
      } else {
        setFormError(mapped.formError || messageForCode(errObj.code, errObj.message))
        setFieldErrors(mapped.fieldErrors)
      }
      setAuthEvent('error')
    } finally {
      submittingRef.current = false
      setBusy(false)
    }
  }

  const emailId = `${baseId}-email`
  const pwId = `${baseId}-pw`
  const ageLabelId = `${baseId}-age-label`
  const ageErrId = `${baseId}-age-err`
  const inviteId = `${baseId}-invite`
  const consentId = `${baseId}-consent`

  return (
    <div className="auth-sky flex flex-col justify-between" data-feature="explore">
      {/* Mây bo tròn trang trí */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-x-0 top-12 z-0 flex justify-between px-10 opacity-80">
        <div className="h-10 w-32 rounded-full bg-[var(--base-surface)]/85 shadow-sm" />
        <div className="hidden sm:block h-12 w-44 rounded-full bg-[var(--base-surface)]/80 shadow-sm" />
        <div className="h-9 w-28 rounded-full bg-[var(--base-surface)]/85 shadow-sm" />
      </div>

      <div className="relative z-10 flex justify-end px-4 pt-3"><LanguageSelect /></div>

      <BlockTower side="left" />
      <BlockTower side="right" />

      <main className="relative z-10 mx-auto flex w-full max-w-5xl flex-1 items-center px-4 py-6 sm:px-6 sm:py-10">
        <div className={`grid w-full items-center gap-6 ${narrow ? 'grid-cols-1' : 'grid-cols-1 md:grid-cols-[0.95fr_1.05fr]'}`}>
          {/* Cột trái: Bạn đồng hành 2D + bong bóng chào */}
          <section className="flex flex-col items-center text-center space-y-4">
            <div data-testid="mascot-static" data-expression={buddyExpression}>
              <AnimatedBuddy
                kind={buddy.kind}
                color={buddy.color}
                size={narrow ? 148 : 220}
                title={tr('Bạn đồng hành {0}', buddy.name)}
              />
            </div>
            <SpeechBubble live className="max-w-md text-base sm:text-lg">
              {buddyBubble}
            </SpeechBubble>
          </section>

          {/* Cột phải: Thẻ trắng có núm */}
          <BrickCard studs className="auth-form-card" as="section" aria-label={tr('Đăng nhập hoặc tạo tài khoản')}>
            <div className="p-5 sm:p-8 space-y-5">
              <div className="auth-tablist" role="tablist" aria-label={tr('Chế độ tài khoản')}>
                <button
                  ref={loginTabRef}
                  type="button"
                  role="tab"
                  aria-selected={mode === 'login'}
                  className={`auth-tab ${mode === 'login' ? 'is-active' : ''}`}
                  onClick={() => switchMode('login')}
                  onKeyDown={onTabKeyDown}
                >
                  {tr('Đăng nhập')}
                </button>
                <button
                  ref={registerTabRef}
                  type="button"
                  role="tab"
                  aria-selected={mode === 'register'}
                  className={`auth-tab ${mode === 'register' ? 'is-active' : ''}`}
                  onClick={() => switchMode('register')}
                  onKeyDown={onTabKeyDown}
                >
                  {tr('Tạo tài khoản')}
                </button>
              </div>

              <div>
                <h1 className="text-3xl font-extrabold tracking-tight text-[var(--base-text)]">
                  {mode === 'login' ? tr('Vào lớp học thôi!') : tr('Tạo tài khoản mới')}
                </h1>
                <p className="mt-1 text-base text-[var(--base-muted)]">
                  {mode === 'login'
                    ? tr('Nhập email và mật khẩu để gặp bạn đồng hành của bạn.')
                    : tr('Chỉ cần email và mật khẩu để bắt đầu xếp từng khối tiếng Anh.')}
                </p>
              </div>

              {!serverOnline ? (
                <div className="rounded-2xl border-2 border-[var(--wrong-border)] bg-[var(--wrong-soft)] p-5 text-center space-y-3" role="alert">
                  <WifiOff size={32} className="mx-auto text-[var(--wrong-text)]" aria-hidden="true" />
                  <p className="text-lg font-extrabold text-[var(--wrong-text)]">{SERVER_OFFLINE_TITLE}</p>
                  <p className="text-sm text-[var(--base-text)]">
                    {tr('Máy chủ học tập đang tạm nghỉ hoặc chưa bật. Hãy thử kiểm tra lại sau giây lát.')}
                  </p>
                  <BrickButton variant="orange" onClick={() => void loadConfig()} disabled={checkingHealth}>
                    <RefreshCw size={18} aria-hidden="true" className={checkingHealth ? 'animate-spin' : ''} />
                    {checkingHealth ? tr('Đang kiểm tra…') : tr('Thử lại')}
                  </BrickButton>
                </div>
              ) : (
                <form onSubmit={onSubmit} className="space-y-4" noValidate>
                  {statusNotice && (
                    <div role="status" className="rounded-2xl border-2 border-[var(--correct-border)] bg-[var(--correct-soft)] px-4 py-3 text-sm font-bold text-[var(--correct-text)]">
                      {statusNotice}
                    </div>
                  )}

                  {formError && (
                    <div role="alert" className="flex items-start gap-2 rounded-2xl border-2 border-[var(--wrong-border)] bg-[var(--wrong-soft)] px-4 py-3 text-sm font-bold text-[var(--wrong-text)]">
                      <AlertCircle size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
                      <span>
                        {formError}
                        {waiting ? tr(' (thử lại sau {0})', formatWait(countdown.remaining)) : ''}
                      </span>
                    </div>
                  )}

                  <div>
                    <label htmlFor={emailId} className="block text-base font-extrabold text-[var(--base-text)]">
                      Email
                    </label>
                    <input
                      id={emailId}
                      type="email"
                      required
                      autoComplete="username"
                      inputMode="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      aria-invalid={fieldErrors.email ? true : undefined}
                      placeholder="ban.nho@example.com"
                      className="auth-input"
                    />
                    {fieldErrors.email && (
                      <p role="alert" className="mt-1 text-sm font-bold text-[var(--wrong-text)]">
                        {fieldErrors.email}
                      </p>
                    )}
                  </div>

                  <div>
                    <label htmlFor={pwId} className="block text-base font-extrabold text-[var(--base-text)]">
                      {tr('Mật khẩu')}
                    </label>
                    <div className="relative mt-1.5 flex items-center">
                      <input
                        id={pwId}
                        type={showPassword ? 'text' : 'password'}
                        required
                        minLength={PASSWORD_MIN_LENGTH}
                        maxLength={PASSWORD_MAX_LENGTH}
                        autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                        value={password}
                        onFocus={() => setPasswordFocused(true)}
                        onBlur={() => setPasswordFocused(false)}
                        onChange={(e) => setPassword(e.target.value)}
                        aria-invalid={fieldErrors.password ? true : undefined}
                        placeholder={tr('Ít nhất 8 ký tự')}
                        className="auth-input mt-0 pr-14"
                      />
                      <button
                        type="button"
                        className="auth-eye-button"
                        aria-label={showPassword ? tr('Ẩn mật khẩu') : tr('Hiện mật khẩu')}
                        aria-pressed={showPassword}
                        onClick={() => setShowPassword((v) => !v)}
                      >
                        {showPassword ? <EyeOff size={20} aria-hidden="true" /> : <Eye size={20} aria-hidden="true" />}
                      </button>
                    </div>
                    {fieldErrors.password && (
                      <p role="alert" className="mt-1 text-sm font-bold text-[var(--wrong-text)]">
                        {fieldErrors.password}
                      </p>
                    )}
                    {mode === 'register' && password.length > 0 && (
                      <p className={`mt-1 text-sm font-bold ${passwordCheck.valid ? 'text-[var(--correct-text)]' : 'text-[var(--base-muted)]'}`}>
                        {passwordCheck.label}
                      </p>
                    )}
                  </div>

                  {mode === 'register' && (
                    <div
                      role="radiogroup"
                      aria-required="true"
                      aria-labelledby={ageLabelId}
                      aria-invalid={fieldErrors.age_group ? true : undefined}
                      aria-describedby={fieldErrors.age_group ? ageErrId : undefined}
                    >
                      <p id={ageLabelId} className="block text-base font-extrabold text-[var(--base-text)]">
                        {tr('Ai sẽ dùng tài khoản này?')}
                      </p>
                      <div className="mt-1.5 grid grid-cols-2 gap-2.5">
                        {([
                          { id: 'adult', label: tr('Người lớn'), testId: 'register-age-adult' },
                          { id: 'child', label: tr('Bé'), testId: 'register-age-child' },
                        ] as const).map((opt) => {
                          const selected = ageGroup === opt.id
                          return (
                            <button
                              key={opt.id}
                              type="button"
                              role="radio"
                              aria-checked={selected}
                              data-testid={opt.testId}
                              onClick={() => {
                                setAgeGroup(opt.id)
                                setFieldErrors((prev) => {
                                  if (!prev.age_group) return prev
                                  const next = { ...prev }
                                  delete next.age_group
                                  return next
                                })
                              }}
                              className={`min-h-12 rounded-2xl border-2 px-4 py-3 font-display text-base font-extrabold transition ${
                                selected
                                  ? 'border-[var(--brick-green)] bg-[var(--chat-soft)] text-[var(--chat-strong)] shadow-[0_4px_0_var(--brick-green)]'
                                  : 'border-[var(--base-border)] bg-[var(--base-surface)] text-[var(--base-text)] shadow-[0_4px_0_var(--base-border)] hover:bg-[var(--base-page)]'
                              }`}
                            >
                              {opt.label}
                            </button>
                          )
                        })}
                      </div>
                      {fieldErrors.age_group && (
                        <p
                          id={ageErrId}
                          role="alert"
                          className="mt-2 rounded-xl border-2 border-[var(--warning-border)] bg-[var(--warning-soft)] px-3 py-2 text-sm font-bold text-[var(--warning-text)]"
                        >
                          {fieldErrors.age_group}
                        </p>
                      )}
                    </div>
                  )}

                  {mode === 'register' && inviteRequired && (
                    <div>
                      <label htmlFor={inviteId} className="block text-base font-extrabold text-[var(--base-text)]">
                        {tr('Mã mời')}
                      </label>
                      <input
                        id={inviteId}
                        type="text"
                        required
                        autoComplete="off"
                        value={inviteCode}
                        onChange={(e) => setInviteCode(e.target.value)}
                        aria-invalid={fieldErrors.invite_code ? true : undefined}
                        placeholder={tr('Nhập mã mời từ giáo viên/phụ huynh')}
                        className="auth-input"
                      />
                      {fieldErrors.invite_code && (
                        <p role="alert" className="mt-1 text-sm font-bold text-[var(--wrong-text)]">
                          {fieldErrors.invite_code}
                        </p>
                      )}
                    </div>
                  )}

                  {mode === 'register' && (
                    <div>
                      <label htmlFor={consentId} className="flex min-h-12 cursor-pointer items-start gap-3 rounded-xl p-1 text-sm font-bold">
                        <input
                          id={consentId}
                          type="checkbox"
                          className="mt-1 size-5 shrink-0"
                          checked={consent}
                          onChange={(e) => setConsent(e.target.checked)}
                        />
                        <span>
                          {tr('Tôi đồng ý với')}{' '}
                          <Link to="/privacy" className="inline-touch-link underline text-[var(--review-accent)]">
                            {tr('Chính sách quyền riêng tư & an toàn trẻ em')}
                          </Link>
                          .
                        </span>
                      </label>
                      {fieldErrors.consent && (
                        <p role="alert" className="mt-1 text-sm font-bold text-[var(--wrong-text)]">
                          {fieldErrors.consent}
                        </p>
                      )}
                    </div>
                  )}

                  <BrickButton
                    type="submit"
                    variant="green"
                    fullWidth
                    disabled={busy || waiting}
                    className="auth-submit"
                  >
                    {busy
                      ? mode === 'login'
                        ? tr('Đang vào…')
                        : tr('Đang tạo…')
                      : mode === 'login'
                        ? tr('Vào học')
                        : tr('Tạo tài khoản')}
                  </BrickButton>
                </form>
              )}

              <DemoNotice />
            </div>
          </BrickCard>
        </div>
      </main>

      {/* Đế cỏ có núm ở đáy trang */}
      <div className="auth-grass relative z-10 w-full" aria-hidden="true">
        <div className="studs" style={{ '--stud-color': 'rgba(255,255,255,0.28)' } as React.CSSProperties} />
      </div>
    </div>
  )
}
