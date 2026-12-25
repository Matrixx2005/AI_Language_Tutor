// Bản gộp mục 9: hiệu ứng mới chỉ dùng transform/opacity, tắt khi giảm chuyển động, dừng khi ẩn tab.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8')

test('keyframes mới chỉ đổi transform/opacity', () => {
  for (const name of ['light-sweep', 'twinkle', 'grow-y', 'grow-x', 'rise-in']) {
    const start = css.indexOf(`@keyframes ${name} `)
    assert.ok(start >= 0, name)
    const props = [...css.slice(start, css.indexOf('\n', start)).matchAll(/([a-z-]+):/g)].map((m) => m[1])
    assert.deepEqual(props.filter((p) => p !== 'transform' && p !== 'opacity'), [], name)
  }
})

test('thẻ lật 3D: chỉ chuyển transform, giấu mặt sau, tắt khi giảm chuyển động', () => {
  assert.match(css, /\.flip-inner \{[^}]*transform-style: preserve-3d; transition: transform 600ms [^;,]*\([^)]*\); \}/)
  assert.match(css, /\.flip-inner\.is-flipped \{ transform: rotateY\(180deg\); \}/)
  assert.match(css, /\n {2}[^}]*[^-]backface-visibility: hidden/)
  assert.match(css, /@media \(prefers-reduced-motion: reduce\) \{ \.flip-inner \{ transition: none; \} \}/)
  assert.match(css, /:root\[data-reduced-motion="1"\] \.flip-inner \{ transition: none; \}/)
})

test('giảm chuyển động tắt cả phần tử lẫn ::before/::after; tab ẩn thì tạm dừng', () => {
  assert.match(css, /prefers-reduced-motion: reduce\) \{\s*\*, \*::before, \*::after \{[^}]*animation: none !important/)
  assert.match(css, /:root\[data-reduced-motion="1"\] \*::after \{\s*[^}]*animation: none !important/)
  assert.match(css, /:root\[data-tab-hidden="1"\] \*::after \{ animation-play-state: paused !important/)
})

test('V2 mục 11: vệt sáng ~4,5s, trẻ em dịu hơn, nhấn nảy chỉ dùng transform và tắt được', () => {
  assert.match(css, /animation: light-sweep 4\.5s/)
  assert.match(css, /:root\[data-age="child"\] \.twinkles \{ display: none; \}/)
  assert.match(css, /:root\[data-age="child"\] :is\([^)]*\)::after \{ animation-duration: 9s; \}/)
  assert.match(css, /transition: transform 280ms cubic-bezier\(\.34, 1\.56, \.64, 1\)/)
  assert.match(css, /:active:not\(:disabled\) \{\n {2}transform: translateY\(3px\) scale\(\.97\);/)
  assert.match(css, /:root\[data-reduced-motion="1"\] :is\(button, a\):active:not\(:disabled\) \{ transform: none !important; \}/)
})
