// Logic trang chat (src/lib/chat.ts).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { charCount, collapseRetriedTurns, isForCurrentSession, pickSession, precedingUserContent } from '../src/lib/chat.ts'

const u = (content: string, id = content) => ({ message_id: `u-${id}`, role: 'user', content, status: 'ok' })
const ok = (content: string) => ({ message_id: `a-${content}`, role: 'assistant', content, status: 'ok' })
const err = (id: string) => ({ message_id: `e-${id}`, role: 'assistant', content: '', status: 'error' })

test('collapseRetriedTurns: ẩn lượt lỗi đã được thử lại, giữ lượt lỗi chưa thử lại', () => {
  const retried = [u('hi', '1'), err('1'), u('hi', '2'), ok('hello')]
  assert.deepEqual(collapseRetriedTurns(retried).map((m) => m.message_id), ['u-2', 'a-hello'])

  const notRetried = [u('hi'), err('1')]
  assert.deepEqual(collapseRetriedTurns(notRetried).map((m) => m.message_id), ['u-hi', 'e-1'])

  // Tin kế tiếp có nội dung khác → lượt lỗi không bị ẩn.
  const different = [u('a'), err('1'), u('b'), ok('x')]
  assert.equal(collapseRetriedTurns(different).length, 4)

  // Thử lại nhiều lần: chỉ còn lần cuối.
  const twice = [u('q', '1'), err('1'), u('q', '2'), err('2'), u('q', '3'), ok('done')]
  assert.deepEqual(collapseRetriedTurns(twice).map((m) => m.message_id), ['u-3', 'a-done'])

  // Lượt thành công trùng nội dung không bị ẩn.
  const okTwice = [u('q', '1'), ok('a1'), u('q', '2'), ok('a2')]
  assert.equal(collapseRetriedTurns(okTwice).length, 4)
  assert.deepEqual(collapseRetriedTurns([]), [])
})

test('precedingUserContent, pickSession, charCount', () => {
  const list = [u('first'), ok('r1'), u('second'), err('1')]
  assert.equal(precedingUserContent(list, 3), 'second')
  assert.equal(precedingUserContent(list, 1), 'first')
  assert.equal(precedingUserContent(list, 0), null)

  const sessions = [{ session_id: 'new' }, { session_id: 'old' }]
  assert.equal(pickSession(sessions, 'old'), 'old')
  assert.equal(pickSession(sessions, 'deleted'), 'new')
  assert.equal(pickSession(sessions, null), 'new')
  assert.equal(pickSession([], 'x'), null)

  assert.deepEqual(charCount(12, 2000), { label: '12/2000', over: false })
  assert.deepEqual(charCount(2000, 2000), { label: '2000/2000', over: false })
  assert.deepEqual(charCount(2001, 2000), { label: '2001/2000', over: true })
})

test('isForCurrentSession: chỉ áp dụng phản hồi/lịch sử khi phiên của yêu cầu vẫn đang được chọn', () => {
  assert.equal(isForCurrentSession('s1', 's1'), true)
  assert.equal(isForCurrentSession('s1', 's2'), false) // đã chuyển phiên trong lúc chờ
  assert.equal(isForCurrentSession('s1', null), false)
  assert.equal(isForCurrentSession(null, null), false) // yêu cầu không gắn phiên nào
  assert.equal(isForCurrentSession(null, 's1'), false)
})

test('chip sau câu trả lời: tất định theo chế độ và chủ điểm, chỉ là mã chip', async () => {
  const { followUpChips } = await import('../src/lib/chat.ts')
  const modes = [undefined, 'explain', 'analyze_text', 'vocab', 'compare', 'check_translation', 'explain_attempt'] as const
  for (const mode of modes) {
    assert.equal(followUpChips(mode, 'gram-a1').length, 3)
    assert.deepEqual([...followUpChips(mode, null)].sort(), ['check', 'examples'])
    // Chữ người học (dù lọt vào tham số) không bao giờ xuất hiện trong chip.
    assert.ok(followUpChips(mode, 'tôi tên An 0912345678').every((c) => ['examples', 'check', 'practice'].includes(c)))
  }
  assert.equal(followUpChips('explain', 'x')[0], 'examples')
  assert.equal(followUpChips('analyze_text', 'x')[0], 'practice')
})

test('"Chưa hiểu" 3 tầng: có bài thì 0 LLM, không có bài chỉ hỏi 2 lần, hết lượt dùng thẻ tất định', async () => {
  const { notUnderstoodStep } = await import('../src/lib/chat.ts')
  assert.deepEqual([0, 1, 2, 5].map((n) => notUnderstoodStep(n, 'gram-a1', false)), [1, 2, 3, 3].map((tier) => ({ kind: 'card', tier, lessonId: 'gram-a1' })))
  assert.deepEqual([0, 1].map((n) => notUnderstoodStep(n, null, false)), [{ kind: 'ask', tier: 1 }, { kind: 'ask', tier: 2 }])
  assert.equal(notUnderstoodStep(2, null, false), null)
  assert.deepEqual(notUnderstoodStep(0, null, true), { kind: 'quota_card' })
})

test('practice target: luyện đúng loại lỗi vừa phân tích, rồi tới bài học, không có thì ẩn nút', async () => {
  const { analysisErrorTypes, practiceTarget, practiceUrl } = await import('../src/lib/chat.ts')
  const text = [
    'Phân tích từng câu:',
    '- Câu 1: "the children is in the garden"',
    '  + Lỗi (subject_verb_agreement): "is" -> "are" (Danh từ children là số nhiều)',
    '- Câu 2: "I go school yesterday"',
    '  + Lỗi (tense_form): "go" -> "went" (...)',
    '  + Lỗi (preposition): "school" -> "to school" (...)',
    '- Câu 3: "She have a cat"',
    '  + Lỗi (subject_verb_agreement): "have" -> "has" (...)',
  ].join('\n')
  assert.deepEqual(analysisErrorTypes(text), ['subject_verb_agreement', 'tense_form', 'preposition', 'subject_verb_agreement'])
  assert.deepEqual(analysisErrorTypes('  + Mistake (article): "a" -> "an" (x)'), ['article'])
  assert.deepEqual(analysisErrorTypes('Bạn dùng (article) đúng rồi.'), [])

  assert.deepEqual(practiceTarget({ errorTypes: analysisErrorTypes(text), lessonId: 'gram-a1' }), { errorType: 'subject_verb_agreement' })
  assert.deepEqual(practiceTarget({ errorTypes: ['tense_form', 'article'] }), { errorType: 'tense_form' })
  assert.deepEqual(practiceTarget({ errorTypes: [], lessonId: 'gram-a1' }), { lessonId: 'gram-a1' })
  assert.equal(practiceTarget({ errorTypes: [], lessonId: null }), null)

  assert.equal(practiceUrl({ errorType: 'subject_verb_agreement' }), '/practice?error=subject_verb_agreement&size=5')
  assert.equal(practiceUrl({ lessonId: 'gram-en-a1-be-001' }), '/practice?topic=gram-en-a1-be-001&size=5')
})
