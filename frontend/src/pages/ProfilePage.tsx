import { useEffect, useState, type FormEvent } from 'react'
import { messageForError } from '../lib/apiErrors'
import { Link } from 'react-router-dom'
import { ArrowUpRight, Check, ShieldCheck, Target, UserRound } from 'lucide-react'
import { ApiRequestError, api } from '../api/client'
import { AnimatedBuddy } from '../components/buddy/AnimatedBuddy'
import { FormMessage } from '../components/FormMessage'
import { Loading } from '../components/Loading'
import { BrickCard } from '../components/ui'
import { COPY } from '../copy/vi'
import { useBuddy } from '../lib/buddy'
import type { Dashboard, LevelOption, Profile, VocabSummary, WeeklyLetterResponse } from '../types'
import { isDarkTheme, readFlag, setDarkTheme, writeFlag } from '../lib/prefs'
import { dateLocale, tr } from '../i18n.ts'

/** Công tắc chế độ tối (mục 7): nút thật có aria-pressed, lưu theo thiết bị (localStorage bọc try/catch). */
function ThemeToggle() {
  const [dark, setDark] = useState(() => isDarkTheme())
  return (
    <div className="flex items-center justify-between gap-3 py-2">
      <div>
        <p className="font-semibold">{tr('Chế độ tối')}</p>
        <p className="text-sm muted-text">{tr('Nền tối, dịu mắt khi học buổi tối. Chỉ lưu trên thiết bị này.')}</p>
      </div>
      <button type="button" className="theme-switch" aria-pressed={dark} aria-label={tr('Chế độ tối')}
        onClick={() => { setDark(!dark); setDarkTheme(!dark) }}>
        <span aria-hidden="true" />
      </button>
    </div>
  )
}

function PrefToggle({ flag, label, hint }: { flag: 'reducedMotion' | 'hideMascot'; label: string; hint: string }) {
  const [on, setOn] = useState(() => readFlag(flag))
  return <label className="flex min-h-12 items-start gap-3 rounded-xl px-1 py-2">
    <input type="checkbox" className="mt-1 size-5" checked={on} onChange={(e) => { setOn(e.target.checked); writeFlag(flag, e.target.checked) }} />
    <span><span className="block font-semibold">{label}</span><span className="block text-sm text-[var(--base-muted)]">{hint}</span></span>
  </label>
}

