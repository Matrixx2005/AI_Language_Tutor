import { tr } from '../i18n.ts'
/**
 * "Xuất dữ liệu" (Tuần 8 UI) — gom dữ liệu của CHÍNH người dùng từ các API GET sẵn có (không có endpoint mới)
 * thành một tệp JSON tải về máy. Phần ghép dữ liệu là hàm thuần (test được).
 */
export interface ExportParts {
  profile: unknown
  dashboard: unknown
  exerciseHistory: unknown
  errorSummary: unknown
  chats: { session: unknown; messages: unknown }[]
}

export function buildExport(parts: ExportParts, now: Date = new Date()) {
  return {
    format: 'ai-language-tutor-export-v1',
    exported_at: now.toISOString(),
    note: tr('Dữ liệu của chính bạn, lấy từ máy chủ lúc xuất. Không chứa mật khẩu.'),
    ...parts,
  }
}

export function exportFileName(now: Date = new Date()): string {
  return `du-lieu-hoc-tap-${now.toISOString().slice(0, 10)}.json`
}
