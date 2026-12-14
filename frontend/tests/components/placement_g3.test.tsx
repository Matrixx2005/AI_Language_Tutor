// /placement theo mẫu LamBai + KetQua: mỗi màn một câu, "Câu trước", chỉ nộp khi đủ câu; kết quả có vòng điểm,
// "Nên ôn trước", "Dùng <bậc> và vào học" / "Giữ mức tôi đã chọn" và mục "Xem chi tiết". API không đổi.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { api } from '../../src/api/client'
import { PlacementPage } from '../../src/pages/PlacementPage'
import type { PlacementAttempt, PlacementOutcome } from '../../src/types'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

const NO_WRONG_WORD = /(?<![\p{L}\p{N}_])sai(?![\p{L}\p{N}_])/u

function make30Attempt(): PlacementAttempt {
  return {
    attempt_id: 'att-g3-1',
    language_code: 'en',
    status: 'in_progress',
    started_at: '2026-12-09T10:00:00Z',
    completed_at: null,
    questions: Array.from({ length: 30 }, (_, idx) => ({
      question_id: `q-${idx + 1}`,
      position: idx + 1,
      category: idx % 2 === 0 ? 'grammar' : 'vocabulary',
      prompt: `Sample question ${idx + 1}: She ___ to school.`,
      options: ['goes', 'go', 'going', 'went'],
    })),
    result: null,
  }
}

const RESULT: PlacementOutcome = {
  score: 18, max_score: 30, percent: 60, suggested_level_code: 'A2', suggested_level_name_vi: 'Sơ trung cấp',
  applied_at: null, disclaimer: 'Kết quả chỉ là đề xuất.',
  groups: [],
  weak_groups: [{ level_code: 'A2', category: 'grammar', correct: 2, total: 5, percent: 40, weak: true }],
  missed_topics: ['Past simple'],
  review: [{ question_id: 'q-1', prompt: 'She ___ to school.', options: ['goes', 'go'], selected: 'go', correct_answer: 'goes', is_correct: false, explanation: null }],
}

function LocationSpy() {
  return <div data-testid="loc">{useLocation().pathname}</div>
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/placement']}>
      <Routes>
        <Route path="/placement" element={<PlacementPage />} />
        <Route path="*" element={<LocationSpy />} />
      </Routes>
    </MemoryRouter>,
  )
}

const pick = (option: string) => fireEvent.click(within(screen.getByRole('group')).getByRole('button', { name: option }))

describe('/placement — làm bài từng câu (mẫu LamBai)', () => {
  it('khóa "Câu tiếp theo" khi chưa chọn, "Câu trước" giữ lựa chọn, chỉ nộp khi đủ 30 câu và không chứa chữ "sai"', async () => {
    window.scrollTo = vi.fn()
    vi.spyOn(api, 'listPlacementAttempts').mockResolvedValue([])
    vi.spyOn(api, 'startPlacement').mockResolvedValue(make30Attempt())
    const submitSpy = vi.spyOn(api, 'submitPlacement').mockResolvedValue({ ...make30Attempt(), status: 'completed', completed_at: '2026-12-09T10:10:00Z', result: RESULT })
    const { container } = renderPage()

    fireEvent.click(await screen.findByRole('button', { name: 'Bắt đầu' }))
    expect(await screen.findByText('Câu 1/30')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Thoát' }).getAttribute('href')).toBe('/learn')
    expect(screen.queryByRole('button', { name: 'Câu trước' })).toBeNull()
    const next = () => screen.getByRole('button', { name: 'Câu tiếp theo' }) as HTMLButtonElement
    expect(next().disabled).toBe(true)
    expect(container.textContent?.toLowerCase()).not.toMatch(NO_WRONG_WORD)

    pick('went')
    expect(next().disabled).toBe(false)
    fireEvent.click(next())
    expect(screen.getByText('Câu 2/30')).toBeTruthy()
    expect(document.activeElement?.textContent).toContain('Sample question 2')

    fireEvent.click(screen.getByRole('button', { name: 'Câu trước' }))
    expect(screen.getByText('Câu 1/30')).toBeTruthy()
    expect(within(screen.getByRole('group')).getByRole('button', { name: 'went' }).getAttribute('aria-pressed')).toBe('true')
    pick('goes') // đổi ý
    fireEvent.click(next())

    for (let n = 2; n < 30; n += 1) { pick('goes'); fireEvent.click(next()) }
    expect(screen.getByText('Câu 30/30')).toBeTruthy()
    const submitBtn = screen.getByTestId('placement-submit-btn') as HTMLButtonElement
    expect(submitBtn.disabled).toBe(true)
    expect(screen.getByTestId('placement-unanswered-status').textContent).toBe('Còn 1 câu chưa trả lời')
    expect(screen.getByRole('progressbar', { name: 'Tiến độ làm bài' }).getAttribute('aria-valuenow')).toBe('29')

    pick('goes')
    expect(submitBtn.disabled).toBe(false)
    expect(screen.queryByTestId('placement-unanswered-status')).toBeNull()
    await act(async () => { fireEvent.click(submitBtn) })
    expect(submitSpy).toHaveBeenCalledTimes(1)
    const sent = submitSpy.mock.calls[0][1]
    expect(Object.keys(sent)).toHaveLength(30)
    expect(sent['q-1']).toBe('goes')
  })
})

describe('/placement — "Thoát" khi đang làm', () => {
  async function startTest() {
    window.scrollTo = vi.fn()
    vi.spyOn(api, 'listPlacementAttempts').mockResolvedValue([])
    vi.spyOn(api, 'startPlacement').mockResolvedValue(make30Attempt())
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Bắt đầu' }))
    await screen.findByText('Câu 1/30')
  }

  it('chưa chọn đáp án nào: "Thoát" là liên kết thẳng về /learn, không hỏi', async () => {
    await startTest()
    expect(screen.getByRole('link', { name: 'Thoát' }).getAttribute('href')).toBe('/learn')
    expect(screen.queryByRole('alertdialog')).toBeNull()
  })

  it('đã chọn ít nhất một đáp án: hỏi xác nhận ngay trong trang (không dùng window.confirm), "Ở lại" giữ bài, "Thoát" về /learn', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm')
    await startTest()
    pick('went')
    const exit = screen.getByRole('button', { name: 'Thoát' })
    fireEvent.click(exit)
    const dialog = screen.getByRole('alertdialog', { name: 'Thoát bài kiểm tra?' })
    expect(dialog.textContent).toContain('Bạn đã chọn 1/30 câu')
    expect(document.activeElement?.textContent).toBe('Ở lại làm tiếp')
    expect(confirmSpy).not.toHaveBeenCalled()

    fireEvent.click(within(dialog).getByRole('button', { name: 'Ở lại làm tiếp' }))
    expect(screen.queryByRole('alertdialog')).toBeNull()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Thoát' }))
    expect(screen.getByText('Câu 1/30')).toBeTruthy()
    expect(within(screen.getByRole('group')).getByRole('button', { name: 'went' }).getAttribute('aria-pressed')).toBe('true')

    fireEvent.click(screen.getByRole('button', { name: 'Thoát' }))
    fireEvent.keyDown(screen.getByRole('alertdialog'), { key: 'Escape' })
    expect(screen.queryByRole('alertdialog')).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Thoát' }))
    fireEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Thoát' }))
    expect(screen.getByTestId('loc').textContent).toBe('/learn')
    expect(confirmSpy).not.toHaveBeenCalled()
  })
})

