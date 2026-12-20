// A1/A2: logic thuần của trình chạy bài, lý do đề xuất, chấm lại có giới hạn, hộp Leitner.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  answerText, boxChangeText, isRegradeRetryable, isTypingTarget, MAX_AUTO_REGRADES, mayNeedAi, nextRegradeDelay, optionIndexForKey,
  pendingAttemptId, reasonText, remainingTokens, resultTone, softenFeedbackVi, starsText, TYPE_LABELS, visibleSolution,
} from '../src/lib/exercises.ts'
import { badgeText } from '../src/lib/nav.ts'
import { busyMessage } from '../src/lib/apiErrors.ts'

const SOLUTION = { correct_answers: ['went'], explanation: 'Quá khứ của go', source: { title: 'Past simple' } }

test('lý do đề xuất: 4 mã có câu tiếng Việt; mã lạ dùng câu máy chủ; thiếu thì câu chung', () => {
  for (const code of ['review_due', 'weak_topic', 'new_topic', 'practice']) {
    const r = reasonText({ code, message: 'x' })
    assert.ok(r.title && r.detail && r.title !== 'Bài luyện tập', code)
  }
  assert.equal(reasonText({ code: 'review_due', message: '' }).title, 'Đến hạn ôn lại')
  assert.deepEqual(reasonText({ code: 'la', message: 'gram-en-a1 llm_x' }), { title: 'Bài luyện tập', detail: 'Bài được chọn cho bạn hôm nay.' })
  assert.equal(reasonText(null).title, 'Bài luyện tập')
})

test('đáp án CHỈ hiện khi đã chấm (kể cả khi máy chủ lỡ gửi solution cho bài pending)', () => {
  assert.equal(visibleSolution({ grading_status: 'pending', solution: SOLUTION }), null)
  assert.equal(visibleSolution({ grading_status: 'graded', solution: SOLUTION }), SOLUTION)
  assert.equal(visibleSolution({ grading_status: 'graded', solution: null }), null)
  assert.equal(visibleSolution(null), null)
})

test('câu trả lời theo dạng bài; reorder ghép từ và bỏ khoảng trắng trước dấu câu', () => {
  assert.equal(answerText('mcq', { choice: ' went ' }), 'went')
  assert.equal(answerText('mcq', {}), '')
  assert.equal(answerText('cloze', { text: '  an ' }), 'an')
  assert.equal(answerText('reorder', { order: ['She', 'eats', 'an', 'apple', '.'] }), 'She eats an apple.')
  assert.equal(answerText('translate_vi_en', { text: 'I go.' }), 'I go.')
  assert.deepEqual(remainingTokens(['a', 'b', 'a'], [0]), [{ token: 'b', index: 1 }, { token: 'a', index: 2 }]) // từ trùng tách theo chỉ số
  assert.equal(mayNeedAi('translate_vi_en'), true)
  assert.equal(mayNeedAi('mcq'), false)
})

test('phím tắt: 1–9 chọn phương án trong phạm vi; bỏ qua khi đang gõ', () => {
  assert.equal(optionIndexForKey('1', 4), 0)
  assert.equal(optionIndexForKey('4', 4), 3)
  assert.equal(optionIndexForKey('5', 4), null)
  assert.equal(optionIndexForKey('0', 4), null)
  assert.equal(optionIndexForKey('a', 4), null)
  assert.equal(isTypingTarget({ tagName: 'INPUT' } as unknown as EventTarget), true)
  assert.equal(isTypingTarget({ tagName: 'TEXTAREA' } as unknown as EventTarget), true)
  assert.equal(isTypingTarget({ tagName: 'BUTTON' } as unknown as EventTarget), false)
  assert.equal(isTypingTarget(null), false)
})

