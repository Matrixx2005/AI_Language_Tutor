import { tr } from '../i18n.ts'
import { LoadingState } from './States'

/** Khung xương thay vòng xoay (bản gộp mục 9) — cùng một kiểu tải cho mọi trang. */
export function Loading({ label = tr('Đang tải…') }: { label?: string }) {
  return <LoadingState label={label} />
}
