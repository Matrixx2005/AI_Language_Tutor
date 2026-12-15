// Lưu nháp câu trả lời Đề luyện (src/lib/answerSaver.ts).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createAnswerSaver, type Answers } from '../src/lib/answerSaver.ts'

const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms))

test('gộp thay đổi gần nhau, chỉ gửi bản mới nhất', async () => {
  const sent: Answers[] = []
  const s = createAnswerSaver(async (a) => { sent.push(a) }, () => {}, 10)
  s.queue({ q: 'a' }); s.queue({ q: 'ab' }); s.queue({ q: 'abc' })
  await tick(40)
  assert.deepEqual(sent, [{ q: 'abc' }])
})

test('không chạy song song: thay đổi khi đang gửi được gửi sau cùng', async () => {
  const sent: Answers[] = []
  let running = 0
  const s = createAnswerSaver(async (a) => { running += 1; assert.equal(running, 1); await tick(15); sent.push(a); running -= 1 }, () => {}, 1000)
  s.queue({ q: '1' })
  const first = s.flush()
  s.queue({ q: '2' })
  assert.equal(await s.flush(), true)
  await first
  assert.deepEqual(sent, [{ q: '1' }, { q: '2' }])
})

test('gửi lỗi thì giữ lại và lần sau gửi tiếp', async () => {
  let fail = true
  const states: string[] = []
  const sent: Answers[] = []
  const s = createAnswerSaver(async (a) => { if (fail) throw new Error('mất mạng'); sent.push(a) }, (x) => states.push(x), 1000)
  s.queue({ q: '1' })
  assert.equal(await s.flush(), false)
  fail = false
  assert.equal(await s.flush(), true)
  assert.deepEqual(sent, [{ q: '1' }])
  assert.deepEqual(states, ['pending', 'error', 'saved'])
})

test('stop bỏ phần chưa gửi và chờ yêu cầu đang chạy', async () => {
  const sent: Answers[] = []
  const s = createAnswerSaver(async (a) => { await tick(15); sent.push(a) }, () => {}, 5)
  s.queue({ q: '1' })
  void s.flush()
  s.queue({ q: '2' })
  await s.stop()
  await tick(40)
  assert.deepEqual(sent, [{ q: '1' }])
})
