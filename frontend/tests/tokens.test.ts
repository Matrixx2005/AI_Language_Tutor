// A0: tương phản của MỌI cặp token chữ/nền (WCAG AA) + tokens.css khớp tokens.ts.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { checkPairs, contrastRatio, MIN_LARGE, MIN_NORMAL } from '../src/lib/contrast.ts'
import { BASE, CONTRAST_PAIRS, FEATURES, MASCOT, STATUS } from '../src/styles/tokens.ts'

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
