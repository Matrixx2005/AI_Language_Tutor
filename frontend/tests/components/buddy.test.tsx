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
