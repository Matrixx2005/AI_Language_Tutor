import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import {
  BrickBadge,
  BrickButton,
  BrickCard,
  BrickInput,
  DemoNotice,
  ProgressBar,
  SpeechBubble,
} from '../../src/components/ui'

describe('Thư viện UI Khối xếp đồ chơi (Tuần 11)', () => {
  it('BrickButton hỗ trợ đủ 6 biến thể, thuộc tính ARIA và bấm chuột/phím', () => {
    const onClick = vi.fn()
    const variants = ['green', 'blue', 'orange', 'yellow', 'red', 'soft'] as const
    render(
      <div>
        {variants.map((v) => (
          <BrickButton key={v} variant={v} aria-pressed={v === 'green'} onClick={onClick}>
            Nút {v}
          </BrickButton>
        ))}
      </div>,
    )
    const greenBtn = screen.getByRole('button', { name: 'Nút green' })
    expect(greenBtn.getAttribute('aria-pressed')).toBe('true')
    expect(greenBtn.className).toContain('brick-btn--green')
    fireEvent.click(greenBtn)
    fireEvent.keyDown(greenBtn, { key: 'Enter' })
    fireEvent.keyUp(greenBtn, { key: ' ' })
    expect(onClick).toHaveBeenCalledTimes(1)
  })

  it('BrickCard hiển thị thanh núm (.studs) khi bật studs và ẩn khi tắt', () => {
    const { container, rerender } = render(<BrickCard studs>Nội dung thẻ</BrickCard>)
    expect(container.querySelector('.studs')).not.toBeNull()
    expect(screen.getByText('Nội dung thẻ')).toBeTruthy()
    rerender(<BrickCard studs={false}>Không núm</BrickCard>)
    expect(container.querySelector('.studs')).toBeNull()
  })

  it('BrickInput luôn hiển thị nhãn gắn với input và báo lỗi qua aria-invalid', () => {
    render(<BrickInput label="Tên bạn nhỏ" error="Tên quá ngắn" />)
    const input = screen.getByLabelText('Tên bạn nhỏ')
    expect(input.getAttribute('aria-invalid')).toBe('true')
    expect(screen.getByRole('alert').textContent).toContain('Tên quá ngắn')
  })

  it('BrickBadge, ProgressBar, SpeechBubble, DemoNotice render đúng vai trò ARIA', () => {
    render(
      <div>
        <BrickBadge variant="yellow">Chuỗi 5 ngày</BrickBadge>
        <ProgressBar value={3} max={4} label="Tiến độ hôm nay" />
        <SpeechBubble live>Chào bạn nhỏ!</SpeechBubble>
        <DemoNotice />
      </div>,
    )
    expect(screen.getByText('Chuỗi 5 ngày')).toBeTruthy()
    const bar = screen.getByRole('progressbar', { name: 'Tiến độ hôm nay' })
    expect(bar.getAttribute('aria-valuenow')).toBe('3')
    expect(bar.getAttribute('aria-valuemax')).toBe('4')
    expect(screen.getByText('Chào bạn nhỏ!').getAttribute('aria-live')).toBe('polite')
    expect(screen.getByRole('note').textContent).toContain('Bản demo')
  })
})
