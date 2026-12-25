// Thanh bên trái (≥ 1024 px) / menu đáy nổi (< 1024 px), menu tài khoản (avatar), thu gọn nhớ lựa chọn, cột phải ≥ 1100 px, đăng xuất.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

const mockApi = vi.hoisted(() => ({
  hasToken: true,
  clearToken: vi.fn(),
  logout: vi.fn(),
  dashboard: vi.fn(),
  nextExercise: vi.fn(),
  reviewSummary: vi.fn(),
}))
vi.mock('../../src/api/client', async (importOriginal) => ({ ...(await importOriginal<typeof import('../../src/api/client')>()), api: mockApi }))
const { AppLayout } = await import('../../src/components/AppLayout')

/** Giả lập màn hình rộng `width` px cho matchMedia (min-/max-width). */
function screenWidth(width: number) {
  window.matchMedia = ((q: string) => {
    const min = /min-width:\s*(\d+)px/.exec(q), max = /max-width:\s*(\d+)px/.exec(q)
    const matches = (min ? width >= Number(min[1]) : true) && (max ? width <= Number(max[1]) : true) && !/reduce/.test(q)
    return { matches, media: q, addEventListener: () => {}, removeEventListener: () => {} } as unknown as MediaQueryList
  }) as typeof window.matchMedia
}

const DASH = { streak_days: 4, done_today: 2, daily_goal: 4, review: { due_today: 12 } }
const NEXT = { exercise_id: 'e1', exercise_type: 'mcq', topic: 'past simple', reason: { code: 'weak_topic', message: '' } }

function renderAt(path: string) {
  return render(<MemoryRouter initialEntries={[path]}><AppLayout><p>nội dung</p></AppLayout></MemoryRouter>)
}

beforeEach(() => {
  localStorage.clear()
  mockApi.clearToken.mockReset()
  mockApi.logout.mockReset().mockResolvedValue(undefined)
  mockApi.dashboard.mockResolvedValue(DASH)
  mockApi.nextExercise.mockResolvedValue(NEXT)
})
afterEach(cleanup)

