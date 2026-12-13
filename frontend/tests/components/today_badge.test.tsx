// Quy tắc huy hiệu Bài hôm nay: nút "Hoàn thành" chỉ hiện khi đã xong đủ BƯỚC TRONG KẾ HOẠCH (API giả, không mạng).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api } from '../../src/api/client'
import { TodayCard } from '../../src/components/TodayCard'
import type { DailyPlan } from '../../src/types'

function plan(over: Partial<DailyPlan>): DailyPlan {
  return {
    plan_date: '2026-12-13', completed_today: false, actual_actions_today: 0, estimated_minutes: 6,
    min_steps_to_complete: 2, completed_steps: 0, total_steps: 2,
    steps: [
      { step_id: 'exercise:a', kind: 'exercise', ref_id: 'a', title: 'Bài A', estimated_minutes: 3, target_path: '/learn?exercise=a', completed: false },
      { step_id: 'exercise:b', kind: 'exercise', ref_id: 'b', title: 'Bài B', estimated_minutes: 3, target_path: '/learn?exercise=b', completed: false },
    ],
    ...over,
  }
}

async function show(p: DailyPlan) {
  vi.spyOn(api, 'todayPlan').mockResolvedValue(p)
  render(<MemoryRouter><TodayCard /></MemoryRouter>)
  await screen.findByText('Bài A')
}

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('TodayCard – quy tắc huy hiệu', () => {
  it('nhiều hoạt động ngoài kế hoạch vẫn chưa cho hoàn thành', async () => {
    await show(plan({ actual_actions_today: 9, completed_steps: 1 }))
    expect(screen.queryByRole('button', { name: 'Hoàn thành Bài hôm nay' })).toBeNull()
    expect(screen.getByText('Học tiếp')).toBeTruthy()
  })

  it('xong đủ bước trong kế hoạch thì hiện nút hoàn thành', async () => {
    await show(plan({ completed_steps: 2, steps: plan({}).steps.map((s) => ({ ...s, completed: true })) }))
    expect(screen.getByRole('button', { name: 'Hoàn thành Bài hôm nay' })).toBeTruthy()
  })
})

describe('VocabDeck – hết thẻ vì đủ hạn mức hôm nay', () => {
  it('báo "đã học đủ" thay vì "đang được chuẩn bị"', async () => {
    const { VocabDeck } = await import('../../src/components/VocabDeck')
    vi.spyOn(api, 'vocabDue').mockResolvedValue([])
    vi.spyOn(api, 'vocabNew').mockResolvedValue([])
    vi.spyOn(api, 'vocabSummary').mockResolvedValue({ total_started: 5, mastered: 0, due_today: 0, daily_new_limit: 5, new_today: 5 })
    render(<VocabDeck />)
    expect(await screen.findByText(/đã học đủ 5 từ mới/)).toBeTruthy()
    expect(screen.queryByText(/đang được chuẩn bị/)).toBeNull()
  })

  it('chưa có nội dung hiển thị thì vẫn báo "đang được chuẩn bị"', async () => {
    const { VocabDeck } = await import('../../src/components/VocabDeck')
    vi.spyOn(api, 'vocabDue').mockResolvedValue([])
    vi.spyOn(api, 'vocabNew').mockResolvedValue([])
    vi.spyOn(api, 'vocabSummary').mockResolvedValue({ total_started: 0, mastered: 0, due_today: 0, daily_new_limit: 5, new_today: 0 })
    render(<VocabDeck />)
    expect(await screen.findByText(/đang được chuẩn bị/)).toBeTruthy()
  })
})
