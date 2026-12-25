import { test } from 'node:test'
import assert from 'node:assert/strict'
import { boxCounts, doneCount, isDueTomorrow, isTrial, rate, startSession } from '../src/lib/reviewSession.ts'

const w = (word: string) => ({ word }) as never
const e = (exercise_id: string) => ({ exercise_id }) as never

test('lượt ôn: mỗi thẻ đếm đúng một lần nên tổng khớp số thẻ', () => {
  let s = startSession([w('a'), w('b')], [e('x')])
  assert.equal(s.total, 3)
  s = rate(s, 'near')
  assert.deepEqual(s.queue.map((c) => c.id), ['w:b', 'e:x'])
  assert.equal(doneCount(s), 1)
  s = rate(rate(s, 'forgot'), 'pending')
  assert.deepEqual(s.counts, { forgot: 1, near: 1, known: 0, pending: 1 })
  assert.equal(doneCount(s), 3)
  assert.equal(rate(s, 'known'), s)
})

test('đếm hộp từ dữ liệu thật: bỏ từ chưa học, từ hết lịch tính là đã thuộc', () => {
  const row = (status: string, box: number, due_at: string | null) => ({ status, box, due_at }) as never
  assert.deepEqual(boxCounts([row('new', 0, null), row('learning', 1, 'x'), row('learning', 1, 'x'), row('mastered', 5, 'x'), row('mastered', 5, null)]),
    { boxes: [2, 0, 0, 0, 1], done: 1 })
  // Cộng thêm thẻ lỗi do máy chủ đếm.
  assert.deepEqual(boxCounts([row('learning', 1, 'x')], { box_counts: [1, 0, 3, 0, 0], completed: 2 }), { boxes: [2, 0, 3, 0, 0], done: 2 })
})

test('ngày mai tính theo ngày trên máy; nhãn bản thử', () => {
  const now = new Date(2026, 11, 31, 23, 0)
  const row = (d: Date, due_today = false) => ({ due_at: d.toISOString(), due_today }) as never
  assert.equal(isDueTomorrow(row(new Date(2027, 0, 1, 0, 0)), now), true)
  assert.equal(isDueTomorrow(row(new Date(2027, 0, 2, 0, 0)), now), false)
  assert.equal(isDueTomorrow(row(new Date(2027, 0, 1), true), now), false)
  assert.deepEqual([isTrial('approved'), isTrial('own'), isTrial('unreviewed'), isTrial(undefined)], [false, false, true, true])
})
