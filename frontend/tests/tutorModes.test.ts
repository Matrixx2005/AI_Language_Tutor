import assert from 'node:assert/strict'
import test from 'node:test'
import { QUICK_TUTOR_MODES, confidenceLabelVi, mascotEventForChat, splitHighlightSpan } from '../src/lib/tutorModes.ts'
import type { TextAnalysisResult } from '../src/types.ts'

test('QUICK_TUTOR_MODES có đủ 5 chế độ chọn nhanh với giới hạn analyze_text 600 ký tự', () => {
  assert.deepEqual(
    QUICK_TUTOR_MODES.map((m) => m.id),
    ['explain', 'analyze_text', 'vocab', 'compare', 'check_translation'],
  )
  const analyze = QUICK_TUTOR_MODES.find((m) => m.id === 'analyze_text')
  assert.equal(analyze?.maxChars, 600)
})

test('splitHighlightSpan tách đoạn sai an toàn (không HTML) và giữ nguyên khi không khớp', () => {
  const segs = splitHighlightSpan('She is teacher.', 'teacher')
  assert.deepEqual(segs, [
    { text: 'She is ', wrong: false },
    { text: 'teacher', wrong: true },
    { text: '.', wrong: false },
  ])
  assert.deepEqual(splitHighlightSpan('She is a teacher.', 'missing'), [{ text: 'She is a teacher.', wrong: false }])
})

test('mascotEventForChat: thinking khi gửi, answer_correct khi toàn đúng, answer_wrong khi có lỗi', () => {
  assert.equal(mascotEventForChat(true, null), 'thinking')
  const allOk: TextAnalysisResult = {
    sentences: [{ sentence: 'I like tea.', is_correct: true, errors: [], corrected_sentence: null, note_vi: 'Câu này đúng.' }],
    strengths_vi: ['Rõ ràng'],
    cefr_estimate: { level: 'A1', confidence: 'low', disclaimer_vi: 'Ước lượng' },
    related_lesson_citations: [],
    self_check_question: 'Viết thêm 1 câu?',
  }
  assert.equal(mascotEventForChat(false, allOk), 'answer_correct')
  const withErr: TextAnalysisResult = {
    ...allOk,
    sentences: [{ sentence: 'I likes tea.', is_correct: false, errors: [{ wrong_span: 'likes', error_type: 'subject_verb_agreement', correction: 'like', explanation_vi: 'Ngôi I dùng like.' }], corrected_sentence: 'I like tea.', note_vi: '' }],
  }
  assert.equal(mascotEventForChat(false, withErr), 'answer_wrong')
  assert.equal(confidenceLabelVi('low'), 'Thấp')
  assert.equal(confidenceLabelVi('medium'), 'Vừa')
  assert.equal(confidenceLabelVi('high'), 'Cao')
})