export function ProfilePage() {
  const buddy = useBuddy()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [name, setName] = useState('')
  const [goal, setGoal] = useState('')
  const [level, setLevel] = useState('')
  const [vocabLimit, setVocabLimit] = useState(5)
  const [ageGroup, setAgeGroup] = useState<'child' | 'teen' | 'adult'>('adult')
  const [levels, setLevels] = useState<LevelOption[]>([])
  const [levelsError, setLevelsError] = useState(false)
  const [dashSummary, setDashSummary] = useState<Dashboard | null>(null)
  const [vocabSummary, setVocabSummary] = useState<VocabSummary | null>(null)
  const [weeklySummary, setWeeklySummary] = useState<WeeklyLetterResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    api.getMyProfile().then(async (data) => {
      setProfile(data); setName(data.display_name || ''); setGoal(data.learning_goal || ''); setLevel(data.current_level_code)
      setVocabLimit(data.vocab_daily_new_limit ?? 5)
      setAgeGroup(data.age_group ?? 'adult')
      // Trình độ hợp lệ lấy từ cấu hình ngôn ngữ của chính hồ sơ (languages/<code>.yaml).
      try { setLevels((await api.getLanguage(data.language_code)).levels) } catch { setLevelsError(true) }
      try {
        const [dRes, vRes, wRes] = await Promise.allSettled([
          api.dashboard(),
          api.vocabSummary(),
          Promise.resolve(api.weeklyLetter?.() ?? null),
        ])
        if (dRes.status === 'fulfilled') setDashSummary(dRes.value)
        if (vRes.status === 'fulfilled') setVocabSummary(vRes.value)
        if (wRes.status === 'fulfilled' && wRes.value) setWeeklySummary(wRes.value)
      } catch { /* phụ huynh tóm tắt là tùy chọn */ }
    }).catch((caught: unknown) => {
      if (!(caught instanceof ApiRequestError && caught.status === 401)) setError(messageForError(caught, tr('Không tải được hồ sơ.')))
    }).finally(() => setLoading(false))
  }, [])

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const clampedLimit = Math.max(1, Math.min(20, Number(vocabLimit) || 5))
      const updated = await api.updateMyProfile({
        display_name: name.trim() || null,
        learning_goal: goal.trim() || null,
        current_level_code: level.trim(),
        vocab_daily_new_limit: clampedLimit,
        age_group: ageGroup,
      })
      setProfile(updated); setName(updated.display_name || ''); setGoal(updated.learning_goal || '')
      setVocabLimit(updated.vocab_daily_new_limit ?? clampedLimit)
      setAgeGroup(updated.age_group ?? ageGroup)
      setNotice(tr('Hồ sơ của bạn đã được cập nhật.'))
    } catch (caught) { setError(messageForError(caught, tr('Chưa lưu được thay đổi.'))) }
    finally { setBusy(false) }
  }

  if (loading) return <div className="mx-auto max-w-3xl rounded-[2rem] bg-[var(--base-surface)] p-8"><Loading label={tr('Đang tải hồ sơ của bạn…')} /></div>
  return <div className="mx-auto max-w-5xl">
    <div className="mb-8"><p className="text-sm font-medium text-[var(--chat-strong)]">{tr('KHÔNG GIAN CỦA BẠN')}</p><h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{tr('Hồ sơ học tập')}</h1><p className="mt-2 text-[var(--base-muted)]">{tr('Điều chỉnh thông tin để hành trình học phù hợp với bạn.')}</p></div>
    {error && <div className="mb-5"><FormMessage>{error}</FormMessage></div>}
    <section aria-labelledby="display-prefs" className="card mb-6 px-5 py-4">
      <h2 id="display-prefs" className="text-lg font-semibold">{tr('Hiển thị')}</h2>
      <ThemeToggle />
      <PrefToggle flag="reducedMotion" label={tr('Giảm chuyển động')} hint={tr('Bạn đồng hành đứng yên. Hợp với máy yếu hoặc khi bạn thấy rối mắt.')} />
      <PrefToggle flag="hideMascot" label={tr('Ẩn nhân vật bạn đồng hành')} hint={tr('Thay nhân vật bằng biểu tượng nhỏ.')} />
    </section>
    <BrickCard studs as="section" aria-labelledby="my-buddy-card" className="mb-6 flex flex-wrap items-center justify-between gap-4 px-5 py-4">
      <div className="flex items-center gap-4">
        <AnimatedBuddy kind={buddy.kind} color={buddy.color} size={72} title={buddy.name} />
        <div>
          <h2 id="my-buddy-card" className="text-xl font-extrabold">{tr('Bạn đồng hành: {0}', buddy.name)}</h2>
          <p className="text-sm text-[var(--base-muted)]">{tr('Bạn có thể đổi nhân vật, màu sắc và tên bất cứ lúc nào.')}</p>
        </div>
      </div>
      <Link to="/buddy" className="brick-btn brick-btn--orange">{tr('Đổi bạn đồng hành')}</Link>
    </BrickCard>
    <nav aria-label={tr('Lối tắt')} className="mb-6 flex flex-wrap gap-3">
      <Link to="/placement" className="secondary-button">{tr('Kiểm tra đầu vào')}</Link>
      <Link to="/errors" className="secondary-button">{tr('Lỗi của tôi')}</Link>
      <Link to="/dashboard" className="secondary-button">{tr('Tiến bộ & mục tiêu ngày')}</Link>
      <Link to="/packs" className="secondary-button">{tr('Gói bài ngắn & phiếu in')}</Link>
    </nav>
    <section aria-labelledby="parent-area" className="card mb-6 px-5 py-4 space-y-3">
      <div className="flex items-center gap-2">
        <ShieldCheck size={18} className="text-[var(--chat-accent)]" aria-hidden="true" />
        <h2 id="parent-area" className="text-lg font-semibold">{tr('Khu vực phụ huynh')}</h2>
      </div>
      <p className="text-sm text-[var(--base-muted)]">
        {tr('Tóm tắt nhanh tiến độ, giới hạn từ mới mỗi ngày, và quyền xuất hoặc xóa toàn bộ dữ liệu học tập. Không thu âm giọng nói, không quảng cáo.')}
      </p>
      {(dashSummary || vocabSummary) && (
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-center">
          <div className="rounded-xl bg-[var(--base-page)] p-3">
            <dt className="text-xs text-[var(--base-muted)]">{tr('Bài hôm nay')}</dt>
            <dd className="text-lg font-semibold">{dashSummary ? `${dashSummary.done_today}/${dashSummary.daily_goal}` : '—'}</dd>
          </div>
          <div className="rounded-xl bg-[var(--base-page)] p-3">
            <dt className="text-xs text-[var(--base-muted)]">{tr('Chuỗi ngày')}</dt>
            <dd className="text-lg font-semibold">{dashSummary ? dashSummary.streak_days : '—'}</dd>
          </div>
          <div className="rounded-xl bg-[var(--base-page)] p-3">
            <dt className="text-xs text-[var(--base-muted)]">{tr('Từ đã học')}</dt>
            <dd className="text-lg font-semibold">{vocabSummary ? vocabSummary.total_started : '—'}</dd>
          </div>
          <div className="rounded-xl bg-[var(--base-page)] p-3">
            <dt className="text-xs text-[var(--base-muted)]">{tr('Từ đã thuộc')}</dt>
            <dd className="text-lg font-semibold">{vocabSummary ? vocabSummary.mastered : '—'}</dd>
          </div>
        </dl>
      )}
      {weeklySummary && (
        <div
          data-testid="parent-weekly-summary"
          className="rounded-2xl border border-[var(--base-border)] bg-[var(--base-page)] p-3.5 space-y-1 text-sm"
        >
          <p className="font-semibold text-[var(--base-text)]">
            {tr('Tóm tắt tuần ({0} · chỉ đọc)', weeklySummary.iso_week_key)}
          </p>
          <p className="text-[var(--base-muted)]">
            {tr('Đã học')}{' '}<strong>{weeklySummary.active_days_7d}/7</strong>{' '}{tr('ngày · Hoàn thành')}{' '}
            <strong>{weeklySummary.total_exercises_7d}</strong>{' '}{tr('bài · Xu hướng 14 ngày:')}{' '}
            <strong>{weeklySummary.trend_label_vi}</strong>.
          </p>
        </div>
      )}
      <div className="flex flex-wrap gap-3 pt-1">
        <Link to="/privacy" className="secondary-button text-sm">{tr('Quyền riêng tư & an toàn trẻ em')}</Link>
        <Link to="/account/delete" className="secondary-button text-sm">{tr('Xuất / Xóa tài khoản')}</Link>
      </div>
    </section>
    <div className="grid gap-6 lg:grid-cols-[0.78fr_1.22fr]">
      <aside className="rounded-[1.75rem] bg-[var(--brick-green-shadow)] p-7 text-white sm:p-8"><span className="grid size-12 place-items-center rounded-2xl bg-white/10"><UserRound /></span><p className="mt-7 text-sm text-white/60">{tr('Tài khoản')}</p><h2 className="mt-1 break-all text-xl font-semibold">{profile?.display_name || profile?.email}</h2>{profile?.display_name && <p className="mt-1 break-all text-sm text-white/65">{profile.email}</p>}
        <div className="mt-8 border-t border-white/15 pt-6"><p className="text-sm text-white/60">{tr('Ngôn ngữ đang học')}</p><p className="mt-2 flex items-center gap-2 font-medium">{profile?.language_code.toUpperCase()} <ArrowUpRight size={16} className="text-[var(--chat-soft)]" /></p></div>
        <div className="mt-6 rounded-2xl bg-white/10 p-4"><p className="text-xs text-white/60">{tr('Hồ sơ được tạo')}</p><p className="mt-1 text-sm">{profile ? new Date(profile.created_at).toLocaleDateString(dateLocale, { day: 'numeric', month: 'long', year: 'numeric' }) : '—'}</p></div>
      </aside>
      <section className="rounded-[1.75rem] bg-[var(--base-surface)] p-6 shadow-[0_6px_0_var(--base-border)] sm:p-9">
        <div className="flex items-start gap-3"><span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[var(--chat-soft)] text-[var(--chat-accent)]"><Target size={19} /></span><div><h2 className="text-lg font-semibold">{tr('Thông tin học tập')}</h2><p className="mt-1 text-sm text-[var(--base-muted)]">{tr('Các thay đổi sẽ được lưu vào hồ sơ của bạn.')}</p></div></div>
        {notice && <div role="status" className="mt-5 flex items-center gap-2 rounded-xl bg-[var(--chat-soft)] px-4 py-3 text-sm text-[var(--chat-accent)]"><Check size={17} />{notice}</div>}
        <form onSubmit={submit} className="mt-7 space-y-5">
          <label className="field-label">{tr('Tên hiển thị')}<input className="field-input" autoComplete="name" maxLength={100} value={name} onChange={(e) => setName(e.target.value)} placeholder={tr('Tên bạn muốn mọi người gọi')} /></label>
          <label className="field-label">{tr('Trình độ hiện tại')}
            <select className="field-input" required value={level} onChange={(e) => setLevel(e.target.value)} disabled={levelsError || levels.length === 0}>
              {/* Giữ trình độ đang lưu làm lựa chọn ngay cả khi chưa tải được danh sách. */}
              {!levels.some((option) => option.code === level) && level && <option value={level}>{level}</option>}
              {levels.map((option) => <option key={option.code} value={option.code}>{option.code} — {option.display_name_vi}</option>)}
            </select>
            <span className="mt-1.5 block text-xs font-normal text-[var(--base-muted)]">{levelsError ? tr('Chưa tải được danh sách trình độ; trình độ hiện tại được giữ nguyên.') : tr('Chọn trình độ bạn đang học.')}</span>
          </label>
          <label className="field-label">{tr('Số từ mới mỗi ngày (1–20)')}
            <input type="number" min={1} max={20} className="field-input" value={vocabLimit} onChange={(e) => setVocabLimit(Number(e.target.value))} />
            <span className="mt-1.5 block text-xs font-normal text-[var(--base-muted)]">{tr('Giới hạn thẻ từ vựng mới thêm vào mỗi ngày để không quá tải.')}</span>
          </label>
          <label className="field-label">{COPY.AGE_GROUP_LABEL}
            <select className="field-input" value={ageGroup} onChange={(e) => setAgeGroup(e.target.value as 'child' | 'teen' | 'adult')}>
              <option value="child">{COPY.AGE_GROUP_CHILD}</option>
              <option value="teen">{COPY.AGE_GROUP_TEEN}</option>
              <option value="adult">{COPY.AGE_GROUP_ADULT}</option>
            </select>
            <span className="mt-1.5 block text-xs font-normal text-[var(--base-muted)]">{tr('Không hỏi ngày sinh; bạn có thể đổi bất cứ lúc nào.')}</span>
          </label>
          <label className="field-label">{tr('Mục tiêu học tập')}<textarea className="field-input min-h-28 resize-y" maxLength={1000} value={goal} onChange={(e) => setGoal(e.target.value)} placeholder={tr('Bạn muốn đạt được điều gì khi học?')} /></label>
          <button disabled={busy || !profile} className="primary-button">{busy ? tr('Đang lưu…') : tr('Lưu thay đổi')}</button>
        </form>
      </section>
    </div>
    <p className="mt-8 text-center text-sm text-[var(--base-muted)]">
      {tr('Bản demo học tập — vui lòng không nhập thông tin cá nhân thật.')}{' '}
      <Link to="/privacy" className="inline-touch-link font-bold text-[var(--review-accent)] underline underline-offset-2">
        {tr('Chính sách riêng tư')}
      </Link>
    </p>
  </div>
}
