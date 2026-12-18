import { tr } from '../i18n.ts'
/** Chấm tiến độ của luồng chào mừng (mẫu B): viên dài = bước hiện tại. */
export function StepDots({ step, total = 3 }: { step: number; total?: number }) {
  return (
    <div role="img" aria-label={tr('Bước {0} trên {1}', step, total)} className="onb-steps">
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={i + 1 === step ? 'is-current' : i + 1 < step ? 'is-done' : ''} />
      ))}
    </div>
  )
}