test('chấm lại bài pending: lùi 5/10/20 giây, tôn trọng Retry-After, tối đa 60 giây, DỪNG sau 3 lần', () => {
  assert.equal(MAX_AUTO_REGRADES, 3)
  assert.deepEqual([0, 1, 2].map((n) => nextRegradeDelay(n)), [5, 10, 20])
  assert.equal(nextRegradeDelay(3), null)
  assert.equal(nextRegradeDelay(10), null)
  assert.equal(nextRegradeDelay(0, 30), 30)
  assert.equal(nextRegradeDelay(0, 600), 60)
  assert.equal(nextRegradeDelay(1, 2.2), 10)
  assert.equal(nextRegradeDelay(0, null, false), null) // lỗi không nên thử lại
  assert.equal(nextRegradeDelay(-1), null)
  // Tổng số lời gọi tự động bị chặn trên: mô phỏng vòng lặp luôn thất bại.
  let calls = 0
  for (let n = 0; nextRegradeDelay(n) !== null; n++) calls++
  assert.equal(calls, 3)
  assert.equal(isRegradeRetryable('llm_not_configured'), false)
  assert.equal(isRegradeRetryable('llm_timeout'), true)
  assert.equal(pendingAttemptId([{ attempt_id: 'abc' }]), 'abc')
  assert.equal(pendingAttemptId([{ field: 'x' }]), null)
  assert.equal(pendingAttemptId(undefined), null)
})

test('kết quả: tông, sao, hộp Leitner', () => {
  assert.equal(resultTone({ grading_status: 'pending', is_correct: null, score: null }), 'pending')
  assert.equal(resultTone({ grading_status: 'graded', is_correct: true, score: 1 }), 'correct')
  assert.equal(resultTone({ grading_status: 'graded', is_correct: false, score: 0.5 }), 'partial')
  assert.equal(resultTone({ grading_status: 'graded', is_correct: false, score: 0 }), 'wrong')
  assert.equal(starsText(3), '+3 sao')
  assert.equal(starsText(0), null)
  assert.equal(starsText(null), null)
  const r = (box_before: number | null, box: number, completed = false) => ({ box_before, box, completed, due_at: null, lapses: 0 })
  assert.match(boxChangeText(r(null, 1))!, /thêm vào ôn tập \(hộp 1\/5\)/)
  assert.match(boxChangeText(r(1, 2))!, /Lên hộp 2\/5/)
  assert.match(boxChangeText(r(3, 1))!, /Về hộp 1\/5/)
  assert.match(boxChangeText(r(5, 5, true))!, /hoàn thành/)
  assert.equal(boxChangeText(null), null)
})

test('huy hiệu ôn tập và thông điệp khi AI bận không đổ lỗi cho người học', () => {
  assert.equal(badgeText(0), null)
  assert.equal(badgeText(null), null)
  assert.equal(badgeText(3), '3')
  assert.equal(badgeText(12), '9+')
  assert.match(busyMessage(429, 'service_busy')!, /không phải lỗi của bạn/)
  assert.match(busyMessage(503, 'llm_not_configured')!, /không phải lỗi của bạn/)
  assert.match(busyMessage(502, 'llm_timeout')!, /không phải lỗi của bạn/)
  assert.match(busyMessage(429, 'exercise_rate_limited')!, /nghỉ một chút/)
  assert.equal(busyMessage(404, 'exercise_not_found'), null)
})

const FORBIDDEN = /(^|[^\p{L}])(sai|kém|yếu)(?![\p{L}])/iu

test('Tuần 13 bước 4: lý do đề xuất và tên dạng bài KHÔNG dùng "sai/kém/yếu" (hiện cho cả trẻ em)', () => {
  for (const code of ['review_due', 'weak_topic', 'new_topic', 'practice']) {
    const r = reasonText({ code })
    assert.doesNotMatch(`${r.title} ${r.detail}`, FORBIDDEN, code)
  }
  assert.equal(reasonText({ code: 'weak_topic' }).title, 'Chủ đề cần luyện thêm')
  assert.equal(TYPE_LABELS.error_correction, 'Sửa lỗi')
})

test('softenFeedbackVi: thay nguyên từ, giữ chữ hoa đầu, không đụng từ chứa chúng', () => {
  assert.equal(softenFeedbackVi('Bỏ mạo từ, chọn sai a/an.'), 'Bỏ mạo từ, chọn chưa đúng a/an.')
  assert.equal(softenFeedbackVi('Sai vị trí trạng từ.'), 'Chưa đúng vị trí trạng từ.')
  assert.equal(softenFeedbackVi('Chủ đề còn yếu, kỹ năng kém.'), 'Chủ đề còn cần luyện thêm, kỹ năng chưa vững.')
  assert.equal(softenFeedbackVi('sailor, Sài Gòn, kèm'), 'sailor, Sài Gòn, kèm')
  assert.equal(softenFeedbackVi(''), '')
  for (const t of ['chia be sai với chủ ngữ', 'SAI thì', 'Kém', '(yếu)']) assert.doesNotMatch(softenFeedbackVi(t), FORBIDDEN, t)
})
