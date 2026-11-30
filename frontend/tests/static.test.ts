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
