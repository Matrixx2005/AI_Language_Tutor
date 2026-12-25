// A0: tương phản của MỌI cặp token chữ/nền (WCAG AA) + tokens.css khớp tokens.ts.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { checkPairs, contrastRatio, MIN_LARGE, MIN_NORMAL } from '../src/lib/contrast.ts'
import { BASE, CONTRAST_PAIRS, FEATURES, MASCOT, STATUS, DARK, DARK_CONTRAST_PAIRS, INK_ON_BRICK, REVIEW_BLUE } from '../src/styles/tokens.ts'

test('công thức tương phản đúng với giá trị chuẩn WCAG', () => {
  assert.equal(Math.round(contrastRatio('#000000', '#ffffff') * 100) / 100, 21)
  assert.equal(contrastRatio('#777777', '#777777'), 1)
  assert.ok(Math.abs(contrastRatio('#767676', '#ffffff') - 4.54) < 0.01) // xám nhạt nhất đạt AA trên nền trắng
  assert.equal(MIN_NORMAL, 4.5)
  assert.equal(MIN_LARGE, 3)
  assert.throws(() => contrastRatio('red', '#fff'))
})

test('mọi cặp chữ/nền của token đạt ≥ 4,5:1 (chữ lớn ≥ 3:1)', () => {
  const results = checkPairs(CONTRAST_PAIRS)
  const failed = results.filter((r) => !r.ok).map((r) => `${r.name} ${r.ratio}`)
  assert.deepEqual(failed, [])
  assert.ok(results.length >= 30)
  // Bẫy hay gặp: chữ trắng trên nền nhạt/cam nhạt phải bị bắt.
  assert.equal(checkPairs([{ name: 'trắng/cam nhạt', fg: '#ffffff', bg: FEATURES.learn.soft }])[0].ok, false)
})

test('tokens.css khai báo đúng giá trị của tokens.ts', () => {
  const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8').toLowerCase()
  const expect = (name: string, value: string) => assert.ok(css.includes(`--${name}: ${value.toLowerCase()};`), `thiếu --${name}: ${value}`)
  for (const [f, p] of Object.entries(FEATURES)) for (const [k, v] of Object.entries(p)) expect(`${f}-${k}`, v)
  for (const [s, c] of Object.entries(STATUS)) for (const [k, v] of Object.entries(c)) expect(`${s}-${k}`, v)
  for (const [k, v] of Object.entries(MASCOT)) expect(`mascot-${k.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)}`, v)
  for (const [k, v] of Object.entries(BASE)) expect(`base-${k.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)}`, v)
})

// Bản gộp mục 2: một nền chung --app-bg; chữ đặt thẳng trên chỗ đậm nhất của mảng màu + chấm vẫn đạt AA.
test('nền chung: chữ trên chỗ đậm nhất của --app-bg đạt >= 4,5:1 ở cả hai chế độ', () => {
  const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8')
  const blocks = [...css.matchAll(/--app-bg:([^;]*);/g)].map((m) => m[1])
  assert.equal(blocks.length, 2)
  const over = (base: string, [r, g, b, a]: number[]) => '#' + [r, g, b]
    .map((c, i) => Math.round(c * a + parseInt(base.slice(1 + i * 2, 3 + i * 2), 16) * (1 - a)).toString(16).padStart(2, '0')).join('')
  for (const [block, base, features] of [[blocks[0], BASE, FEATURES], [blocks[1], DARK.base, DARK.features]] as const) {
    const colors = [...block.matchAll(/rgba\(([^)]*)\)/g)].map((m) => m[1].split(',').map(Number))
    assert.equal(colors.length, 4)
    const [dot, ...blobs] = colors
    for (const blob of blobs) {
      const bg = over(over(base.page, blob), dot)
      for (const fg of [base.text, base.muted, features.review.accent, ...Object.values(features).map((f) => f.strong)]) {
        assert.ok(contrastRatio(fg, bg) >= MIN_NORMAL, `${fg} trên ${bg}: ${contrastRatio(fg, bg).toFixed(2)}`)
      }
    }
  }
})

