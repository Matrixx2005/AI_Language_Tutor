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

test('toàn bộ mã nguồn KHÔNG import three/@react-three/*, không WebGL, không tải Google Fonts', () => {
  const rel = (p: string) => p.replace(/\\/g, '/').split('/src/')[1] ?? p
  const badImports = sources.filter((f) => /from ['"](three|@react-three)/.test(f.text))
  assert.deepEqual(badImports.map((f) => rel(f.path)), [])

  const badWebgl = sources.filter((f) => /getContext\(['"]webgl/.test(f.text))
  assert.deepEqual(badWebgl.map((f) => rel(f.path)), [])

  const badFonts = sources.filter((f) => /fonts\.googleapis|fonts\.gstatic/i.test(f.text))
  assert.deepEqual(badFonts.map((f) => rel(f.path)), [])
})

test('KHÔNG lưu token ở localStorage hay sessionStorage trong toàn bộ src (Tuần 8 A4: chỉ cookie HttpOnly)', () => {
  const bad = sources.filter((f) => /alt_access_token|TOKEN_KEY|sessionStorage\.setItem\(|localStorage\.setItem\([^)]*token/i.test(f.text))
  assert.deepEqual(bad.map((f) => f.path), [])
})

test('các trang tính năng gắn data-feature và MascotSlot', () => {
  for (const [page, feature] of [['LearnPage', 'learn'], ['ReviewPage', 'review'], ['DashboardPage', 'progress'], ['ChatPage', 'chat']]) {
    const text = sources.find((f) => f.path.endsWith(`${page}.tsx`))!.text
    assert.ok(text.includes(`data-feature="${feature}"`) && text.includes('<MascotSlot'), page)
  }
})

// ---------- Tuần 8 UI: nhân vật nhẹ ----------

const MASCOT_FILES = sources.filter((f) => {
  const r = f.path.replace(/\\/g, '/').split('/src/')[1] ?? ''
  return /(components\/mascot\/|lib\/mascot\.ts|MascotSlot\.tsx|useMotionGate\.ts)/.test(r)
})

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

test('nút khối xếp: bóng đáy tĩnh, không filter/blur trong CSS dùng chung', () => {
  const css = readFileSync(join(SRC, 'styles', 'tokens.css'), 'utf8')
  assert.doesNotMatch(css, /filter\s*:|backdrop-filter|blur\(/)
  assert.doesNotMatch(css, /transition[^;]*box-shadow/)
  assert.match(css, /\.pill-button \{[^}]*box-shadow: 0 6px 0/)
})

// ---------- Tuần 8 UI: trang đăng nhập / đăng ký ----------

const AUTH_FILES = sources.filter((f) => /(pages\/(Auth|Login|Register|Privacy)Page\.tsx|lib\/auth\.ts)$/.test(f.path.replace(/\\/g, '/')))

test('trang đăng nhập/đăng ký không dùng requestAnimationFrame, không ghi token/mật khẩu vào storage hay console', () => {
  assert.ok(AUTH_FILES.length >= 4)
  const strip = (t: string) => t.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1')
  for (const f of AUTH_FILES) {
    const code = strip(f.text)
    assert.doesNotMatch(code, /requestAnimationFrame/, f.path)
    assert.doesNotMatch(code, /\b(localStorage|sessionStorage)\b/, f.path)
    assert.doesNotMatch(code, /console\.(log|info|debug|warn|error)\s*\(/, f.path)
  }
})

test('vercel.json có CSP chặt (script-src self, frame-ancestors none) và index.html không có inline script', () => {
  const vercel = JSON.parse(readFileSync(join(SRC, '..', 'vercel.json'), 'utf8'))
  const headers = vercel.headers?.[0]?.headers ?? []
  const csp = headers.find((h: { key: string; value: string }) => h.key === 'Content-Security-Policy')?.value ?? ''
  assert.match(csp, /default-src 'self'/)
  assert.match(csp, /script-src 'self'/)
  assert.doesNotMatch(csp, /script-src[^;]*unsafe-inline|unsafe-eval/)
  assert.match(csp, /frame-ancestors 'none'/)
  const html = readFileSync(join(SRC, '..', 'index.html'), 'utf8')
  assert.doesNotMatch(html, /<script(?![^>]*\bsrc=)[^>]*>/i)
})

test('Tuần 11B: không còn nhãn "chưa duyệt" hay "AI soạn" trong toàn bộ frontend/src', () => {
  const strip = (t: string) => t.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1')
  const rel = (p: string) => p.replace(/\\/g, '/').split('/src/')[1] ?? p
  const bad = sources.filter((f) => /chưa duyệt|ai soạn|bản tự động/i.test(strip(f.text)))
  assert.deepEqual(bad.map((f) => rel(f.path)), [])
})

test('Tuần 11B: không còn màu cứng [#hex] trong frontend/src/pages/ và frontend/src/components/', () => {
  const rel = (p: string) => p.replace(/\\/g, '/').split('/src/')[1] ?? p
  const hexBracket = /\[[^\]]*#[0-9a-fA-F]{3,8}[^\]]*\]/
  const bad = sources.filter((f) => {
    const r = rel(f.path)
    if (!r.startsWith('pages/') && !r.startsWith('components/')) return false
    return hexBracket.test(f.text)
  })
  assert.deepEqual(bad.map((f) => rel(f.path)), [])
})
