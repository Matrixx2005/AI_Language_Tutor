import { tr } from '../i18n.ts'
export function Loading({ label = tr('Đang tải…') }: { label?: string }) {
  return <div className="flex items-center justify-center gap-3 py-14 text-sm text-[var(--base-muted)]" role="status"><span className="size-5 animate-spin rounded-full border-2 border-[var(--chat-border)] border-t-[var(--chat-accent)]" />{label}</div>
}
