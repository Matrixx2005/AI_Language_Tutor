import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BUDDY_PALETTE, Buddy, type BuddyColor, type BuddyKind } from '../../src/components/buddy/Buddy'
import { AnimatedBuddy } from '../../src/components/buddy/AnimatedBuddy'

const KINDS: BuddyKind[] = ['dino', 'turtle', 'bunny']
const COLORS = Object.keys(BUDDY_PALETTE) as BuddyColor[]

describe('Nhân vật Buddy SVG 2D (3 × 6 kiểu) và chuyển động CSS', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('render đủ 3 nhân vật × 6 màu với role="img" và aria-label tiếng Việt', () => {
    render(
      <div>
        {KINDS.map((kind) =>
          COLORS.map((color) => <Buddy key={`${kind}-${color}`} kind={kind} color={color} size={80} />),
        )}
      </div>,
    )
    const imgs = screen.getAllByRole('img')
    expect(imgs).toHaveLength(18)
    for (const img of imgs) {
      expect(img.getAttribute('aria-label')).toContain('Bạn đồng hành')
    }
  })

  it('V2 mục 6: mood chỉ đổi nét miệng; mặc định đúng hình gốc', () => {
    for (const kind of KINDS) {
      const html = (mood?: 'neutral' | 'happy' | 'sad') => {
        const { container, unmount } = render(<Buddy kind={kind} color="cam" mood={mood} />)
        const mouth = container.querySelector('[data-mood]')!
        const d = mouth.getAttribute('d')
        mouth.remove()
        const rest = container.innerHTML
        unmount()
        return { d, rest }
      }
      const base = html(), happy = html('happy'), sad = html('sad')
      expect(base.d).toBe({ dino: 'M180 216 Q200 236 220 216', turtle: 'M184 176 Q200 194 216 176', bunny: 'M182 214 Q200 236 218 214' }[kind])
      expect(new Set([base.d, happy.d, sad.d]).size).toBe(3)
      expect(happy.rest).toBe(base.rest)
      expect(sad.rest).toBe(base.rest)
    }
  })

  it('AnimatedBuddy tắt chuyển động khi prefers-reduced-motion: reduce bật', () => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: query.includes('prefers-reduced-motion'),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    }))
    const { container } = render(<AnimatedBuddy kind="dino" color="cam" size={120} />)
    const wrapper = container.firstElementChild as HTMLElement
    expect(wrapper.getAttribute('data-buddy-animated')).toBe('false')
    expect(wrapper.className).toContain('buddy-paused')
  })

  it('AnimatedBuddy bật chuyển động thở CSS khi không bật giảm chuyển động', () => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: false,
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    }))
    const { container } = render(<AnimatedBuddy kind="turtle" color="xanh_la" size={120} />)
    const wrapper = container.firstElementChild as HTMLElement
    expect(wrapper.getAttribute('data-buddy-animated')).toBe('true')
    expect(wrapper.className).toContain('buddy-animated')
  })
})
