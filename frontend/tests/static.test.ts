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

// ---------- Tuần 11/11B: nhân vật Buddy SVG 2D nhẹ ----------

const BUDDY_FILES = sources.filter((f) => {
  const r = f.path.replace(/\\/g, '/').split('/src/')[1] ?? ''
  return /(components\/buddy\/|lib\/buddy\.ts|lib\/motion\.ts|MascotSlot\.tsx)/.test(r)
})

test('mã nhân vật Buddy không dùng requestAnimationFrame, WebGL hay canvas', () => {
  assert.ok(BUDDY_FILES.length >= 4)
  const code = (t: string) => t.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1')
  const bad = BUDDY_FILES.filter((f) => /requestAnimationFrame|getContext\(|WebGL|<canvas/.test(code(f.text)))
  assert.deepEqual(bad.map((f) => f.path), [])
})

test('CSS nhân vật Buddy chỉ có 1 vòng lặp thở bằng transform và tôn trọng prefers-reduced-motion', () => {
  const css = readFileSync(join(SRC, 'styles', 'tokens.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  assert.match(css, /@keyframes\s+buddy-breathe\s*\{[\s\S]*transform:\s*scale/)
  assert.match(css, /prefers-reduced-motion:\s*reduce/)
  assert.equal((css.match(/buddy-breathe\s+3\.4s\s+ease-in-out\s+infinite/g) ?? []).length, 1)
})

test('nút khối xếp: bóng đáy tĩnh, không filter/blur trong CSS dùng chung', () => {
  // Tối ưu giao diện mục 3: ngoại lệ DUY NHẤT là kính mờ nhẹ của menu đáy nổi (.bottom-tabs), có nền dự phòng.
  const raw = readFileSync(join(SRC, 'styles', 'tokens.css'), 'utf8')
  const tabs = raw.match(/\.bottom-tabs \{[^}]*\}/)?.[0] ?? ''
  assert.match(tabs, /background: var\(--base-surface\);/)
  const css = raw.replace(tabs, '')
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

// ---- Tuần 13 bước 4: lỗi tìm ra khi xem bằng mắt ở 360 px (Chrome headless qua CDP) ----
const read = (rel: string) => readFileSync(join(SRC, rel), 'utf8')

test('.brick-card nằm trong @layer components để bg-*/border-*/shadow-* truyền qua className ghi đè được', () => {
  const css = read('styles/tokens.css')
  const layer = css.match(/@layer components\s*\{([\s\S]*?)\n\}/)
  assert.ok(layer && /\.brick-card\s*\{[^}]*background:/.test(layer[1]), 'thiếu .brick-card trong @layer components')
  const outside = css.replace(/@layer components\s*\{[\s\S]*?\n\}/, '')
  assert.doesNotMatch(outside, /(^|\n)\s*\.brick-card\s*\{/, '.brick-card còn khai báo ngoài layer (sẽ thắng lớp tiện ích)')
})

test('tab đáy cố định: html có scroll-padding-bottom để phần tử được focus không bị che (WCAG 2.4.11)', () => {
  assert.match(read('styles/tokens.css'), /html:has\(\.app-shell\.is-narrow\)\s*\{\s*scroll-padding-bottom:/)
})

test('lưới chứa dòng truncate có grid-cols-1 (minmax(0,1fr)) để không nở quá thẻ ở 360 px', () => {
  assert.match(read('components/TodayCard.tsx'), /<ul className="grid grid-cols-1 gap-2\.5 sm:grid-cols-2">/)
  assert.match(read('pages/LearnPage.tsx'), /<ol className="grid grid-cols-1 gap-3 sm:grid-cols-2">/)
})

test('header có bạn đồng hành + bong bóng được xuống dòng (không ép bong bóng còn 1 chữ/dòng)', () => {
  for (const rel of ['pages/LearnPage.tsx', 'pages/DashboardPage.tsx']) {
    const t = read(rel)
    assert.match(t, /<header className="flex flex-wrap items-center gap-4">\s*<MascotSlot[^>]*showBubble(?:=\{idle\})? \/>\s*<div className="min-w-0 flex-1 basis-56">/, rel)
  }
})

test('nút "Mở" của Bài hôm nay: vùng chạm >= 44px và tên riêng cho trình đọc màn hình', () => {
  const t = read('components/TodayCard.tsx')
  assert.match(t, /const OPEN_STEP_CLASS = '[^']*\bmin-h-11\b[^']*\bmin-w-11\b/)
  // Mọi nút "Mở" đi qua openControl với tên riêng; cả 3 nhánh (nút mở tại chỗ, tab chép chính tả, Link) đều nhận đủ aria-label + class.
  // Tên riêng dùng tiêu đề ĐÃ phân biệt (bước trùng tên được đánh số), không dùng step.title thô.
  assert.match(t, /openControl\(step, tr\('Mở'\), OPEN_STEP_CLASS, tr\('Mở: \{0\}', titles\[i\]\)\)/)
  assert.equal((t.match(/aria-label=\{ariaLabel\} className=\{className\}/g) || []).length, 3)
})

test('chữ hiển thị cho người học KHÔNG có "sai/kém/yếu" (trừ đáp án Đúng/Sai và "máy yếu" nói về thiết bị)', () => {
  const ALLOWED = [
    /'Đúng hay Sai'/, /Đúng hoặc Sai/, /choice === 'false' \? tr\('Sai'\)/, /\{ value: 'false', text: tr\('Sai'\) \}/, // nhãn đáp án bài Đúng/Sai
    /máy yếu/, // nói về thiết bị
    /const SOFTEN/, /\(sai\|kém\|yếu\)/, /\(\?:sai\|chưa/, // chính bộ thay chữ / bộ tách câu sửa lỗi
  ]
  const bad: string[] = []
  for (const f of sources.filter((x) => /\.tsx?$/.test(x.path) && !x.path.endsWith('i18n.en.ts'))) { // tệp dịch chỉ lặp lại khóa đã kiểm ở nơi dùng
    const code = f.text.replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, ' ')).replace(/(^|[^:'"`])\/\/.*$/gm, '$1')
    code.split('\n').forEach((line, i) => {
      if (/(^|[^\p{L}])(sai|kém|yếu)(?![\p{L}])/iu.test(line) && !ALLOWED.some((re) => re.test(line))) bad.push(`${f.path.replace(/\\/g, '/').split('/src/')[1]}:${i + 1}: ${line.trim().slice(0, 80)}`)
    })
  }
  assert.deepEqual(bad, [])
})

test('trang Lỗi làm dịu mô tả taxonomy (languages/en.yaml đóng băng, không sửa được) trước khi hiển thị', () => {
  assert.match(read('pages/ErrorsPage.tsx'), /softenFeedbackVi\(g\.description\)/)
})

test('G7: cỡ chữ trục biểu đồ ở Tiến bộ >= 12 px (không còn 11 px)', () => {
  const charts = read('components/Charts.tsx')
  assert.doesNotMatch(charts, /text-\[(?:9|10|11)(?:\.\d+)?px\]/)
  assert.match(charts, /data-testid="activity-axis-labels" className="[^"]*\btext-xs\b/)

  const radar = read('components/WeaknessReportPanel.tsx')
  const sizes = Array.from(radar.matchAll(/fontSize="([\d.]+)"/g), (m) => Number(m[1]))
  assert.ok(sizes.length > 0, 'WeaknessReportPanel phải khai báo fontSize cho chữ trục SVG')
  for (const sz of sizes) {
    assert.ok(sz >= 12, `fontSize=${sz} trên trục SVG nhỏ hơn 12`)
  }
})

test('G7: liên kết trong dòng chữ ("Lỗi của tôi", chính sách) dùng .inline-touch-link có min-height >= 44 px', () => {
  const css = read('styles/tokens.css')
  const block = css.match(/\.inline-touch-link\s*\{([^}]*)\}/)
  assert.ok(block, 'Thiếu lớp .inline-touch-link trong tokens.css')
  assert.match(block[1], /display:\s*inline-flex/)
  const minH = block[1].match(/min-height:\s*(\d+)px/)
  assert.ok(minH && Number(minH[1]) >= 44, 'min-height của .inline-touch-link phải >= 44px')

  // Tối ưu giao diện mục 2: "Lỗi của tôi" trên trang Học chuyển vào hàng lối tắt — thẻ cao >= 44 px.
  const card = css.match(/\.shortcut-card\s*\{([^}]*)\}/)
  assert.ok(card && Number(card[1].match(/min-height:\s*(\d+)px/)?.[1]) >= 44, 'min-height của .shortcut-card phải >= 44px')
  assert.match(read('components/learn/ShortcutRow.tsx'), /to: '\/errors'/)
})

test('G7: ô soạn tin Chat neo trên tab đáy màn hẹp (safe-area) và giới hạn tối đa 3 dòng', () => {
  const css = read('styles/tokens.css')
  assert.match(css, /\.app-shell\.is-narrow\s+\.chat-composer\s*\{\s*bottom:\s*calc\([^;]*env\(safe-area-inset-bottom\)\)/)
  const chatLib = read('lib/chat.ts')
  assert.match(chatLib, /export const COMPOSER_MAX_ROWS = 3\b/)
  const chatPage = read('pages/ChatPage.tsx')
  assert.match(chatPage, /rows=\{activeRows\}/)
  assert.match(chatPage, /isComposerCompact \? 'h-12 max-h-12 overflow-hidden' : 'max-h-\[6\.25rem\] overflow-y-auto'/)
})

// ---------- Tuần 13 – Lượt 5 ----------

/** Nội dung CSS nằm NGOÀI mọi khối @layer (luôn thắng utilities của Tailwind trong @layer utilities). */
function unlayeredCss(css: string): string {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  let out = '', i = 0
  const re = /@layer\s+[\w-]+\s*\{/g
  for (let m = re.exec(text); m; m = re.exec(text)) {
    out += text.slice(i, m.index)
    let depth = 1, j = re.lastIndex
    while (depth > 0 && j < text.length) { if (text[j] === '{') depth++; else if (text[j] === '}') depth--; j++ }
    i = j
    re.lastIndex = j
  }
  return out + text.slice(i)
}

test('H1: .sr-only không khai báo ngoài @layer (nếu không sẽ thắng focus:not-sr-only khi focus)', () => {
  for (const f of ['styles/tokens.css', 'styles.css']) {
    assert.doesNotMatch(unlayeredCss(read(f)), /\.sr-only\b/, `${f}: .sr-only nằm ngoài @layer`)
  }
})

test('H1: liên kết bỏ qua hiện rõ khi focus — kích thước, nền, viền >= 3 px, nằm trên cùng', () => {
  const links = Array.from(read('components/AppLayout.tsx').matchAll(/<a href="#main"[^>]*className="([^"]*)"/g), (m) => m[1].split(/\s+/))
  assert.equal(links.length, 2)
  for (const c of links) {
    assert.ok(c.includes('skip-link') && c.includes('sr-only') && c.includes('focus:not-sr-only'), c.join(' '))
    assert.ok(!c.some((x) => /^(focus:)?(hidden|invisible|opacity-0|sr-only)$/.test(x) && x !== 'sr-only'), c.join(' '))
  }
  const css = read('styles/tokens.css')
  const block = unlayeredCss(css).match(/\.skip-link:focus\s*\{([^}]*)\}/)
  assert.ok(block, 'thiếu .skip-link:focus')
  const num = (re: RegExp) => Number(block[1].match(re)?.[1] ?? 0)
  assert.ok(num(/min-height:\s*(\d+)px/) >= 44, 'vùng bấm >= 44 px')
  assert.ok(num(/outline:\s*(\d+)px solid/) >= 3, 'viền focus >= 3 px')
  assert.match(block[1], /background:\s*var\(--base-surface\)/)
  assert.match(block[1], /position:\s*fixed/)
  assert.doesNotMatch(block[1], /display:\s*none|visibility:\s*hidden|opacity:\s*0|!important|clip|1px/)
  const z = Array.from(css.matchAll(/z-index:\s*(\d+)/g), (m) => Number(m[1]))
  assert.equal(num(/z-index:\s*(\d+)/), Math.max(...z), 'liên kết bỏ qua phải nằm trên cùng')
})

test('H2: nút "Xem dạng bảng" có vùng bấm >= 44 px (min-h-11 = 2,75rem)', () => {
  const m = read('components/Charts.tsx').match(/<summary className="([^"]*)">\{tr\('Xem dạng bảng'\)\}<\/summary>/)
  assert.ok(m, 'thiếu <summary>Xem dạng bảng')
  const min = m[1].split(/\s+/).map((c) => c.match(/^min-h-(\d+)$/)?.[1]).find(Boolean)
  assert.ok(min && Number(min) >= 11, m[1])
})

test('H2: khung soạn Chat chừa đúng chiều cao tab đáy + safe-area (cùng một biến CSS)', () => {
  const css = read('styles/tokens.css')
  const h = Number(css.match(/--bottom-tabs-h:\s*([\d.]+)rem/)?.[1] ?? 0)
  assert.ok(h * 16 >= 92, `--bottom-tabs-h quá thấp: ${h}rem`)
  const full = /calc\(var\(--bottom-tabs-h\)\s*\+\s*env\(safe-area-inset-bottom\)\)/
  const composer = css.match(/\.app-shell\.is-narrow\s+\.chat-composer\s*\{([^}]*)\}/)?.[1] ?? ''
  assert.match(composer, new RegExp(`bottom:\\s*${full.source}`))
  // Tối ưu giao diện mục 3: menu đáy NỔI — lề đáy (kèm safe-area) + chiều cao menu không vượt --bottom-tabs-h,
  // nên ô soạn tin (đặt ở --bottom-tabs-h + safe-area) luôn nằm trên menu.
  const tabs = css.match(/\.bottom-tabs\s*\{([^}]*)\}/)?.[1] ?? ''
  const gap = Number(tabs.match(/bottom:\s*calc\((\d+)px \+ env\(safe-area-inset-bottom\)\)/)?.[1] ?? NaN)
  const minH = Number(tabs.match(/min-height:\s*(\d+)px/)?.[1] ?? NaN)
  assert.ok(gap + minH <= h * 16, `menu đáy (${gap}+${minH}px) cao hơn --bottom-tabs-h (${h * 16}px)`)
})

test('H2: ô soạn trống, chưa focus dùng placeholder ngắn (vừa 1 dòng ở 360 px)', () => {
  const m = read('pages/ChatPage.tsx').match(/placeholder=\{isComposerCompact \? tr\('([^']+)'\) : quickMode\.placeholder\}/)
  assert.ok(m, 'placeholder phải ngắn khi ô soạn thu gọn')
  assert.ok(m[1].length <= 24, m[1])
})

test('mọi trang trong App.tsx đều nạp lười: gói chính không kéo theo trang nào (sau đăng ký, 2026-12-20)', () => {
  const app = readFileSync(join(SRC, 'App.tsx'), 'utf8')
  const eager = Array.from(app.matchAll(/^import .* from '\.\/pages\/[^']+'/gm), (m) => m[0])
  assert.deepEqual(eager, [], 'trang nạp ngay làm gói chính phình lại (631 kB trước khi tách): dùng lazy(() => import(...))')
  const vite = readFileSync(fileURLToPath(new URL('../vite.config.ts', import.meta.url)), 'utf8')
  assert.match(vite, /manualChunks/, 'React/React Router phải ở chunk vendor riêng')
})

test('tối ưu giao diện mục 4: pháo giấy CSS < 2 giây và tắt hẳn khi giảm chuyển động (hệ thống lẫn tùy chọn app)', () => {
  const css = read('styles.css')
  const span = css.match(/\.confetti > span \{([^}]*)\}/)?.[1] ?? ''
  const dur = Number(span.match(/confetti-burst ([\d.]+)s/)?.[1] ?? 99)
  const lastDelayMs = 13 * Number(span.match(/var\(--i\) \* (\d+)ms/)?.[1] ?? 999)
  assert.ok(dur * 1000 + lastDelayMs < 2000, `pháo giấy kéo dài ${dur * 1000 + lastDelayMs} ms`)
  assert.match(css, /@media \(prefers-reduced-motion: reduce\) \{[^\n]*\.confetti \{ display: none; \}/)
  assert.match(css, /:root\[data-reduced-motion="1"\] \.confetti \{ display: none; \}/)
})

test('tối ưu giao diện mục 6: màu nhấn mỗi màn, bóng đậm chỉ ở nút chính, skeleton thay vòng quay, trống có buddy', () => {
  const css = read('styles/tokens.css')
  assert.match(css, /\[data-feature="learn"\] \{ --accent: var\(--chat-accent\);/)  // Học xanh lá
  assert.match(css, /\[data-feature="chat"\] \{ --accent: var\(--tutor-accent\);/)  // Gia sư tím
  assert.match(css, /\[data-feature="explore"\] \{ --accent: var\(--learn-accent\);/)  // Khám phá cam
  assert.match(css, /\[data-feature="review"\] \{ --accent: var\(--review-accent\);/)  // Ôn tập xanh dương
  for (const cls of ['card', 'feature-card']) {
    const shadow = css.match(new RegExp(`\\.${cls} \\{[^}]*box-shadow: 0 (\\d+)px 0`))?.[1]
    assert.ok(Number(shadow) <= 2, `.${cls} không dùng bóng đậm (đang ${shadow}px)`)
  }
  assert.match(css, /\.pill-button \{[^}]*box-shadow: 0 6px 0/)
  assert.match(css, /--space-1: 8px;\s*--space-2: 16px;\s*--space-3: 24px;\s*--round-md: 16px;\s*--round-lg: 24px;/)
  const states = read('components/States.tsx')
  assert.doesNotMatch(states, /animate-spin/)
  assert.match(states, /className="skeleton"/)
  assert.match(states, /<EmptyBuddy \/>/)
})
