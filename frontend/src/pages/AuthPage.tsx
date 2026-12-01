/**
 * Trang Đăng nhập / Tạo tài khoản thống nhất (Tuần 8 UI — Rùa Bảo 3D nhẹ / dự phòng 2D tĩnh).
 * - Tái sử dụng tokens, MascotStatic, MascotDirector, api client sẵn có.
 * - Quyết định 3D/2D chạy TRƯỚC khi tải động three (React.lazy + Suspense); lỗi/máy yếu/giảm chuyển động → 2D tĩnh.
 * - Rời trang hoặc đăng nhập xong → unmount + dispose toàn bộ WebGL context.
 * - Không chạm localStorage/sessionStorage cho mật khẩu hay token; không ghi mật khẩu ra console.
 */
import { lazy, Suspense, useCallback, useEffect, useId, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { AlertCircle, BookOpen, Box, Eye, EyeOff, MessageCircle, RefreshCw, Repeat, Sparkles, WifiOff } from 'lucide-react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiRequestError, api } from '../api/client'
import { MascotBoundary, MascotStatic } from '../components/mascot/MascotSprite'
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
import { directMascot, IDLE_LONG_MS, REACTION_MS, type MascotState } from '../lib/mascot'
import { BOUNCE_MS, detectWebGLSupport, resolvePose3D, shouldUse3D, WAVE_MS } from '../lib/mascot3d'
import { NARROW_MAX_PX } from '../lib/nav'
import { readFlag, writeFlag } from '../lib/prefs'
import { formatWait } from '../lib/time'

// Tải động cảnh 3D: chỉ chạy khi shouldUse3D() trả true; không bao giờ nạp ở trang sau đăng nhập.
const LazyLoginScene = lazy(() => import('../components/mascot3d/LoginScene').then((m) => ({ default: m.LoginScene })))

const GREETING_STATE: Record<AuthMode, MascotState> = {
  login: { expression: 'idle', reaction: null, bubble: 'Chào bạn! Cùng luyện tiếng Anh mỗi ngày nhé.' },
  register: { expression: 'idle', reaction: null, bubble: 'Tạo tài khoản để Rùa Bảo đồng hành cùng bạn nhé!' },
}

export function AuthPage({ defaultMode = 'login' }: { defaultMode?: AuthMode }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const mode: AuthMode = parseAuthMode(searchParams.get('mode'), defaultMode)
  const redirectTarget = sanitizeRedirect(searchParams.get('next'), '/learn')
  const narrow = useMediaQuery(`(max-width: ${NARROW_MAX_PX}px)`)

  // Trạng thái máy chủ + cờ chế độ mã mời đọc từ cấu hình công khai.
  const [serverOnline, setServerOnline] = useState(true)
  const [checkingHealth, setCheckingHealth] = useState(false)
  const [inviteRequired, setInviteRequired] = useState(false)

  // Dữ liệu form (giữ trong React state, KHÔNG ghi vào storage hay console).
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [inviteCode, setInviteCode] = useState('')
  const [consent, setConsent] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [passwordFocused, setPasswordFocused] = useState(false)

  // Trạng thái gửi + chống gửi trùng bằng cả ref và state.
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
  const prefersReducedMotion = useMediaQuery('(prefers-reduced-motion: reduce)')
  const coarsePointer = useMediaQuery('(pointer: coarse)')

  // Quyết định 3D hay 2D tĩnh (chạy TRƯỚC khi tải động three).
  const [userDisabled3d, setUserDisabled3d] = useState(() => readFlag('disable3d'))
  const [sessionFallback2d, setSessionFallback2d] = useState(false)
  const webglSupported = useMemo(() => detectWebGLSupport(), [])
  const navInfo: { hardwareConcurrency?: number; deviceMemory?: number } =
    typeof navigator !== 'undefined' ? (navigator as Navigator & { deviceMemory?: number }) : {}
  const viewportWidth = typeof window !== 'undefined' ? window.innerWidth : 1024
  const envEnable3d = import.meta.env.VITE_ENABLE_3D !== 'false'

  const decision3d = shouldUse3D({
    envEnable3d,
    prefersReducedMotion,
    userReducedMotion: readFlag('reducedMotion'),
    userDisabled3d,
    sessionFallback2d,
    webglSupported,
    hardwareConcurrency: navInfo.hardwareConcurrency,
    deviceMemory: navInfo.deviceMemory,
    coarsePointer,
    viewportWidth,
  })

  // Nhân vật Rùa Bảo: chào vẫy tay 1 lần khi mở trang, nhún khi bấm, tạm dừng vẽ khi đang gõ.
  const [authEvent, setAuthEvent] = useState<'none' | 'error' | 'success'>('none')
  const [reactKey, setReactKey] = useState(0)
  const [welcoming, setWelcoming] = useState(true)
  const [bouncing, setBouncing] = useState(false)
  const [isTyping, setIsTyping] = useState(false)
  const redirectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const bounceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const typingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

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
    const waveTimer = setTimeout(() => setWelcoming(false), WAVE_MS)
    return () => {
      clearTimeout(waveTimer)
      if (redirectTimerRef.current) clearTimeout(redirectTimerRef.current)
      if (bounceTimerRef.current) clearTimeout(bounceTimerRef.current)
      if (typingTimerRef.current) clearTimeout(typingTimerRef.current)
    }
  }, [loadConfig])

  function markTyping() {
    setIsTyping(true)
    if (typingTimerRef.current) clearTimeout(typingTimerRef.current)
    typingTimerRef.current = setTimeout(() => setIsTyping(false), 600)
  }

  function handleTapMascot() {
    setBouncing(true)
    setReactKey((k) => k + 1)
    if (bounceTimerRef.current) clearTimeout(bounceTimerRef.current)
    bounceTimerRef.current = setTimeout(() => setBouncing(false), BOUNCE_MS)
  }

  function toggle3d() {
    const nextDisabled = !userDisabled3d
    setUserDisabled3d(nextDisabled)
    writeFlag('disable3d', nextDisabled)
    if (!nextDisabled) setSessionFallback2d(false)
  }

  const handleFallback2d = useCallback(() => {
    setSessionFallback2d(true)
  }, [])

  // Chọn trạng thái Rùa Bảo: thành công > che mắt khi gõ mật khẩu > lỗi > buồn ngủ sau 60 s > chào.
  const mascotState: MascotState =
    authEvent === 'success'
      ? directMascot('auth_success')
      : passwordFocused
        ? directMascot('auth_focus_password')
        : authEvent === 'error'
          ? directMascot('auth_error')
          : idle
            ? directMascot('auth_idle')
            : GREETING_STATE[mode]

  const pose3d = resolvePose3D({ authEvent, passwordFocused, idle, welcoming, bouncing })

  const passwordCheck = evaluatePasswordStrength(password, email)

  function switchMode(next: AuthMode, moveFocus = false) {
    if (next === mode) return
    setFormError('')
    setFieldErrors({})
    setAuthEvent('none')
    const nextParams = new URLSearchParams(searchParams)
    nextParams.set('mode', next)
    setSearchParams(nextParams, { replace: true })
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
    setReactKey((k) => k + 1)
    const reduced = typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduced) {
      navigate(destination, { replace: true })
      return
    }
    // Phản ứng happy một lần ≤ 700 ms (REACTION_MS = 600 ms) rồi chuyển trang.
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
      if (inviteRequired && !inviteCode.trim()) localErrors.invite_code = GENERIC_INVITE_ERROR
      if (!consent) localErrors.consent = 'Bạn cần đồng ý với chính sách riêng tư để tạo tài khoản.'
      if (Object.keys(localErrors).length > 0) {
        setFieldErrors(localErrors)
        setFormError('Vui lòng kiểm tra lại các mục được đánh dấu.')
        setAuthEvent('error')
        setReactKey((k) => k + 1)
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
        await api.register({
          email,
          password,
          ...(inviteRequired ? { invite_code: inviteCode.trim() } : {}),
        })
        setPassword('')
        setInviteCode('')
        setStatusNotice('Tài khoản đã được tạo. Hãy đăng nhập để vào học.')
        switchMode('login')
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
      } else {
        setFormError(mapped.formError)
        setFieldErrors(mapped.fieldErrors)
      }
      setAuthEvent('error')
      setReactKey((k) => k + 1)
    } finally {
      submittingRef.current = false
      setBusy(false)
    }
  }

  if (!serverOnline) {
    return (
      <section className="mx-auto max-w-lg py-10" data-feature="chat">
        <div className="card space-y-5 p-7 text-center sm:p-10" role="alert" aria-live="assertive">
          <div className="mx-auto grid size-16 place-items-center rounded-2xl bg-[var(--warning-soft)] text-[var(--warning-text)]">
            <WifiOff size={32} aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-bold">{SERVER_OFFLINE_TITLE}</h1>
          <p className="text-base muted-text">
            Không kết nối được tới máy chủ học tập. Hãy chờ vài phút rồi bấm thử lại.
          </p>
          <div className="pt-2">
            <button type="button" onClick={() => void loadConfig()} disabled={checkingHealth} className="pill-button w-full sm:w-auto">
              <RefreshCw size={18} aria-hidden="true" />
              {checkingHealth ? 'Đang kiểm tra…' : 'Thử lại'}
            </button>
          </div>
        </div>
      </section>
    )
  }

  const emailId = `${baseId}-email`
  const emailErrId = `${baseId}-email-err`
  const passwordId = `${baseId}-password`
  const passwordErrId = `${baseId}-password-err`
  const passwordHintId = `${baseId}-password-hint`
  const inviteId = `${baseId}-invite`
  const inviteErrId = `${baseId}-invite-err`
  const consentId = `${baseId}-consent`
  const consentErrId = `${baseId}-consent-err`
  const panelId = `${baseId}-panel-${mode}`
  const loginTabId = `${baseId}-tab-login`
  const registerTabId = `${baseId}-tab-register`

  const mascotSize = narrow ? 104 : 230
  const submitLabel = waiting
    ? `Đợi ${formatWait(countdown.remaining)}`
    : busy
      ? 'Đang vào…'
      : mode === 'login'
        ? 'Vào học'
        : 'Tạo tài khoản'

  const passwordDescribedBy = [
    mode === 'register' ? passwordHintId : null,
    fieldErrors.password ? passwordErrId : null,
  ].filter(Boolean).join(' ') || undefined

  return (
    <section className="auth-shell mx-auto max-w-6xl py-2 sm:py-4" data-feature="chat">
      <div className={`grid items-stretch gap-6 ${narrow ? 'grid-cols-1' : 'md:grid-cols-[1.02fr_1.08fr] md:gap-8'}`}>
        {/* Cột trái: khung trang trí sinh động (100% tĩnh) + Rùa Bảo cỡ lớn + lời thoại */}
        <aside className={`auth-hero-card flex flex-col justify-between gap-6 ${narrow ? 'is-narrow items-center text-center' : 'items-start text-left'}`}>
          {/* Họa tiết SVG trang trí tĩnh: đồi xanh dịu, ngôi sao nhỏ, chấm màu ấm — không animation, không filter */}
          <svg aria-hidden="true" viewBox="0 0 400 120" preserveAspectRatio="none" className="pointer-events-none absolute inset-x-0 bottom-0 h-24 w-full opacity-55">
            <path d="M0 78 Q100 38 210 72 T400 58 L400 120 L0 120 Z" fill="var(--chat-soft)" />
            <path d="M0 96 Q140 66 260 94 T400 84 L400 120 L0 120 Z" fill="var(--learn-soft)" />
          </svg>
          <svg aria-hidden="true" viewBox="0 0 120 120" className="pointer-events-none absolute right-4 top-4 size-24 opacity-80">
            <circle cx="88" cy="24" r="10" fill="var(--learn-border)" />
            <circle cx="62" cy="14" r="5" fill="var(--chat-border)" />
            <path d="M98 54 l3 7 7 3 -7 3 -3 7 -3-7 -7-3 7-3 z" fill="var(--mascot-shell)" />
            <path d="M40 36 l2 4 4 2 -4 2 -2 4 -2-4 -4-2 4-2 z" fill="var(--review-accent)" opacity=".65" />
          </svg>

          <div className="relative z-10 flex items-center gap-3.5">
            <span className="grid size-14 shrink-0 place-items-center rounded-2xl border-2 border-[var(--chat-border)] bg-[var(--chat-soft)] text-[var(--chat-accent)]" aria-hidden="true">
              <BookOpen size={28} />
            </span>
            <div>
              <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Học cùng bạn</h1>
              <p className="mt-1 text-base font-medium muted-text sm:text-lg">
                Luyện tiếng Anh A1–B1 mỗi ngày cùng gia sư AI và Rùa Bảo.
              </p>
            </div>
          </div>

          <div className={`relative z-10 flex w-full ${narrow ? 'flex-row items-center justify-center gap-4' : 'flex-col items-center gap-5 py-2'}`}>
            <div aria-hidden="true" className="auth-stage shrink-0">
              {decision3d.use3d ? (
                <MascotBoundary fallback={<MascotStatic expression={mascotState.expression} size={mascotSize} />}>
                  <Suspense fallback={<MascotStatic expression={mascotState.expression} size={mascotSize} />}>
                    <LazyLoginScene
                      pose={pose3d}
                      poseKey={reactKey}
                      isTyping={isTyping}
                      coarsePointer={coarsePointer}
                      onTap={handleTapMascot}
                      onFallback2d={handleFallback2d}
                    />
                  </Suspense>
                </MascotBoundary>
              ) : (
                <MascotStatic expression={mascotState.expression} size={mascotSize} />
              )}
            </div>
            {mascotState.bubble && (
              <p key={mascotState.bubble} className="mascot-bubble is-entering max-w-sm text-left text-base sm:text-lg" aria-live="polite">
                {mascotState.bubble}
              </p>
            )}
          </div>

          <div className="relative z-10 flex w-full flex-wrap items-center justify-between gap-2.5">
            {!narrow && (
              <ul className="flex flex-wrap gap-2" aria-label="Điểm nổi bật">
                <li className="auth-badge" data-feature="chat"><MessageCircle size={16} aria-hidden="true" />Gia sư AI dễ hiểu</li>
                <li className="auth-badge" data-feature="learn"><Sparkles size={16} aria-hidden="true" />5 dạng bài tập</li>
                <li className="auth-badge" data-feature="review"><Repeat size={16} aria-hidden="true" />Ôn tập đúng lúc</li>
              </ul>
            )}
            <button
              type="button"
              onClick={toggle3d}
              aria-pressed={userDisabled3d}
              className="ghost-button text-sm"
            >
              <Box size={16} aria-hidden="true" />
              {userDisabled3d ? 'Bật nhân vật 3D' : 'Tắt nhân vật 3D'}
            </button>
          </div>
        </aside>

        {/* Cột phải: thẻ form to, rõ ràng */}
        <div className="auth-form-card flex flex-col justify-center p-6 sm:p-10">
          <div role="tablist" aria-label="Chọn đăng nhập hoặc tạo tài khoản" className="auth-tablist">
            <button
              ref={loginTabRef}
              id={loginTabId}
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              aria-controls={panelId}
              tabIndex={mode === 'login' ? 0 : -1}
              onClick={() => switchMode('login')}
              onKeyDown={onTabKeyDown}
              className={`auth-tab ${mode === 'login' ? 'is-active' : ''}`}
            >
              Đăng nhập
            </button>
            <button
              ref={registerTabRef}
              id={registerTabId}
              type="button"
              role="tab"
              aria-selected={mode === 'register'}
              aria-controls={panelId}
              tabIndex={mode === 'register' ? 0 : -1}
              onClick={() => switchMode('register')}
              onKeyDown={onTabKeyDown}
              className={`auth-tab ${mode === 'register' ? 'is-active' : ''}`}
            >
              Tạo tài khoản
            </button>
          </div>

          <div id={panelId} role="tabpanel" aria-labelledby={mode === 'login' ? loginTabId : registerTabId} className="mt-7">
            <div className="mb-6">
              <h2 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
                {mode === 'login' ? 'Chào mừng bạn quay lại!' : 'Bắt đầu hành trình mới'}
              </h2>
              <p className="mt-1 text-base muted-text">
                {mode === 'login' ? 'Nhập email và mật khẩu để tiếp tục bài học.' : 'Chỉ mất vài giây để tạo hồ sơ học tiếng Anh của riêng bạn.'}
              </p>
            </div>

            {statusNotice && (
              <p role="status" aria-live="polite" className="status-correct mb-5 rounded-2xl px-4 py-3.5 text-base font-semibold">
                {statusNotice}
              </p>
            )}

            {waiting && (
              <p role="alert" aria-live="assertive" className="status-wrong mb-5 flex items-start gap-2.5 rounded-2xl px-4 py-3.5 text-base font-semibold">
                <AlertCircle size={20} aria-hidden="true" className="mt-0.5 shrink-0" />
                <span>{messageForCode('auth_rate_limited')} Vui lòng thử lại sau {formatWait(countdown.remaining)}.</span>
              </p>
            )}

            {formError && !waiting && (
              <p role="alert" aria-live="assertive" className="status-wrong mb-5 flex items-start gap-2.5 rounded-2xl px-4 py-3.5 text-base font-semibold">
                <AlertCircle size={20} aria-hidden="true" className="mt-0.5 shrink-0" />
                <span>{formError}</span>
              </p>
            )}

            <form onSubmit={onSubmit} noValidate className="space-y-5">
              <div>
                <label htmlFor={emailId} className="block text-base font-bold text-[var(--base-text)]">Email</label>
                <input
                  id={emailId}
                  name="username"
                  type="email"
                  inputMode="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => { setEmail(e.target.value); markTyping(); if (fieldErrors.email) setFieldErrors((p) => ({ ...p, email: '' })) }}
                  aria-invalid={Boolean(fieldErrors.email)}
                  aria-describedby={fieldErrors.email ? emailErrId : undefined}
                  placeholder="ban@example.com"
                  className="auth-input"
                />
                {fieldErrors.email && (
                  <p id={emailErrId} role="alert" className="mt-1.5 text-sm font-bold text-[var(--wrong-text)]">{fieldErrors.email}</p>
                )}
              </div>

              <div>
                <label htmlFor={passwordId} className="block text-base font-bold text-[var(--base-text)]">Mật khẩu</label>
                <div className="relative mt-2 flex items-center">
                  <input
                    id={passwordId}
                    name={mode === 'login' ? 'password' : 'new-password'}
                    type={showPassword ? 'text' : 'password'}
                    autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                    minLength={mode === 'register' ? PASSWORD_MIN_LENGTH : undefined}
                    maxLength={PASSWORD_MAX_LENGTH}
                    required
                    value={password}
                    onFocus={() => setPasswordFocused(true)}
                    onBlur={() => setPasswordFocused(false)}
                    onChange={(e) => { setPassword(e.target.value); markTyping(); if (fieldErrors.password) setFieldErrors((p) => ({ ...p, password: '' })) }}
                    aria-invalid={Boolean(fieldErrors.password)}
                    aria-describedby={passwordDescribedBy}
                    placeholder={mode === 'login' ? 'Nhập mật khẩu' : `Ít nhất ${PASSWORD_MIN_LENGTH} ký tự`}
                    className="auth-input !mt-0 pr-14"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                    aria-pressed={showPassword}
                    className="auth-eye-button"
                  >
                    {showPassword ? <EyeOff size={22} aria-hidden="true" /> : <Eye size={22} aria-hidden="true" />}
                  </button>
                </div>

                {mode === 'register' && (
                  <div id={passwordHintId} className="mt-2.5 space-y-1.5">
                    <div className="grid grid-cols-3 gap-2" aria-hidden="true">
                      {[1, 2, 3].map((step) => (
                        <span
                          key={step}
                          className={`h-2.5 rounded-full ${
                            passwordCheck.score >= step
                              ? passwordCheck.valid
                                ? 'bg-[var(--correct-text)]'
                                : 'bg-[var(--wrong-text)]'
                              : 'bg-[var(--base-border)]'
                          }`}
                        />
                      ))}
                    </div>
                    <p className={`text-sm ${passwordCheck.score === 1 ? 'font-bold text-[var(--wrong-text)]' : 'muted-text'}`} aria-live="polite">
                      {passwordCheck.label}
                    </p>
                  </div>
                )}

                {fieldErrors.password && (
                  <p id={passwordErrId} role="alert" className="mt-1.5 text-sm font-bold text-[var(--wrong-text)]">{fieldErrors.password}</p>
                )}
              </div>

              {mode === 'register' && inviteRequired && (
                <div>
                  <label htmlFor={inviteId} className="block text-base font-bold text-[var(--base-text)]">Mã mời</label>
                  <input
                    id={inviteId}
                    name="invite_code"
                    type="text"
                    inputMode="text"
                    autoComplete="off"
                    required
                    value={inviteCode}
                    onChange={(e) => { setInviteCode(e.target.value); if (fieldErrors.invite_code) setFieldErrors((p) => ({ ...p, invite_code: '' })) }}
                    aria-invalid={Boolean(fieldErrors.invite_code)}
                    aria-describedby={fieldErrors.invite_code ? inviteErrId : undefined}
                    placeholder="Nhập mã mời được cấp"
                    className="auth-input"
                  />
                  {fieldErrors.invite_code && (
                    <p id={inviteErrId} role="alert" className="mt-1.5 text-sm font-bold text-[var(--wrong-text)]">{fieldErrors.invite_code}</p>
                  )}
                </div>
              )}

              {mode === 'register' && (
                <div className="rounded-2xl border border-[var(--base-border)] bg-[var(--base-page)] px-4 py-2.5">
                  <label htmlFor={consentId} className="flex min-h-12 cursor-pointer items-start gap-3 text-base">
                    <input
                      id={consentId}
                      name="privacy_consent"
                      type="checkbox"
                      checked={consent}
                      onChange={(e) => { setConsent(e.target.checked); if (fieldErrors.consent) setFieldErrors((p) => ({ ...p, consent: '' })) }}
                      aria-invalid={Boolean(fieldErrors.consent)}
                      aria-describedby={fieldErrors.consent ? consentErrId : undefined}
                      className="mt-1 size-6 shrink-0 accent-[var(--chat-accent)]"
                    />
                    <span>
                      Tôi đã đọc và đồng ý với{' '}
                      <Link to="/privacy" className="font-bold text-[var(--chat-accent)] underline">Chính sách riêng tư</Link>
                      {' '}của bản demo.
                    </span>
                  </label>
                  {fieldErrors.consent && (
                    <p id={consentErrId} role="alert" className="mt-1 text-sm font-bold text-[var(--wrong-text)]">{fieldErrors.consent}</p>
                  )}
                </div>
              )}

              <div className={narrow ? 'auth-sticky-submit' : 'pt-2'}>
                <button type="submit" disabled={busy || waiting} className="pill-button auth-submit w-full">
                  {submitLabel}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </section>
  )
}
