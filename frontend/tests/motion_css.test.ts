// Bản gộp mục 9: hiệu ứng mới chỉ dùng transform/opacity, tắt khi giảm chuyển động, dừng khi ẩn tab.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8')

test('keyframes mới chỉ đổi transform/opacity', () => {
  for (const name of ['light-sweep', 'twinkle', 'grow-y', 'grow-x', 'rise-in', 'flip-in']) {
    const start = css.indexOf(`@keyframes ${name} `)
    assert.ok(start >= 0, name)
    const props = [...css.slice(start, css.indexOf('\n', start)).matchAll(/([a-z-]+):/g)].map((m) => m[1])
    assert.deepEqual(props.filter((p) => p !== 'transform' && p !== 'opacity'), [], name)
  }
})

test('giảm chuyển động tắt cả phần tử lẫn ::before/::after; tab ẩn thì tạm dừng', () => {
  assert.match(css, /prefers-reduced-motion: reduce\) \{\s*\*, \*::before, \*::after \{[^}]*animation: none !important/)
  assert.match(css, /:root\[data-reduced-motion="1"\] \*::after \{\s*[^}]*animation: none !important/)
  assert.match(css, /:root\[data-tab-hidden="1"\] \*::after \{ animation-play-state: paused !important/)
})
