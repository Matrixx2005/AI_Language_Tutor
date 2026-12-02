import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { QuickLessonCard } from '../../src/components/QuickLessonCard'
import { TopicBlockSvg } from '../../src/components/buddy/TopicBlockSvg'
import { COPY } from '../../src/copy/vi'

describe('Tuần 12 — Giao diện Brick* & copy/vi.ts', () => {
  it('QuickLessonCard hiển thị nội dung tất định, nút bắt đầu và ARIA region', () => {
    const onStart = vi.fn()
    render(
      <QuickLessonCard
        card={{
          lesson_id: 'gram-en-a1-articles-003',
          level: 'A1',
          title: 'Mạo từ a / an / the',
          explanation_vi: 'Dùng an trước âm nguyên âm, dùng a trước phụ âm.',
          examples: [{ en: 'I see an apple.', vi: 'Tôi thấy một quả táo.' }],
          memory_tip_vi: 'Nghe âm đầu của từ đứng ngay sau mạo từ.',
          estimated_minutes: 2,
        }}
        onStartPractice={onStart}
      />,
    )

    expect(screen.getByRole('region', { name: /Thẻ học nhanh: Mạo từ/ })).toBeTruthy()
    expect(screen.getByText('I see an apple.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: COPY.QUICK_CARD_START_PRACTICE }))
    expect(onStart).toHaveBeenCalledTimes(1)
  })

  it('COPY không chứa từ nặng nề hoặc nhãn chưa duyệt / AI soạn', () => {
    const allCopy = Object.values(COPY).join(' ').toLowerCase()
    for (const forbidden of ['sai rồi', 'chưa duyệt', 'ai soạn']) {
      expect(allCopy).not.toContain(forbidden)
    }
    expect(allCopy).not.toMatch(/(?<!\w)(ngu|tệ)(?!\w)/)
  })

  it('TopicBlockSvg vẽ khối đồ chơi SVG với aria-label chuẩn', () => {
    const { container } = render(<TopicBlockSvg topic="animals" label="Động vật" />)
    const svg = container.querySelector('svg')
    expect(svg).not.toBeNull()
    expect(svg?.getAttribute('aria-label')).toBe('Động vật')
  })
})
