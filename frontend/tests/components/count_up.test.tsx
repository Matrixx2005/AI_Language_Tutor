// V2 mục 4: số chạy từ 0 đúng một lần, kết thúc ở giá trị thật; giảm chuyển động thì hiện thẳng; rời trang thì hủy.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, render, screen } from '@testing-library/react'
import { resetCountUp, useCountUp } from '../../src/hooks/useCountUp'

function N({ value }: { value: number | null }) { return <p data-testid="n">{useCountUp(value, 'x') ?? '—'}</p> }
const text = () => screen.getByTestId('n').textContent

let frames: Map<number, FrameRequestCallback>
function step(now: number) { const run = [...frames.values()]; frames.clear(); act(() => run.forEach((f) => f(now))) }
beforeEach(() => {
  resetCountUp()
  frames = new Map()
  let id = 0
  vi.spyOn(performance, 'now').mockReturnValue(0)
  vi.stubGlobal('requestAnimationFrame', (f: FrameRequestCallback) => { frames.set(++id, f); return id })
  vi.stubGlobal('cancelAnimationFrame', (i: number) => { frames.delete(i) })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks() })

it('chạy 0 → giá trị thật, chỉ một lần', () => {
  const { rerender, unmount } = render(<N value={null} />)
  expect(text()).toBe('—')
  rerender(<N value={7} />)
  expect(text()).toBe('0')
  step(400)
  expect(Number(text())).toBeGreaterThan(0)
  expect(Number(text())).toBeLessThan(7)
  step(1000)
  expect(text()).toBe('7')
  rerender(<N value={8} />)
  expect(text()).toBe('8')
  unmount()
  render(<N value={8} />)
  expect(text()).toBe('8')
  expect(frames.size).toBe(0)
})

it('rời trang giữa chừng thì hủy khung hình', () => {
  const { unmount } = render(<N value={7} />)
  expect(frames.size).toBe(1)
  unmount()
  expect(frames.size).toBe(0)
})

it('giảm chuyển động hoặc vừa tải lại trang: hiện thẳng giá trị thật', () => {
  vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} }))
  render(<N value={7} />)
  expect(text()).toBe('7')
  cleanup()
  vi.unstubAllGlobals()
  resetCountUp()
  vi.spyOn(performance, 'getEntriesByType').mockReturnValue([{ type: 'reload' }] as never)
  render(<N value={7} />)
  expect(text()).toBe('7')
})
