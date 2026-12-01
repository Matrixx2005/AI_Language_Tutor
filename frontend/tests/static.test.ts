// A6: kiểm tra tĩnh toàn bộ mã giao diện — không chèn HTML thô, không WebGL/three, không lưu token ngoài cơ chế sẵn có.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const SRC = fileURLToPath(new URL('../src', import.meta.url))

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    return statSync(path).isDirectory() ? files(path) : /\.(tsx?|css)$/.test(name) ? [path] : []
  })
}

const sources = files(SRC).map((path) => ({ path, text: readFileSync(path, 'utf8') }))

test('không có dangerouslySetInnerHTML / innerHTML / eval trong src (mọi nội dung API hiển thị dạng chữ)', () => {
  const bad = sources.filter((f) => /dangerouslySetInnerHTML|\.innerHTML\s*=|outerHTML|insertAdjacentHTML|\beval\(|new Function\(/.test(f.text))
  assert.deepEqual(bad.map((f) => f.path), [])
})

test('không dùng three/WebGL ở tuần này', () => {
  const bad = sources.filter((f) => /from ['"](three|@react-three)|getContext\(['"]webgl/.test(f.text))
  assert.deepEqual(bad.map((f) => f.path), [])
})

test('token chỉ được đọc/ghi trong api/client.ts (sessionStorage), không ở localStorage', () => {
  const touching = sources.filter((f) => /alt_access_token|TOKEN_KEY/.test(f.text)).map((f) => f.path.replace(/\\/g, '/').split('/src/')[1])
  assert.deepEqual(touching, ['api/client.ts'])
  assert.equal(sources.some((f) => /localStorage\.setItem\([^)]*token/i.test(f.text)), false)
})

test('các trang tính năng gắn data-feature và MascotSlot', () => {
  for (const [page, feature] of [['LearnPage', 'learn'], ['ReviewPage', 'review'], ['DashboardPage', 'progress'], ['ChatPage', 'chat']]) {
    const text = sources.find((f) => f.path.endsWith(`${page}.tsx`))!.text
    assert.ok(text.includes(`data-feature="${feature}"`) && text.includes('<MascotSlot'), page)
  }
})

// ---------- Tuần 8 UI: nhân vật nhẹ ----------

const MASCOT_FILES = sources.filter((f) => /mascot|useMotionGate/i.test(f.path.replace(/\\/g, '/').split('/src/')[1] ?? ''))

test('mã nhân vật không dùng requestAnimationFrame, WebGL hay canvas', () => {
  assert.ok(MASCOT_FILES.length >= 5)
  const code = (t: string) => t.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1') // bỏ chú thích
  const bad = MASCOT_FILES.filter((f) => /requestAnimationFrame|getContext\(|WebGL|<canvas/.test(code(f.text)))
  assert.deepEqual(bad.map((f) => f.path), [])
})

test('CSS nhân vật chỉ animate transform/opacity; will-change ≤ 3 nhóm và chỉ là transform', () => {
  const css = readFileSync(join(SRC, 'components', 'mascot', 'mascot.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  const keyframes = [...css.matchAll(/@keyframes\s+[\w-]+\s*\{([\s\S]*?\})\s*\}/g)].map((m) => m[1])
  assert.ok(keyframes.length >= 5)
  for (const body of keyframes) {
    const props = [...body.matchAll(/([a-z-]+)\s*:/g)].map((m) => m[1])
    assert.deepEqual([...new Set(props)].filter((p) => !['transform', 'opacity'].includes(p)), [], body)
  }
  for (const m of css.matchAll(/transition(?:-property)?\s*:\s*([^;]+);/g)) {
    assert.match(m[1].trim(), /^(transform|opacity)\b/)
  }
  const willChange = [...css.matchAll(/will-change\s*:\s*([^;]+);/g)].map((m) => m[1].trim())
  assert.ok(willChange.every((v) => v === 'transform'))
  const groups = (css.match(/\.mascot\.is-animated ([^{]+)\{\s*will-change/)?.[1] ?? '').split(',').length
  assert.ok(groups <= 3, `will-change trên ${groups} nhóm`)
  assert.match(css, /prefers-reduced-motion: reduce/)
  // Thời lượng phản ứng 400–700 ms; lặp duy nhất là thở.
  const durations = [...css.matchAll(/animation:\s*[\w-]+\s+(\d+)ms/g)].map((m) => Number(m[1]))
  assert.ok(durations.every((d) => d >= 400 && d <= 700), String(durations))
  assert.equal((css.match(/infinite/g) ?? []).length, 1)
})

test('nút viên thuốc: bóng đáy tĩnh, không filter/blur trong CSS dùng chung', () => {
  const css = readFileSync(join(SRC, 'styles', 'tokens.css'), 'utf8')
  assert.doesNotMatch(css, /filter\s*:|backdrop-filter|blur\(/)
  assert.doesNotMatch(css, /transition[^;]*box-shadow/)
  assert.match(css, /\.pill-button \{[^}]*box-shadow: 0 4px 0/)
})
