/**
 * Rùa Bảo — nhân vật gia sư NGUYÊN BẢN của dự án (rùa con mai màu hổ phách, khăn quàng xanh lam, má hồng).
 * Chỉ là SVG tĩnh; chuyển động do CSS (mascot.css) gắn vào ba nhóm: .m-root (phản ứng), .m-body (thở), .m-eyes (chớp mắt).
 * Biểu cảm đổi bằng cách hiện phần tử khác (không animate hình dạng/path).
 */
import type { Expression } from '../../lib/mascot'

const C = {
  skin: 'var(--mascot-skin)',
  skinDark: 'var(--mascot-skin-dark)',
  shell: 'var(--mascot-shell)',
  shellDark: 'var(--mascot-shell-dark)',
  belly: 'var(--mascot-belly)',
  scarf: 'var(--mascot-scarf)',
  ink: 'var(--mascot-ink)',
  cheek: 'var(--mascot-cheek)',
}

function Eyes({ e }: { e: Expression }) {
  if (e === 'happy') return <g fill="none" stroke={C.ink} strokeWidth="3" strokeLinecap="round"><path d="M43 47q5-6 10 0" /><path d="M67 47q5-6 10 0" /></g>
  if (e === 'sleepy') return <g fill="none" stroke={C.ink} strokeWidth="3" strokeLinecap="round"><path d="M43 47h10" /><path d="M67 47h10" /></g>
  if (e === 'cover_eyes') {
    return (
      <g fill={C.skin} stroke={C.ink} strokeWidth="3">
        <ellipse cx="47" cy="48" rx="10" ry="8" transform="rotate(-12 47 48)" />
        <ellipse cx="73" cy="48" rx="10" ry="8" transform="rotate(12 73 48)" />
      </g>
    )
  }
  const look = e === 'think' ? -2 : 0
  return (
    <g fill={C.ink}>
      <circle cx="48" cy={47 + look} r="5" /><circle cx="72" cy={47 + look} r="5" />
      <circle cx="50" cy={45 + look} r="1.6" fill="#fff" /><circle cx="74" cy={45 + look} r="1.6" fill="#fff" />
    </g>
  )
}

function Mouth({ e }: { e: Expression }) {
  const p = { fill: 'none', stroke: C.ink, strokeWidth: 2.5, strokeLinecap: 'round' as const }
  if (e === 'happy') return <path d="M52 57q8 9 16 0z" fill={C.ink} />
  if (e === 'oops') return <ellipse cx="60" cy="59" rx="3.5" ry="4" fill={C.ink} />
  if (e === 'think') return <path d="M55 59h9" {...p} />
  if (e === 'sleepy') return <path d="M56 59q4 3 8 0" {...p} />
  return <path d="M54 57q6 5 12 0" {...p} />
}

export function MascotFigure({ expression, size = 56, title = 'Rùa Bảo' }: { expression: Expression; size?: number; title?: string }) {
  return (
    <svg viewBox="0 0 120 120" width={size} height={size} role="img" aria-label={title} focusable="false">
      <g className="m-root">
        <g className="m-body">
          <ellipse cx="60" cy="112" rx="34" ry="5" fill={C.ink} opacity=".12" />
          <path d="M22 96q-2-38 38-42q40 4 38 42z" fill={C.shell} stroke={C.ink} strokeWidth="3" />
          <path d="M42 70l18-8 18 8-4 18H46z" fill={C.shellDark} opacity=".55" />
          <ellipse cx="60" cy="96" rx="26" ry="14" fill={C.belly} stroke={C.ink} strokeWidth="3" />
          <ellipse cx="38" cy="106" rx="9" ry="6" fill={C.skin} stroke={C.ink} strokeWidth="3" />
          <ellipse cx="82" cy="106" rx="9" ry="6" fill={C.skin} stroke={C.ink} strokeWidth="3" />
          {expression === 'happy'
            ? <g fill={C.skin} stroke={C.ink} strokeWidth="3"><ellipse cx="24" cy="74" rx="6" ry="10" transform="rotate(-30 24 74)" /><ellipse cx="96" cy="74" rx="6" ry="10" transform="rotate(30 96 74)" /></g>
            : expression === 'cover_eyes'
              ? null
              : <g fill={C.skin} stroke={C.ink} strokeWidth="3"><ellipse cx="28" cy="90" rx="6" ry="9" /><ellipse cx="92" cy="90" rx="6" ry="9" /></g>}
        </g>
        <g className="m-head">
          <circle cx="60" cy="48" r="26" fill={C.skin} stroke={C.ink} strokeWidth="3" />
          <path d="M38 66q22 12 44 0l-3 7q-19 9-38 0z" fill={C.scarf} stroke={C.ink} strokeWidth="2.5" />
          <circle cx="42" cy="56" r="4" fill={C.cheek} opacity=".7" /><circle cx="78" cy="56" r="4" fill={C.cheek} opacity=".7" />
          <g className="m-eyes"><Eyes e={expression} /></g>
          <Mouth e={expression} />
          {expression === 'oops' && <path d="M86 34q4 6 0 9q-4-3 0-9z" fill={C.scarf} opacity=".8" />}
          {expression === 'think' && <g fill={C.ink}><circle cx="92" cy="24" r="2" /><circle cx="99" cy="17" r="2.6" /><circle cx="107" cy="9" r="3.2" /></g>}
          {expression === 'sleepy' && <text x="88" y="24" fontSize="14" fontWeight="700" fill={C.skinDark}>z</text>}
        </g>
      </g>
    </svg>
  )
}
