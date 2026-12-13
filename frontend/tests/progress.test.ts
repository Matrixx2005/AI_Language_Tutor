// A3/A4: định dạng tiến bộ, nhóm lỗi từ lịch sử của chính người dùng.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { barHeights, clampGoal, distinctStepTitles, goalText, groupErrors, humanizeLessonCodes, lessonTitle, masteryLabel, percent, safeLessonTitle, shortDate, streakText, errorLabel, uniqueAnswers } from '../src/lib/progress.ts'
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
    attempt({ attempt_id: 'b', exercise_id: 'e2', is_correct: true, error_types: [] }),
    attempt({ attempt_id: 'c', exercise_id: 'e3', grading_status: 'pending', solution: null, error_types: ['tense_form'] }), // bỏ qua
    attempt({ attempt_id: 'd', exercise_id: 'e4', error_types: ['tense_form'], document_id: 'gram-en-b1-x', answer: { text: 'I go' } }),
    attempt({ attempt_id: 'e', exercise_id: 'e5', error_types: ['tense_form'], document_id: 'gram-en-b1-x' }),
    attempt({ attempt_id: 'f', exercise_id: 'e6', error_types: ['zzz'] }),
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
  assert.equal(lessonTitle([], 'gram-en-a1-be-001'), '') // chưa có tên → rỗng, nơi gọi dùng tên khác; không lộ mã bài
})

test('errorLabel: tên tiếng Việt theo ngôn ngữ; mã ngoài bảng (dữ liệu cũ) có tên dự phòng; không bao giờ hiện mã thô', () => {
  const names = { article: 'Mạo từ' }
  assert.equal(errorLabel(names, 'article'), 'Mạo từ')
  assert.equal(errorLabel(names, 'grammar'), 'Ngữ pháp')
  assert.equal(errorLabel(names, 'other'), 'Lỗi khác')
  assert.equal(errorLabel({}, 'zzz_unknown'), 'Lỗi khác')
})

test('Lỗi của tôi: mỗi bài chỉ tính 1 lần cho mỗi loại lỗi (thử lại không cộng); có số máy chủ thì dùng đúng số đó', () => {
  const history = [
    attempt({ attempt_id: 'r3', exercise_id: 'ex1', answer: { text: 'lần 3' } }),
    attempt({ attempt_id: 'r2', exercise_id: 'ex1', answer: { text: 'lần 2' } }),
    attempt({ attempt_id: 'r1', exercise_id: 'ex1', answer: { text: 'lần 1' } }),
    attempt({ attempt_id: 'x1', exercise_id: 'ex2' }),
  ]
  const g = groupErrors(history, TYPES, [])[0]
  assert.equal(g.count, 2) // ex1 (3 lần thử) + ex2
  assert.deepEqual(g.examples.map((e) => e.answer), ['lần 3', 'a apple']) // không lặp ví dụ của cùng một bài
  // Trang Tiến bộ hiện số máy chủ (30 ngày) → Lỗi của tôi hiện đúng số đó, kể cả khi nhỏ hơn số đếm từ lịch sử.
  assert.equal(groupErrors(history, TYPES, [{ error_type: 'article', count: 1 }])[0].count, 1)
})

test('loại lỗi có ví dụ chung là "-" thì không hiện ví dụ chung', () => {
  const other: ErrorTypeInfo = { id: 'other', name_vi: 'Lỗi khác', description_vi: '', topics: [], example_wrong: '-', example_right: '-' }
  const g = groupErrors([attempt({ error_types: ['other'] })], [...TYPES, other], [])
  assert.equal(g.find((x) => x.id === 'other')!.example, null)
  assert.deepEqual(groupErrors([attempt({})], TYPES, [])[0].example, { wrong: 'She is teacher.', right: 'She is a teacher.' })
})

test('đáp án đúng: bỏ đáp án trùng chỉ khác dấu câu/khoảng trắng', () => {
  assert.deepEqual(uniqueAnswers(['She is a teacher.', 'She is a teacher', 'she is a teacher !', 'He is a teacher.']), ['She is a teacher.', 'He is a teacher.'])
  assert.deepEqual(uniqueAnswers(['Did you go home?', 'Did you go home?.']), ['Did you go home?'])
  assert.deepEqual(uniqueAnswers(['an', ' an ', '']), ['an'])
})

test('mã bài học trong lời giải / câu trả lời gia sư đổi sang tên bài', () => {
  const titles = { 'gram-en-a1-be-001': 'The verb be: am, is, and are' }
  const exp = "Dùng 'is' với chủ ngữ số ít như 'she'. (Bài: gram-en-a1-be-001)"
  assert.equal(humanizeLessonCodes(exp, titles), "Dùng 'is' với chủ ngữ số ít như 'she'. (Bài: The verb be: am, is, and are)")
  assert.equal(humanizeLessonCodes(exp, titles, true), "Dùng 'is' với chủ ngữ số ít như 'she'.") // đã có dòng "Bài học liên quan"
  assert.equal(humanizeLessonCodes(exp, {}), "Dùng 'is' với chủ ngữ số ít như 'she'.") // không biết tên → bỏ, không lộ mã
  assert.equal(humanizeLessonCodes('Xem lại gram-en-a2-past-simple-006 nhé.', {}), 'Xem lại bài học liên quan nhé.')
  assert.equal(humanizeLessonCodes('well-known a-b-c', {}), 'well-known a-b-c') // chữ thường không bị đổi
  assert.equal(safeLessonTitle('gram-en-a1-be-001'), 'Bài học')
  assert.equal(safeLessonTitle('A, an, and the'), 'A, an, and the')
})

test('Bài hôm nay: bước trùng tên được đánh số; mã loại lỗi đổi sang tên tiếng Việt', () => {
  const out = distinctStepTitles(['Bài luyện: modal verbs', 'Ôn lại: tense_form', 'Bài luyện: modal verbs', 'Nghe chép (A1)', 'Ôn lại: grammar'], { tense_form: 'Thì động từ' })
  assert.deepEqual(out, ['Bài luyện: modal verbs · bài 1', 'Ôn lại: Thì động từ', 'Bài luyện: modal verbs · bài 2', 'Nghe chép (A1)', 'Ôn lại: Ngữ pháp'])
})
