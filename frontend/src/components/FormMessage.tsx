import { AlertCircle } from 'lucide-react'

export function FormMessage({ children }: { children: React.ReactNode }) {
  return <div role="alert" className="flex items-start gap-2 rounded-xl border border-[var(--wrong-border)] bg-[var(--wrong-soft)] px-4 py-3 text-sm text-[var(--wrong-text)]"><AlertCircle size={17} className="mt-0.5 shrink-0" />{children}</div>
}

export function FieldError({ children }: { children?: string }) {
  return children ? <p className="mt-1.5 text-xs text-[var(--wrong-text)]">{children}</p> : null
}