describe('/placement — kết quả (mẫu KetQua)', () => {
  function completed(over: Partial<PlacementOutcome> = {}): PlacementAttempt {
    return { ...make30Attempt(), status: 'completed', completed_at: '2026-12-09T10:10:00Z', questions: null, result: { ...RESULT, ...over } }
  }
  const summary = (applied_at: string | null) => ({
    attempt_id: 'att-g3-1', status: 'completed' as const, language_code: 'en', started_at: '2026-12-09T10:00:00Z',
    completed_at: '2026-12-09T10:10:00Z', suggested_level_code: 'A2', score: 18, max_score: 30, applied_at,
  })

  it('vòng điểm, "Nên ôn trước", "Dùng A2 và vào học" áp dụng rồi về /learn; chi tiết cũ nằm trong "Xem chi tiết"', async () => {
    vi.spyOn(api, 'listPlacementAttempts').mockResolvedValue([summary(null)])
    vi.spyOn(api, 'getPlacementAttempt').mockResolvedValue(completed())
    const applySpy = vi.spyOn(api, 'applyPlacement').mockResolvedValue({ current_level_code: 'A2' } as never)
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Bạn hợp với bậc A2!' })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Đúng 18 trên 30 câu' })).toBeTruthy()
    const weak = screen.getByRole('heading', { name: 'Nên ôn trước' }).parentElement!
    expect(weak.textContent).toContain('Ngữ pháp A2')
    expect(weak.textContent).toContain('2/5')
    expect(screen.getByRole('link', { name: 'Giữ mức tôi đã chọn' }).getAttribute('href')).toBe('/learn')
    const details = screen.getByText('Xem chi tiết').closest('details')!
    expect(details.open).toBe(false)
    expect(within(details).getByRole('heading', { name: 'Xem lại từng câu' })).toBeTruthy()
    expect(within(details).getByRole('button', { name: /Làm lại bài kiểm tra/ })).toBeTruthy()

    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Dùng A2 và vào học' })) })
    expect(applySpy).toHaveBeenCalledWith('att-g3-1')
    expect(screen.getByTestId('loc').textContent).toBe('/learn')
  })

  it('đã dùng kết quả: không còn nút áp dụng, chỉ "Vào học"', async () => {
    vi.spyOn(api, 'listPlacementAttempts').mockResolvedValue([summary('2026-12-09T10:11:00Z')])
    vi.spyOn(api, 'getPlacementAttempt').mockResolvedValue(completed({ applied_at: '2026-12-09T10:11:00Z' }))
    renderPage()
    expect(await screen.findByRole('link', { name: 'Vào học' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /và vào học/ })).toBeNull()
    expect(screen.getByText('Bạn đã dùng trình độ này cho hồ sơ.')).toBeTruthy()
  })
})
