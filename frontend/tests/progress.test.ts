// A3/A4: định dạng tiến bộ, nhóm lỗi từ lịch sử của chính người dùng.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { barHeights, clampGoal, goalText, groupErrors, lessonTitle, masteryLabel, percent, shortDate, streakText, errorLabel } from '../src/lib/progress.ts'
import type { Attempt, ErrorTypeInfo } from '../src/types.ts'

test('định dạng phần trăm, ngày, chuỗi ngày, mục tiêu', () => {
  assert.equal(percent(0.756), '76%')
  assert.equal(percent(null), '—')
  assert.equal(percent(Number.NaN), '—')
  assert.equal(shortDate('2026-11-05'), '5/11')
  assert.equal(shortDate('lạ'), 'lạ')
  assert.match(streakText(0), /Bắt đầu/)
  assert.equal(streakText(4), '4 ngày liên tiếp')
  assert.match(goalText(10, 10), /Đã đạt/)
  assert.equal(goalText(3, 10), '3/10 bài hôm nay — còn 7 bài')
  assert.deepEqual([0, 1, 50, 51, 7.6, Number.NaN].map(clampGoal), [1, 1, 50, 50, 8, 10])
})

test('nhãn thành thạo có chữ (không chỉ màu), ngưỡng 0,3 / 0,75', () => {
  assert.equal(masteryLabel(0.29).label, 'Cần luyện')
  assert.equal(masteryLabel(0.3).label, 'Đang tiến bộ')
  assert.equal(masteryLabel(0.75).label, 'Vững')
})

test('cột biểu đồ tỷ lệ theo giá trị lớn nhất; cột > 0 luôn nhìn thấy', () => {
  assert.deepEqual(barHeights([0, 1, 10], 80), [0, 8, 80])
  assert.deepEqual(barHeights([0, 0], 80), [0, 0])
  assert.deepEqual(barHeights([1, 1000], 80), [2, 80])
})

const TYPES: ErrorTypeInfo[] = [
  { id: 'article', name_vi: 'Mạo từ', description_vi: 'a/an/the', topics: ['gram-en-a1-articles-003'], example_wrong: 'She is teacher.', example_right: 'She is a teacher.' },
  { id: 'tense_form', name_vi: 'Thì', description_vi: '', topics: ['gram-en-a2-past-simple-006'], example_wrong: 'I go yesterday.', example_right: 'I went yesterday.' },
]

function attempt(over: Partial<Attempt>): Attempt {
  return { attempt_id: 'a', exercise_id: 'e', grading_status: 'graded', graded_by: 'rule', is_correct: false, score: 0, feedback: {}, error_types: ['article'],
    answer: { text: 'a apple' }, created_at: '2026-11-30T01:00:00Z', solution: { correct_answers: ['an apple'], explanation: '', source: {} },
    document_id: 'gram-en-a1-articles-003', prompt: { sentence: 'I eat ___ apple.' }, ...over }
}

test('nhóm lỗi: chỉ bài đã chấm và sai; ví dụ của chính người dùng; chủ đề luyện lại theo lỗi hay gặp nhất', () => {
  const history = [
    attempt({}),
    attempt({ attempt_id: 'b', is_correct: true, error_types: [] }),
    attempt({ attempt_id: 'c', grading_status: 'pending', solution: null, error_types: ['tense_form'] }), // bỏ qua
    attempt({ attempt_id: 'd', error_types: ['tense_form'], document_id: 'gram-en-b1-x', answer: { text: 'I go' } }),
    attempt({ attempt_id: 'e', error_types: ['tense_form'], document_id: 'gram-en-b1-x' }),
    attempt({ attempt_id: 'f', error_types: ['zzz'] }),
  ]
  const groups = groupErrors(history, TYPES, [{ error_type: 'article', count: 5 }])
  assert.deepEqual(groups.map((g) => [g.id, g.count]), [['article', 5], ['tense_form', 2], ['zzz', 1]])
  const tense = groups.find((g) => g.id === 'tense_form')!
  assert.equal(tense.practiceTopic, 'gram-en-b1-x') // theo bài làm của người dùng, không phải mặc định taxonomy
  assert.equal(tense.examples[0].answer, 'I go')
  assert.equal(groups[0].examples[0].prompt, 'I eat ___ apple.')
  assert.equal(groups[0].examples[0].correct, 'an apple')
  assert.equal(groups.find((g) => g.id === 'zzz')!.name, 'Lỗi khác') // loại lạ vẫn hiển thị, không lỗi, không lộ mã thô
  assert.equal(groupErrors([], TYPES, [{ error_type: 'article', count: 1 }])[0].practiceTopic, 'gram-en-a1-articles-003')
  assert.equal(lessonTitle([{ document_id: 'x', title: 'Tiêu đề', level: 'A1' }], 'x'), 'Tiêu đề')
  assert.equal(lessonTitle([], 'y'), 'y')
})

test('errorLabel: tên tiếng Việt theo ngôn ngữ; mã ngoài bảng (dữ liệu cũ) có tên dự phòng; không bao giờ hiện mã thô', () => {
  const names = { article: 'Mạo từ' }
  assert.equal(errorLabel(names, 'article'), 'Mạo từ')
  assert.equal(errorLabel(names, 'grammar'), 'Ngữ pháp')
  assert.equal(errorLabel(names, 'other'), 'Lỗi khác')
  assert.equal(errorLabel({}, 'zzz_unknown'), 'Lỗi khác')
})
