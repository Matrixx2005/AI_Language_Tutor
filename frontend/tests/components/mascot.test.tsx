// Tuần 8 UI: Rùa Bảo — bật/tắt chuyển động lặp theo hệ điều hành, tab ẩn, khung nhìn, cờ người dùng, máy yếu; phản ứng 1 lần;
// chớp mắt bằng setTimeout; error boundary; kích thước SVG; ẩn nhân vật.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, render, screen } from '@testing-library/react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MascotFigure } from '../../src/components/mascot/MascotFigure'
import { MascotBoundary, MascotSprite } from '../../src/components/mascot/MascotSprite'
import { MascotSlot } from '../../src/components/MascotSlot'
import { blinkScheduler, directMascot, type Expression } from '../../src/lib/mascot'
import { writeFlag } from '../../src/lib/prefs'

let reduced = false
let ioCallback: ((entries: { isIntersecting: boolean }[]) => void) | null = null

beforeEach(() => {
  reduced = false
  localStorage.clear()
  window.matchMedia = ((q: string) => ({ matches: /reduce/.test(q) && reduced, media: q, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia
  ;(globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class {
    constructor(cb: (entries: { isIntersecting: boolean }[]) => void) { ioCallback = cb }
    observe() {}
    disconnect() {}
  }
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => false })
  Object.defineProperty(navigator, 'hardwareConcurrency', { configurable: true, get: () => 8 })
})
afterEach(() => { cleanup(); vi.useRealTimers() })

const IDLE = directMascot('idle')
const loop = () => screen.getByTestId('mascot').getAttribute('data-loop')

describe('MascotSprite — chuyển động lặp', () => {
  it('bình thường: thở (is-looping) và will-change chỉ khi được chuyển động', () => {
    render(<MascotSprite state={IDLE} />)
    expect(loop()).toBe('on')
    expect(screen.getByTestId('mascot').className).toContain('is-looping')
  })

  it('prefers-reduced-motion → hình tĩnh, không lớp animation nào', () => {
    reduced = true
    render(<MascotSprite state={IDLE} reactKey={1} />)
    expect(loop()).toBe('off')
    expect(screen.getByTestId('mascot').className.trim()).toBe('mascot')
  })

  it('tab ẩn → dừng; quay lại → chạy tiếp', () => {
    render(<MascotSprite state={IDLE} />)
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true })
    act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    expect(loop()).toBe('off')
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false })
    act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    expect(loop()).toBe('on')
  })

  it('ra ngoài khung nhìn (IntersectionObserver) → dừng', () => {
    render(<MascotSprite state={IDLE} />)
    act(() => ioCallback!([{ isIntersecting: false }]))
    expect(loop()).toBe('off')
  })

  it('người dùng bật "Giảm chuyển động" (nhớ lựa chọn) → dừng ngay', () => {
    render(<MascotSprite state={IDLE} />)
    act(() => writeFlag('reducedMotion', true))
    expect(loop()).toBe('off')
    expect(localStorage.getItem('alt_pref_reduced_motion')).toBe('1')
  })

  it('máy yếu (≤ 2 nhân) → dừng', () => {
    Object.defineProperty(navigator, 'hardwareConcurrency', { configurable: true, get: () => 2 })
    render(<MascotSprite state={IDLE} />)
    expect(loop()).toBe('off')
  })
})

describe('MascotSprite — phản ứng và chớp mắt', () => {
  it('phản ứng chạy đúng 1 lần ≤ 700 ms rồi về nghỉ; đổi biểu cảm tức thì', () => {
    vi.useFakeTimers()
    render(<MascotSprite state={directMascot('answer_correct')} reactKey={1} />)
    const el = screen.getByTestId('mascot')
    expect(el.getAttribute('data-expression')).toBe('happy')
    expect(el.className).toContain('react-hop')
    act(() => { vi.advanceTimersByTime(700) })
    expect(el.className).not.toContain('react-hop')
  })

  it('chớp mắt bằng setTimeout trong 3–6 s, mỗi lần 400 ms; tắt chuyển động thì không chớp', () => {
    vi.useFakeTimers()
    const first = blinkScheduler(42)() // cùng hạt giống → biết trước thời điểm chớp
    expect(first).toBeGreaterThanOrEqual(3000)
    expect(first).toBeLessThanOrEqual(6000)
    render(<MascotSprite state={IDLE} seed={42} />)
    const el = screen.getByTestId('mascot')
    act(() => { vi.advanceTimersByTime(first - 1) })
    expect(el.className).not.toContain('is-blinking')
    act(() => { vi.advanceTimersByTime(1) })
    expect(el.className).toContain('is-blinking')
    act(() => { vi.advanceTimersByTime(400) })
    expect(el.className).not.toContain('is-blinking')
    cleanup()
    reduced = true
    render(<MascotSprite state={IDLE} seed={42} />)
    act(() => { vi.advanceTimersByTime(20_000) })
    expect(screen.getByTestId('mascot').className).not.toContain('is-blinking')
  })
})

describe('An toàn và kích thước', () => {
  it('lỗi trong nhân vật không làm hỏng trang (error boundary)', () => {
    const Boom = () => { throw new Error('mascot hỏng') }
    vi.spyOn(console, 'error').mockImplementation(() => {})
    render(<div><MascotBoundary fallback={<span>dự phòng</span>}><Boom /></MascotBoundary><p>nội dung trang</p></div>)
    expect(screen.getByText('nội dung trang')).toBeTruthy()
    expect(screen.getByText('dự phòng')).toBeTruthy()
  })

  it('SVG của mỗi biểu cảm < 6 KB và có đủ nhóm thân/đầu/mắt', () => {
    for (const e of ['idle', 'happy', 'think', 'oops', 'sleepy', 'cover_eyes'] as Expression[]) {
      const html = renderToStaticMarkup(<MascotFigure expression={e} />)
      expect(new TextEncoder().encode(html).length).toBeLessThan(6144)
      for (const g of ['m-root', 'm-body', 'm-head', 'm-eyes']) expect(html).toContain(`class="${g}"`)
    }
  })

  it('MascotSlot: "Ẩn nhân vật" → chỉ biểu tượng tĩnh; có nhân vật thì có bong bóng thoại', () => {
    render(<MascotSlot feature="learn" character state={directMascot('review_due', { dueCount: 2 })} showBubble />)
    expect(screen.getByTestId('mascot')).toBeTruthy()
    expect(screen.getByText('Có 2 bài cần ôn hôm nay.')).toBeTruthy()
    act(() => writeFlag('hideMascot', true))
    expect(screen.queryByTestId('mascot')).toBeNull()
  })
})
