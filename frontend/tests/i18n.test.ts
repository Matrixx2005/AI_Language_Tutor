// Giao diện hai thứ tiếng: mọi chuỗi tiếng Việt phải đi qua tr() và có bản tiếng Anh.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import ts from 'typescript'
import { format, tr, uiLanguage } from '../src/i18n.ts'
import { EN } from '../src/i18n.en.ts'
import { parseTutorResponseCards } from '../src/lib/chatCards.ts'

const SRC = fileURLToPath(new URL('../src', import.meta.url))
const VI = /[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]/i
// Chữ Việt không dấu hay dùng trên giao diện (không lọt qua VI ở trên).
const VI_PLAIN = /(^|[^\w¤-])(T[2-7]|CN|Cao|Xem|Nghe|sao|Sai|Trang|Cam|Xong|Theo)([^\w-]|$)/
// Tên ngôn ngữ luôn viết bằng chính ngôn ngữ đó; hai chỗ so khớp dữ liệu đã lưu đánh dấu "i18n-ignore".
const NATIVE_NAMES = new Set(['Tiếng Việt'])

// Nhãn kiểm tương phản màu chỉ lập trình viên thấy.
const DEV_ONLY = join('styles', 'tokens.ts')

function files(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(join(dir, e.name)) : /\.tsx?$/.test(e.name) && !/^i18n\.en\.ts$|\.d\.ts$/.test(e.name) ? [join(dir, e.name)] : []))
}

const keys = new Map<string, string>()
const unwrapped: string[] = []
for (const path of files(SRC)) {
  if (path.endsWith(DEV_ONLY)) continue
  const text = readFileSync(path, 'utf8')
  const sf = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true, path.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS)
  const lines = text.split('\n')
  const visit = (n: ts.Node): void => {
    if (ts.isCallExpression(n) && n.expression.getText() === 'tr' && ts.isStringLiteralLike(n.arguments[0])) {
      keys.set(n.arguments[0].text, path)
      n.arguments.slice(1).forEach(visit)
      return
    }
    if (ts.isCallExpression(n) && n.expression.getText().startsWith('console.')) return
    if (ts.isTaggedTemplateExpression(n)) return // chỉ có String.raw dựng regex
    const own = ts.isStringLiteralLike(n) || ts.isJsxText(n) ? n.text : ts.isTemplateExpression(n) ? n.head.text + n.templateSpans.map((s) => s.literal.text).join('') : ''
    const line = sf.getLineAndCharacterOfPosition(n.getStart()).line
    if ((VI.test(own) || VI_PLAIN.test(own)) && !NATIVE_NAMES.has(own.trim()) && !lines[line].includes('i18n-ignore')) unwrapped.push(`${path.slice(SRC.length + 1)}:${line + 1}: ${own.trim().slice(0, 60)}`)
    ts.forEachChild(n, visit)
  }
  visit(sf)
}

test('mọi chuỗi tiếng Việt trong giao diện đều đi qua tr()', () => {
  assert.ok(keys.size > 800)
  assert.deepEqual(unwrapped, [])
})

test('mọi chuỗi đều có bản tiếng Anh, đủ tham số, không còn chữ Việt, không có bản dịch thừa', () => {
  const params = (s: string) => [...new Set([...s.matchAll(/\{(\d+)/g)].map((m) => m[1]))].sort().join()
  assert.deepEqual([...keys.keys()].filter((k) => !EN[k]), [])
  assert.deepEqual(Object.keys(EN).filter((k) => !keys.has(k)), [])
  assert.deepEqual(Object.keys(EN).filter((k) => params(k) !== params(EN[k])), [])
  // Câu ví dụ kiểm tra bản dịch có trích một câu tiếng Việt: đó là nội dung cần dịch, không phải giao diện.
  assert.deepEqual(Object.values(EN).filter((v) => VI.test(v) && !v.includes('Hôm qua tôi đã đi chợ')), [])
})

test('mặc định tiếng Việt; điền tham số và chọn số ít/số nhiều', () => {
  assert.equal(uiLanguage, 'vi')
  assert.equal(tr('{0} ngày', 3), '3 ngày')
  assert.equal(format('{0} {0|day|days}', [1]), '1 day')
  assert.equal(format('{0} {0|day|days}', [2]), '2 days')
  assert.equal(format('{0}{1}', ['a', null]), 'a')
})

test('câu trả lời gia sư bằng tiếng Anh cũng tách được thành thẻ', () => {
  const c = parseTutorResponseCards('Quick answer: Use "a" before consonant sounds.\nStructure: a + noun\nExamples:\n- I have a cat.\nCommon mistakes:\n- Wrong: a apple → Right: an apple (vowel sound)\nQuick check: Which one?\nA. a egg\nB. an egg\nAnswer: B')
  assert.equal(c.lead.length, 1)
  assert.equal(c.structure.length, 2)
  assert.equal(c.examples[0].en, 'I have a cat.')
  assert.deepEqual(c.mistakes, [{ wrong: 'a apple', right: 'an apple', reason: 'vowel sound' }])
  assert.equal(c.quiz?.answerIndex, 1)
})