test('nền chung chỉ vẽ một lần (body::before), khung trang không đặt nền riêng', () => {
  const read = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8')
  const uses = ['styles.css', 'styles/tokens.css'].flatMap((p) => [...read(p).matchAll(/var\(--app-bg\)/g)])
  assert.equal(uses.length, 1)
  assert.doesNotMatch(read('components/AppLayout.tsx'), /min-h-screen bg-/)
})

// Tối ưu giao diện mục 7 (sau đăng ký): chế độ tối — cùng tên biến, khớp DARK, mọi cặp chữ/nền >= 4,5:1.
test('chế độ tối: mọi cặp chữ/nền đạt >= 4,5:1 (chữ lớn >= 3:1), cùng số cặp với chế độ sáng', () => {
  const failed = checkPairs(DARK_CONTRAST_PAIRS).filter((r) => !r.ok).map((r) => `${r.name} ${r.ratio}`)
  assert.deepEqual(failed, [])
  assert.equal(DARK_CONTRAST_PAIRS.length, CONTRAST_PAIRS.length)
})

test('chế độ tối: tokens.css có khối :root[data-theme="dark"] khai báo đúng giá trị DARK; chữ trên gạch sáng luôn tối', () => {
  const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8').toLowerCase()
  const block = css.match(/:root\[data-theme="dark"\] \{([^}]*)\}/)?.[1] ?? ''
  const kebab = (k: string) => k.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)
  const want: [string, string][] = [
    ...Object.entries(DARK.base).map(([k, v]) => [`base-${kebab(k)}`, v] as [string, string]),
    ...Object.entries(DARK.features).flatMap(([f, p]) => Object.entries(p).map(([k, v]) => [`${f}-${k}`, v] as [string, string])),
    ...Object.entries(DARK.status).flatMap(([s, p]) => Object.entries(p).map(([k, v]) => [`${s}-${k}`, v] as [string, string])),
    ...Object.entries(DARK.brick).map(([k, v]) => [`brick-${kebab(k)}`, v] as [string, string]),
  ]
  for (const [name, value] of want) assert.ok(block.includes(`--${name}: ${value.toLowerCase()};`), `khối tối thiếu --${name}: ${value}`)
  assert.ok(css.includes(`--ink-on-brick: ${INK_ON_BRICK.toLowerCase()};`))
  assert.doesNotMatch(block, /--ink-on-brick/)  // không đổi theo chế độ
})

test('ô nhập: chữ đọc được trên nền ô ở cả hai chế độ; không còn nền trắng cứng', () => {
  const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8')
  const [light, dark] = [...css.matchAll(/--field-bg: (#[0-9a-f]{6});/g)].map((m) => m[1])
  for (const [bg, text] of [[light, BASE.text], [dark, DARK.base.text]]) assert.ok(contrastRatio(text, bg) >= 7, bg)
  for (const f of ['../src/styles.css', '../src/styles/tokens.css']) assert.doesNotMatch(readFileSync(new URL(f, import.meta.url), 'utf8'), /background: #fffdf8/)
})

test('xanh dương Ôn tập: khớp tokens.css và chữ đạt >= 4,5:1 ở cả hai chế độ', () => {
  const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8')
  const { blue, dark, soft, softDark } = REVIEW_BLUE
  for (const line of [`--review-blue: ${blue};`, `--review-blue-dark: ${dark};`, `--review-blue-soft: ${soft};`, `--review-blue-soft: ${softDark};`]) assert.ok(css.includes(line), line)
  for (const [fg, bg] of [['#ffffff', blue], ['#ffffff', dark], [dark, '#ffffff'], [BASE.text, soft], [BASE.muted, soft], [DARK.base.text, softDark], [DARK.base.muted, softDark]]) {
    assert.ok(contrastRatio(fg, bg) >= MIN_NORMAL, `${fg} trên ${bg}`)
  }
})
