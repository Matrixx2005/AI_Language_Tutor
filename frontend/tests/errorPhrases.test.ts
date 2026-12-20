// Tối ưu giao diện mục 5 (sau đăng ký): câu thường cho loại lỗi + số liệu tuần thật.
import assert from 'node:assert/strict'
import test from 'node:test'
import { errorPhrase, weekStats } from '../src/lib/errorPhrases.ts'

test('errorPhrase: câu thường, không bao giờ trả mã', () => {
  assert.equal(errorPhrase('preposition'), 'Bạn hay nhầm giới từ')
  assert.equal(errorPhrase('verb_be', 'Động từ to be'), 'Bạn hay nhầm: Động từ to be')
  assert.equal(errorPhrase('weird_code', 'weird_code'), 'Một lỗi bạn hay gặp')  // tên chỉ là mã → câu chung
  assert.equal(errorPhrase('llm_x', 'llm_x_y'), 'Một lỗi bạn hay gặp')
  assert.equal(errorPhrase(null), 'Một lỗi bạn hay gặp')
})

test('weekStats: 7 ngày cuối của activity_14d (máy chủ trả đủ 14 ngày), không có dữ liệu → null', () => {
  const days = Array.from({ length: 14 }, (_, i) => ({ date: `2026-12-${String(i + 1).padStart(2, '0')}`, attempts: i < 7 ? 9 : i % 2 }))
  assert.deepEqual(weekStats(days), { attempts: 4, activeDays: 4 })  // ngày 8..14 (i=7..13): 1,0,1,0,1,0,1; bỏ qua 7 ngày đầu
  assert.equal(weekStats([]), null)
  assert.equal(weekStats(undefined), null)
})
