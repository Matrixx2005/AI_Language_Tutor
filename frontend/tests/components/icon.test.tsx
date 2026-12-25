// Bản gộp mục 3: icon trang trí ẩn với trình đọc màn hình, icon đứng một mình có tên; ô icon có nền theo tông.
import { afterEach, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { Icon, ICON_PATHS, IconTile, type IconName } from '../../src/components/Icon'

afterEach(() => cleanup())

it('mọi icon vẽ bằng currentColor, nét 2px, mặc định aria-hidden', () => {
  const { container } = render(<>{(Object.keys(ICON_PATHS) as IconName[]).map((n) => <Icon key={n} name={n} />)}</>)
  const svgs = [...container.querySelectorAll('svg')]
  expect(svgs.length).toBeGreaterThanOrEqual(14)
  for (const s of svgs) {
    expect(s.getAttribute('aria-hidden')).toBe('true')
    expect(s.getAttribute('stroke')).toBe('currentColor')
    expect(s.getAttribute('stroke-width')).toBe('2')
  }
})

it('icon có label thì có tên; IconTile là trang trí', () => {
  render(<><Icon name="mic" label="Ghi âm" /><IconTile name="book" tone="green" /></>)
  expect(screen.getByRole('img', { name: 'Ghi âm' })).toBeTruthy()
  expect(document.querySelector('.icon-tile--green')?.getAttribute('aria-hidden')).toBe('true')
})
