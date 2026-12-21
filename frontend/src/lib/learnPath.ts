/** Tuần 14 – trang Học: đường học theo trình độ và dải 7 ngày (thuần, test được). Chỉ dùng dữ liệu API đã có. */
import type { Dashboard, LessonInfo, LessonRecommendationItem, LessonRecommendationsResponse } from '../types'
import { tr } from '../i18n.ts'

export const MASTERED_AT = 0.75

/** done: đã nắm; suggested: hệ thống gợi ý; learning: đã làm, chưa nắm; later: nên học sau (KHÔNG khóa); todo: chưa học. */
export type PathStatus = 'done' | 'suggested' | 'learning' | 'later' | 'todo'

/** `familiar`: Tuần 15 — chủ đề làm quá ít bài, hiện "Đang làm quen" thay cho phần trăm. */
export interface PathItem { id: string; title: string; mastery: number | null; status: PathStatus; familiar?: boolean }
export interface PathLevel { level: string; items: PathItem[]; done: number }

export const PATH_STATUS_TEXT: Record<PathStatus, string> = {
  done: tr('Đã xong'),
  suggested: tr('Nên học'),
  learning: tr('Đang học'),
  later: tr('Học sau cũng được'),
  todo: tr('Chưa học'),
}

export function buildLearnPath(
  lessons: LessonInfo[],
  mastery: Dashboard['mastery'],
  recommendations: LessonRecommendationItem[],
  statuses: LessonRecommendationsResponse['lesson_statuses'] = {},
  levelOrder: string[] = [],
): PathLevel[] {
  const m = new Map(mastery.map((x) => [x.document_id, x.mastery]))
  const familiar = new Set(mastery.filter((x) => x.getting_familiar === true).map((x) => x.document_id))
  const suggested = new Set(recommendations.map((r) => r.lesson_id))
  // Không có danh mục bài (API ngôn ngữ lỗi) → dựng tạm từ mastery để vẫn chọn được chủ điểm đã học.
  const source: LessonInfo[] = lessons.length > 0 ? lessons : mastery.map((x) => ({ document_id: x.document_id, title: x.title, level: x.level }))
  const byLevel = new Map<string, PathItem[]>()
  for (const l of source) {
    const value = m.has(l.document_id) ? m.get(l.document_id)! : null
    let status: PathStatus
    if ((value ?? 0) >= MASTERED_AT || statuses[l.document_id] === 'mastered') status = 'done'
    else if (suggested.has(l.document_id)) status = 'suggested'
    else if (value != null && value > 0) status = 'learning'
    else if (statuses[l.document_id] === 'locked') status = 'later'
    else status = 'todo'
    const list = byLevel.get(l.level) ?? []
    list.push({ id: l.document_id, title: l.title, mastery: value, status, ...(familiar.has(l.document_id) ? { familiar: true } : {}) })
    byLevel.set(l.level, list)
  }
  const order = [...levelOrder.filter((lv) => byLevel.has(lv)), ...[...byLevel.keys()].filter((lv) => !levelOrder.includes(lv)).sort()]
  return order.map((level) => {
    const items = byLevel.get(level)!
    return { level, items, done: items.filter((i) => i.status === 'done').length }
  })
}

const WEEKDAY = [tr('CN'), tr('T2'), tr('T3'), tr('T4'), tr('T5'), tr('T6'), tr('T7')]

export interface StripDay { date: string; label: string; active: boolean; attempts: number }

/** 7 ngày gần nhất từ activity_14d (ngày theo chuỗi YYYY-MM-DD của máy chủ, không đổi múi giờ). */
export function weekStrip(activity: Dashboard['activity_14d'] | undefined | null): StripDay[] {
  if (!Array.isArray(activity) || activity.length === 0) return []
  return [...activity]
    .filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d.date))
    .sort((a, b) => a.date.localeCompare(b.date))
    .slice(-7)
    .map((d) => ({ date: d.date, label: WEEKDAY[new Date(`${d.date}T00:00:00Z`).getUTCDay()], active: d.attempts > 0, attempts: d.attempts }))
}
