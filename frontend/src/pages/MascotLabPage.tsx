/**
 * /mascot-lab — CHỈ trong môi trường dev (import.meta.env.DEV). Một Rùa Bảo duy nhất; chọn biểu cảm, kích hoạt sự kiện,
 * ép giảm chuyển động, đếm số animation CSS đang chạy (document.getAnimations, cập nhật mỗi giây bằng setInterval — không rAF).
 */
import { useEffect, useState } from 'react'
import { MascotSprite, MascotStatic } from '../components/mascot/MascotSprite'
import { directMascot, type Expression, type MascotEvent, type MascotState } from '../lib/mascot'
import { CONTRAST_PAIRS } from '../styles/tokens'
import { checkPairs } from '../lib/contrast'

const EXPRESSIONS: Expression[] = ['idle', 'happy', 'think', 'oops', 'sleepy', 'cover_eyes']
const EVENTS: MascotEvent[] = ['thinking', 'answer_correct', 'answer_wrong', 'level_up', 'review_due', 'idle_long', 'idle', 'auth_focus_password', 'auth_error', 'auth_success', 'auth_idle']

export function MascotLabPage() {
  const [state, setState] = useState<MascotState>({ expression: 'idle', reaction: null, bubble: null })
  const [reactKey, setReactKey] = useState(0)
  const [forceReduced, setForceReduced] = useState(false)
  const [staticOnly, setStaticOnly] = useState(false)
  const [running, setRunning] = useState(0)

  useEffect(() => {
    const t = setInterval(() => setRunning(document.getAnimations?.().length ?? 0), 1000)
    return () => clearInterval(t)
  }, [])

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-bold">Mascot lab (dev)</h1>
      <div className="card flex flex-wrap items-center gap-6 px-6 py-6">
        {staticOnly ? <MascotStatic expression={state.expression} size={160} /> : <MascotSprite state={state} reactKey={reactKey} size={160} forceReduced={forceReduced} />}
        <div className="space-y-1 text-sm">
          <p>Biểu cảm: <strong>{state.expression}</strong> · phản ứng: {state.reaction ?? '—'}</p>
          <p>Bong bóng: {state.bubble ?? '—'}</p>
          <p role="status">Animation CSS đang chạy trên trang: <strong>{running}</strong></p>
        </div>
      </div>
      <fieldset className="space-y-2"><legend className="font-semibold">Biểu cảm</legend>
        <div className="flex flex-wrap gap-2">{EXPRESSIONS.map((e) => <button key={e} type="button" className="ghost-button" onClick={() => setState({ expression: e, reaction: null, bubble: null })}>{e}</button>)}</div>
      </fieldset>
      <fieldset className="space-y-2"><legend className="font-semibold">Sự kiện (MascotDirector)</legend>
        <div className="flex flex-wrap gap-2">{EVENTS.map((ev) => <button key={ev} type="button" className="ghost-button" onClick={() => { setState(directMascot(ev, { dueCount: 3 })); setReactKey((k) => k + 1) }}>{ev}</button>)}</div>
      </fieldset>
      <div className="flex flex-wrap gap-4">
        <label className="flex min-h-12 items-center gap-2"><input type="checkbox" checked={forceReduced} onChange={(e) => setForceReduced(e.target.checked)} />Ép giảm chuyển động</label>
        <label className="flex min-h-12 items-center gap-2"><input type="checkbox" checked={staticOnly} onChange={(e) => setStaticOnly(e.target.checked)} />Hình tĩnh dự phòng</label>
      </div>
      <details className="card px-5 py-4"><summary className="cursor-pointer font-semibold">Tương phản token</summary>
        <table className="mt-2 w-full text-sm"><tbody>{checkPairs(CONTRAST_PAIRS).map((r) => <tr key={r.name}><td>{r.name}</td><td className="text-right">{r.ratio}:1 {r.ok ? '✓' : '✗'}</td></tr>)}</tbody></table>
      </details>
    </div>
  )
}
