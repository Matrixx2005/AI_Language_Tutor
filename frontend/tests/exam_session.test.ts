// Đề luyện: đồng hồ thi thử, mốc nhắc giờ, so điểm (hàm thuần).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { clockOffset, clockText, crossedAlert, firstIndexIn, scoreChange, toggled } from '../src/lib/examSession.ts'

test('clockText: phút:giây, quá một giờ thì thêm giờ, không âm', () => {
  assert.equal(clockText(545), '09:05')
  assert.equal(clockText(3723), '1:02:03')
  assert.equal(clockText(-4), '00:00')
})

test('clockOffset bù chênh lệch đồng hồ; giờ máy chủ hỏng thì coi như khớp', () => {
  assert.equal(clockOffset('2026-12-15T00:00:10Z', Date.parse('2026-12-15T00:00:00Z')), 10_000)
  assert.equal(clockOffset('không phải ngày', 123), 0)
  assert.equal(clockOffset(null, 123), 0)
})

test('crossedAlert chỉ báo đúng lúc vượt mốc 5 phút và 1 phút', () => {
  assert.equal(crossedAlert(null, 300), null) // lần đầu mở trang: không báo
  assert.equal(crossedAlert(301, 300), 'Còn 5 phút')
  assert.equal(crossedAlert(300, 299), null)
  assert.equal(crossedAlert(62, 58), 'Còn 1 phút') // tab bị ẩn làm nhảy giây vẫn báo
  assert.equal(crossedAlert(30, 29), null)
})

test('đánh dấu: bật/tắt và tìm câu đánh dấu đầu tiên theo thứ tự đề', () => {
  assert.deepEqual(toggled(['a'], 'b'), ['a', 'b'])
  assert.deepEqual(toggled(['a', 'b'], 'a'), ['b'])
  assert.equal(firstIndexIn(['q1', 'q2', 'q3'], ['q3', 'q2']), 1)
  assert.equal(firstIndexIn(['q1'], []), -1)
})

test('scoreChange khích lệ, không chê', () => {
  assert.equal(scoreChange(5, null), null)
  assert.equal(scoreChange(5, { score: 3 }), 'Hơn lần trước 2 câu đúng.')
  assert.equal(scoreChange(3, { score: 3 }), 'Bằng lần trước.')
  assert.match(scoreChange(2, { score: 3 }) ?? '', /^Lần này ít hơn 1 câu đúng/)
})