describe('SideNav (màn rộng)', () => {
  it('4 mục chính và Lỗi của tôi có nhãn (V2 mục 5), aria-current đúng mục, huy hiệu 9+ ở Ôn tập; không có thanh tab đáy', async () => {
    screenWidth(1280)
    renderAt('/review')
    const nav = screen.getByRole('navigation', { name: 'Điều hướng chính' })
    const links = within(nav).getAllByRole('link')
    expect(links.map((l) => l.textContent?.replace(/\d|\+/g, '').trim())).toEqual(['Học', 'Ôn tập', 'Gia sư', 'Lỗi của tôi', 'Khám phá'])
    expect(links.map((l) => l.getAttribute('href'))).toEqual(['/learn', '/review', '/chat', '/errors', '/explore'])
    const review = await within(nav).findByRole('link', { name: 'Ôn tập hôm nay (9+ bài đến hạn)' })
    expect(review.getAttribute('aria-current')).toBe('page')
    expect(within(nav).getByRole('link', { name: 'Hỏi gia sư AI' }).getAttribute('aria-current')).toBeNull()
    // Mục đang chọn được tô nền theo màu tính năng (lớp is-current + data-feature), các mục khác thì không.
    expect(review.className).toContain('is-current')
    expect(review.getAttribute('data-feature')).toBe('review')
    expect(within(nav).getAllByRole('link').filter((l) => l.className.includes('is-current'))).toHaveLength(1)
    expect(document.querySelector('.bottom-tabs')).toBeNull()
    expect(screen.getAllByRole('navigation', { name: 'Điều hướng chính' })).toHaveLength(1)
  })

  it('số ở mục Ôn tập = bài lỗi + từ vựng đến hạn, khớp trang Ôn tập', async () => {
    mockApi.dashboard.mockResolvedValue({ ...DASH, review: { due_today: 1 } })
    ;(mockApi as Record<string, unknown>).vocabSummary = vi.fn().mockResolvedValue({ due_today: 4 })
    try {
      screenWidth(1280)
      renderAt('/review')
      expect(await screen.findByRole('link', { name: 'Ôn tập hôm nay (5 bài đến hạn)' })).toBeTruthy()
    } finally { delete (mockApi as Record<string, unknown>).vocabSummary }
  })

  it('menu tài khoản (avatar) chứa mục phụ, Esc đóng; mục phụ KHÔNG nằm trong thanh chính', () => {
    screenWidth(1280)
    renderAt('/learn')
    const more = screen.getByRole('button', { name: 'Tài khoản và tùy chọn' })
    expect(more.getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(more)
    const menu = document.getElementById('account-menu')!
    for (const label of ['Tiến bộ', 'Lỗi của tôi', 'Hồ sơ', 'Kiểm tra đầu vào', 'Xuất dữ liệu', 'Xóa tài khoản', 'Đăng xuất']) expect(within(menu).getByText(label)).toBeTruthy()
    expect(within(menu).getByRole('link', { name: 'Tiến bộ' }).getAttribute('href')).toBe('/dashboard')
    expect(within(menu).getByRole('link', { name: 'Lỗi của tôi' }).getAttribute('href')).toBe('/errors')
    expect(within(screen.getByRole('navigation', { name: 'Điều hướng chính' })).queryByText('Hồ sơ')).toBeNull()
    expect(within(screen.getByRole('navigation', { name: 'Điều hướng chính' })).queryByText('Tiến bộ')).toBeNull()
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(document.getElementById('account-menu')).toBeNull()
  })

  it('thu gọn còn icon và NHỚ lựa chọn (localStorage)', () => {
    screenWidth(1280)
    renderAt('/learn')
    fireEvent.click(screen.getByRole('button', { name: 'Thu gọn thanh điều hướng' }))
    expect(within(screen.getByRole('navigation', { name: 'Điều hướng chính' })).queryByText('Khám phá')).toBeNull() // chỉ còn icon (nhãn nằm ở aria-label)
    expect(screen.getByRole('link', { name: 'Khám phá thêm' })).toBeTruthy()
    expect(localStorage.getItem('alt_pref_nav_collapsed')).toBe('1')
    cleanup()
    renderAt('/learn')
    expect(screen.getByRole('button', { name: 'Mở rộng thanh điều hướng' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('localStorage bị chặn vẫn chạy được', () => {
    screenWidth(1280)
    const spy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    const set = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
    renderAt('/learn')
    fireEvent.click(screen.getByRole('button', { name: 'Thu gọn thanh điều hướng' }))
    expect(screen.getByRole('button', { name: 'Mở rộng thanh điều hướng' })).toBeTruthy()
    spy.mockRestore()
    set.mockRestore()
  })

  it('cột phải (≥ 1100 px): mục tiêu, thẻ ôn, bài nên làm tiếp từ /next; không có khi < 1100 px hoặc ở trang Học', async () => {
    screenWidth(1280)
    renderAt('/dashboard')
    const rail = await screen.findByRole('complementary', { name: 'Tóm tắt hôm nay' })
    expect(await within(rail).findByText('Bài nên làm tiếp')).toBeTruthy()
    expect(within(rail).getByText('12 bài đang chờ bạn.')).toBeTruthy()
    cleanup()
    mockApi.nextExercise.mockClear()
    screenWidth(1060)
    renderAt('/dashboard')
    expect(screen.queryByRole('complementary', { name: 'Tóm tắt hôm nay' })).toBeNull()
    expect(mockApi.nextExercise).not.toHaveBeenCalled() // không gọi /next khi không cần
    cleanup()
    screenWidth(1280)
    renderAt('/learn')  // trang Học có cột phải riêng
    expect(screen.queryByRole('complementary', { name: 'Tóm tắt hôm nay' })).toBeNull()
    cleanup()
    renderAt('/review')  // trang Ôn tập cũng vậy: khỏi lặp nút "Ôn ngay"
    expect(screen.queryByRole('complementary', { name: 'Tóm tắt hôm nay' })).toBeNull()
  })

  it('thanh trên: chuỗi ngày, mục tiêu n/mục tiêu, chọn ngôn ngữ; không còn banner demo trên cùng', async () => {
    screenWidth(1280)
    renderAt('/learn')
    expect(await screen.findByText('4 ngày', { exact: false })).toBeTruthy()
    expect(document.querySelector('.top-bar')!.textContent).toContain('2/4 bài')
    expect(screen.getByLabelText('Ngôn ngữ giao diện')).toBeTruthy()
    expect(document.querySelector('.demo-banner')).toBeNull()
  })
})

describe('Tuần 14 – D: trang con tô đúng mục chính', () => {
  it.each([['/dashboard', 'Khám phá thêm'], ['/errors', 'Lỗi của tôi'], ['/practice', 'Học hôm nay']])('%s → aria-current ở "%s"', (path, name) => {
    screenWidth(1280)
    renderAt(path)
    const nav = screen.getByRole('navigation', { name: 'Điều hướng chính' })
    expect(within(nav).getByRole('link', { name }).getAttribute('aria-current')).toBe('page')
    expect(within(nav).getAllByRole('link').filter((l) => l.getAttribute('aria-current') === 'page')).toHaveLength(1)
  })
})

describe('Màn hẹp (< 1024 px)', () => {
  it('menu đáy nổi với 4 mục, không có thanh dọc; nút avatar ở thanh trên; đăng xuất xóa token', async () => {
    screenWidth(360)
    renderAt('/review')
    const tabs = screen.getByRole('navigation', { name: 'Điều hướng chính' })
    expect(tabs.className).toContain('bottom-tabs')
    expect(within(tabs).getAllByRole('link')).toHaveLength(4)
    expect(within(tabs).getByRole('link', { name: /Ôn tập hôm nay/ }).getAttribute('aria-current')).toBe('page')
    expect(document.querySelector('.side-nav')).toBeNull()
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Tài khoản và tùy chọn' })) })
    // Lệnh đăng xuất phải đi TRƯỚC khi xóa trạng thái (cookie CSRF), nếu không máy chủ trả 403 và cookie phiên còn nguyên.
    let clearedBeforeLogout: boolean | null = null
    mockApi.logout.mockImplementation(async () => { clearedBeforeLogout = mockApi.clearToken.mock.calls.length > 0 })
    fireEvent.click(screen.getByRole('button', { name: 'Đăng xuất' }))
    await waitFor(() => expect(mockApi.clearToken).toHaveBeenCalled())
    expect(mockApi.logout).toHaveBeenCalledTimes(1)
    expect(clearedBeforeLogout).toBe(false)
  })

  it.each([[768, true], [1023, true], [1024, false], [1280, false]])('%i px → menu đáy: %s (thanh bên 240 px từ 1024 px)', (width, bottom) => {
    screenWidth(width)
    renderAt('/learn')
    expect(!!document.querySelector('.bottom-tabs')).toBe(bottom)
    expect(!!document.querySelector('.side-nav')).toBe(!bottom)
  })
})

describe('Luyện đề – phòng thi tập trung', () => {
  it('đang làm một lượt đề: không thanh bên, không tab đáy; danh sách đề /exams vẫn có khung thường', () => {
    screenWidth(1280)
    renderAt('/exams/att1')
    expect(screen.queryByRole('navigation', { name: 'Điều hướng chính' })).toBeNull()
    expect(screen.getByText('nội dung')).toBeTruthy()
    cleanup()
    screenWidth(600)
    renderAt('/exams/att1')
    expect(document.querySelector('.bottom-tabs')).toBeNull()
    cleanup()
    screenWidth(1280)
    renderAt('/exams')
    expect(screen.getByRole('navigation', { name: 'Điều hướng chính' })).toBeTruthy()
  })
})
