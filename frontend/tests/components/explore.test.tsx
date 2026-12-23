// Tuần 14 – C: trang Khám phá. Đủ ô và đúng đường dẫn, Giáo viên ảo chỉ khi máy chủ bật,
// ô không có nội dung cho người này ghi "Đang chuẩn bị", gợi ý bài + chủ đề trẻ em chuyển sang đây (API giả, không mạng).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { COPY } from '../../src/copy/vi'
import { resetFeatureCache } from '../../src/hooks/useFeatures'
import { ExplorePage, PREPARING } from '../../src/pages/ExplorePage'

const tile = (id: string) => screen.getByTestId(`explore-tile-${id}`)
const href = (id: string) => within(tile(id)).queryByRole('link')?.getAttribute('href') ?? null

function show() {
  return render(<MemoryRouter><ExplorePage /></MemoryRouter>)
}

beforeEach(() => {
  resetFeatureCache()
  vi.spyOn(api, 'getFeatures').mockResolvedValue({ teacher: true } as never)
  vi.spyOn(api, 'vocabHome').mockResolvedValue({ summary: { total_started: 5, mastered: 0, due_today: 0, daily_new_limit: 5, new_today: 5 }, recent_due: 0, hard: 0, sets: [{ id: 'travel' }] } as never)
  vi.spyOn(api, 'dictationNext').mockResolvedValue({ pair_id: 'p1' } as never)
  vi.spyOn(api, 'listPacks').mockResolvedValue([{ id: 'pack-1' }] as never)
  vi.spyOn(api, 'listExams').mockResolvedValue([{ paper_id: 'p1' }] as never)
  vi.spyOn(api, 'learnRecommendations').mockResolvedValue({
    level: 'A1', lesson_statuses: {},
    recommendations: [{ lesson_id: 'a1-be', title: 'Động từ to be', level: 'A1', reason_code: 'next_unlocked', reason_vi: 'Bài nền tảng.', mastery: 0, due_count: 0 }],
  })
  vi.spyOn(api, 'listKidsTopics').mockResolvedValue({ items: [{ id: 'animals', title_vi: 'Con vật', words: [{ word: 'cat', icon_key: 'cat' }, { word: 'dog', icon_key: 'dog' }] }] } as never)
})

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('Khám phá', () => {
  it('người lớn, máy chủ bật giáo viên: đủ 8 ô, đúng đường dẫn', async () => {
    show()
    await waitFor(() => expect(screen.queryByTestId('explore-tile-teacher')).toBeTruthy())
    expect(href('topics')).toBe('/learn?section=path')
    expect(href('vocab')).toBe('/vocab')
    expect(href('dictation')).toBe('/learn?tab=dictation')
    expect(href('packs')).toBe('/packs')
    await waitFor(() => expect(screen.queryByTestId('explore-tile-exams')).toBeTruthy())
    expect(href('exams')).toBe('/exams')
    expect(href('teacher')).toBe('/teacher')
    expect(href('errors')).toBe('/errors')
    expect(href('progress')).toBe('/dashboard')
    expect(screen.getAllByRole('listitem').filter((li) => li.dataset.testid?.startsWith('explore-tile-'))).toHaveLength(8)
  })

  it('máy chủ tắt giáo viên ảo → không có ô Giáo viên ảo', async () => {
    vi.mocked(api.getFeatures).mockResolvedValue({ teacher: false } as never)
    show()
    await waitFor(() => expect(api.getFeatures).toHaveBeenCalled())
    await screen.findByTestId('explore-tile-progress')
    expect(screen.queryByTestId('explore-tile-teacher')).toBeNull()
  })

  it('nhóm bé không có nội dung chưa duyệt: Từ vựng, Chép chính tả, Gói bài ghi "Đang chuẩn bị", không có link', async () => {
    vi.mocked(api.vocabHome).mockResolvedValue({ summary: { total_started: 0, mastered: 0, due_today: 0, daily_new_limit: 5, new_today: 0 }, recent_due: 0, hard: 0, sets: [] })
    vi.mocked(api.dictationNext).mockRejectedValue(new ApiRequestError('none', 404, 'not_found'))
    vi.mocked(api.listPacks).mockResolvedValue([])
    show()
    for (const id of ['vocab', 'dictation', 'packs']) {
      await waitFor(() => expect(within(tile(id)).getByText(PREPARING)).toBeTruthy())
      expect(href(id)).toBeNull()
    }
    expect(href('topics')).toBe('/learn?section=path')  // ô khác vẫn vào được
  })

  it('đã hết hạn mức từ mới hôm nay vẫn tính là có Từ vựng; lỗi mạng khi kiểm tra thì vẫn cho bấm', async () => {
    vi.mocked(api.dictationNext).mockRejectedValue(new ApiRequestError('mất mạng', 0, 'network_error'))
    show()
    await waitFor(() => expect(api.dictationNext).toHaveBeenCalled())
    expect(href('vocab')).toBe('/vocab')
    expect(href('dictation')).toBe('/learn?tab=dictation')
  })

  it('Luyện đề: chưa có đề thì ghi "Đang chuẩn bị"; kiểm tra bị lỗi thì vẫn hiện ô bình thường và bấm được', async () => {
    vi.mocked(api.listExams).mockResolvedValue([])
    show()
    await waitFor(() => expect(within(tile('exams')).getByText(PREPARING)).toBeTruthy())
    cleanup()
    vi.mocked(api.listExams).mockRejectedValue(new ApiRequestError('mất mạng', 0, 'network_error'))
    show()
    await waitFor(() => expect(api.listExams).toHaveBeenCalled())
    expect(href('exams')).toBe('/exams')
    expect(within(tile('exams')).getByText('Đề A1, A2, B1 — tự chọn trình độ.')).toBeTruthy()
  })

  it('gợi ý bài và chủ đề trẻ em hiện ở Khám phá', async () => {
    show()
    expect(await screen.findByRole('region', { name: COPY.RECOMMENDED_HEADING })).toBeTruthy()
    expect(await screen.findByRole('region', { name: COPY.KIDS_TOPICS_HEADING })).toBeTruthy()
    expect(screen.getByText('Con vật')).toBeTruthy()
  })
})
