import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api } from '../../src/api/client'
import { PlacementPage } from '../../src/pages/PlacementPage'
import type { PlacementAttempt } from '../../src/types'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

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

describe('Tuần 13 Lượt 4 (G3) — PlacementPage chặn nộp thiếu câu', () => {
  it('khóa nút nộp khi chưa đủ 30 câu, hiện "Còn N câu chưa trả lời", đưa focus tới câu đầu tiên còn thiếu và không chứa chữ "sai"', async () => {
    window.scrollTo = vi.fn()
    vi.spyOn(api, 'listPlacementAttempts').mockResolvedValue([])
    vi.spyOn(api, 'startPlacement').mockResolvedValue(make30Attempt())
    const submitSpy = vi.spyOn(api, 'submitPlacement').mockResolvedValue({
      ...make30Attempt(),
      status: 'completed',
      completed_at: '2026-12-09T10:10:00Z',
      result: {
        score: 24,
        max_score: 30,
        percent: 80,
        suggested_level_code: 'B1',
        suggested_level_name_vi: 'Trung cấp',
        applied_at: null,
        disclaimer: 'Kết quả chỉ là đề xuất.',
        groups: [],
        weak_groups: [],
        missed_topics: [],
        review: [],
      },
    })

    const { container } = render(
      <MemoryRouter>
        <PlacementPage />
      </MemoryRouter>,
    )

    fireEvent.click(await screen.findByRole('button', { name: 'Bắt đầu' }))
    const submitBtn = (await screen.findByTestId('placement-submit-btn')) as HTMLButtonElement
    expect(submitBtn.disabled).toBe(true)
    expect(screen.getByTestId('placement-unanswered-status').textContent).toBe('Còn 30 câu chưa trả lời')
    expect(container.textContent?.toLowerCase()).not.toMatch(/(?<![\p{L}\p{N}_])sai(?![\p{L}\p{N}_])/u)

    // Trả lời 28 câu (bỏ trống câu 5 và câu 19)
    for (let i = 1; i <= 30; i += 1) {
      if (i === 5 || i === 19) continue
      const radio = container.querySelector<HTMLInputElement>(`input[type="radio"][data-question-id="q-${i}"][value="goes"]`)!
      fireEvent.click(radio)
    }

    expect(submitBtn.disabled).toBe(true)
    expect(screen.getByTestId('placement-unanswered-status').textContent).toBe('Còn 2 câu chưa trả lời')

    // Bấm nút hỗ trợ bàn phím → đưa focus tới đúng câu đầu tiên còn thiếu (q-5)
    const focusBtn = screen.getByTestId('placement-focus-missing')
    fireEvent.click(focusBtn)
    expect((document.activeElement as HTMLElement | null)?.getAttribute('data-question-id')).toBe('q-5')
    expect(submitSpy).not.toHaveBeenCalled()

    // Trả lời nốt câu 5 → câu thiếu đầu tiên chuyển sang q-19, nút nộp vẫn khóa
    fireEvent.click(container.querySelector<HTMLInputElement>('input[type="radio"][data-question-id="q-5"][value="goes"]')!)
    expect(submitBtn.disabled).toBe(true)
    expect(screen.getByTestId('placement-unanswered-status').textContent).toBe('Còn 1 câu chưa trả lời')
    fireEvent.click(screen.getByTestId('placement-focus-missing'))
    expect((document.activeElement as HTMLElement | null)?.getAttribute('data-question-id')).toBe('q-19')

    // Trả lời đủ 30/30 câu → nút nộp mở, gửi đủ 30 câu
    fireEvent.click(container.querySelector<HTMLInputElement>('input[type="radio"][data-question-id="q-19"][value="goes"]')!)
    expect(submitBtn.disabled).toBe(false)
    expect(screen.queryByTestId('placement-unanswered-status')).toBeNull()
    fireEvent.click(submitBtn)
    expect(submitSpy).toHaveBeenCalledTimes(1)
    expect(Object.keys(submitSpy.mock.calls[0][1])).toHaveLength(30)
  })
})
