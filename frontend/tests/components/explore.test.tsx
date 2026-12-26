// Tuần 14 – C: trang Khám phá. Đủ ô và đúng đường dẫn, Giáo viên ảo chỉ khi máy chủ bật,
// ô không có nội dung cho người này ghi "Đang chuẩn bị", gợi ý bài + chủ đề trẻ em chuyển sang đây (API giả, không mạng).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { COPY } from '../../src/copy/vi'
import { resetFeatureCache } from '../../src/hooks/useFeatures'
import { clearLanguageCache } from '../../src/hooks/useLanguageInfo'
import { ExplorePage, PREPARING } from '../../src/pages/ExplorePage'

const tile = (id: string) => screen.getByTestId(`explore-tile-${id}`)
const href = (id: string) => within(tile(id)).queryByRole('link')?.getAttribute('href') ?? null

function show() {
  return render(<MemoryRouter><ExplorePage /></MemoryRouter>)
}

beforeEach(() => {
  resetFeatureCache()
  clearLanguageCache()
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ age_group: 'adult' } as never)
  vi.spyOn(api, 'dashboard').mockResolvedValue({ mastery: [] } as never)
  vi.spyOn(api, 'getLanguage').mockResolvedValue({ levels: [{ code: 'A1' }, { code: 'A2' }], error_types: [], lessons: [
    { document_id: 'a1-be', title: 'Động từ to be', level: 'A1' }, { document_id: 'a2-past', title: 'Quá khứ đơn', level: 'A2' }] } as never)
  vi.spyOn(api, 'getFeatures').mockResolvedValue({ teacher: true } as never)
  vi.spyOn(api, 'vocabHome').mockResolvedValue({ summary: { total_started: 5, mastered: 0, due_today: 0, daily_new_limit: 5, new_today: 5 }, recent_due: 0, hard: 0, sets: [{ id: 'travel', title_vi: 'Du lịch', kind: 'topic', icon: 'plane', level: 'A1–B1', total: 30, started: 0, mastered: 0, percent: 0 }, { id: 'kids-animals', title_vi: 'Con vật', kind: 'kids', icon: 'cat', level: 'A1', total: 15, started: 3, mastered: 0, percent: 4 }, { id: 'kids-family', title_vi: 'Gia đình', kind: 'kids', icon: 'family', level: 'A1', total: 15, started: 0, mastered: 0, percent: 0 }] } as never)
  vi.spyOn(api, 'dictationNext').mockResolvedValue({ pair_id: 'p1' } as never)
  vi.spyOn(api, 'listPacks').mockResolvedValue([{ id: 'pack-1' }] as never)
  vi.spyOn(api, 'listExams').mockResolvedValue([{ paper_id: 'p1' }] as never)
  vi.spyOn(api, 'learnRecommendations').mockResolvedValue({
    level: 'A1', lesson_statuses: {},
    recommendations: [{ lesson_id: 'a1-be', title: 'Động từ to be', level: 'A1', reason_code: 'next_unlocked', reason_vi: 'Bài nền tảng.', mastery: 0, due_count: 0 }],
  })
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

  it('người lớn thấy Từ vựng theo chủ đề, không thấy chủ đề cho bé dù API có trả; gợi ý có tên bài và lý do', async () => {
    vi.mocked(api.getMyProfile).mockResolvedValue({ age_group: 'adult' } as never)
    show()
    const topics = await screen.findByRole('region', { name: COPY.VOCAB_TOPICS_HEADING })
    expect(within(topics).getAllByRole('link').map((a) => a.getAttribute('href'))).toEqual(['/vocab/sets/travel'])
    expect(topics.textContent).toContain('30 từ · A1–B1')
    const box = await screen.findByRole('region', { name: COPY.RECOMMENDED_HEADING })
    expect(within(box).getByText('Động từ to be')).toBeTruthy()
    expect(within(box).getByText('Bài nền tảng.')).toBeTruthy()
    await waitFor(() => expect(api.vocabHome).toHaveBeenCalled())
    expect(screen.queryByText('Con vật')).toBeNull()
    expect(screen.queryByText(COPY.KIDS_TOPICS_HEADING)).toBeNull()
  })

  it('chọn cấp bằng nút aria-pressed: hiện đúng chủ điểm thật của cấp đó; thiếu danh mục bài thì ẩn', async () => {
    show()
    const group = await screen.findByRole('group', { name: 'Chọn cấp' })
    const a2 = within(group).getByRole('button', { name: /^A2/ })
    expect(within(group).getByRole('button', { name: /^A1/ }).getAttribute('aria-pressed')).toBe('true')
    expect(screen.queryByRole('link', { name: 'Quá khứ đơn' })).toBeNull()
    fireEvent.click(a2)
    expect(a2.getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByRole('link', { name: 'Quá khứ đơn' }).getAttribute('href')).toContain('a2-past')
    cleanup()
    vi.mocked(api.getLanguage).mockRejectedValue(new Error('x'))
    clearLanguageCache()
    show()
    await screen.findByTestId('explore-tile-progress')
    expect(screen.queryByRole('group', { name: 'Chọn cấp' })).toBeNull()
  })

  it('tài khoản trẻ em thấy chủ đề cho bé; chưa có nội dung thì ghi "Đang chuẩn bị"', async () => {
    vi.mocked(api.getMyProfile).mockResolvedValue({ age_group: 'child' } as never)
    show()
    const box = await screen.findByRole('region', { name: COPY.KIDS_TOPICS_HEADING })
    expect(screen.queryByText(COPY.VOCAB_TOPICS_HEADING)).toBeNull()
    const links = within(box).getAllByRole('link')
    expect(links.map((a) => a.getAttribute('href'))).toEqual(['/vocab/sets/kids-animals', '/vocab/sets/kids-family'])  // chỉ bộ thiếu nhi, bấm được
    expect(links[0].textContent).toContain('Con vật')
    expect(links[0].textContent).toContain('15 từ')
    for (const a of links) expect(a.querySelector('svg')).toBeTruthy()  // chủ đề nào cũng có hình
    cleanup()
    vi.mocked(api.vocabHome).mockResolvedValue({ summary: { total_started: 0 }, sets: [] } as never)
    show()
    expect((await screen.findByTestId('kids-empty')).textContent).toContain(PREPARING)
  })
})
