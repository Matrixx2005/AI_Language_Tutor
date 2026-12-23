// Bố cục phòng thi: tách đoạn văn khỏi câu hỏi, gom Phần, tô sáng chỗ trống (hàm thuần).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { blankNumber, layoutExam, optionLetter, paragraphs, passageBits, sectionOf, splitPrompt } from '../src/lib/examLayout.ts'

const STORY = 'Hugo is a student. He has English class on Monday.\n\nHe works on Tuesday. He takes the train to work.'
const read = (q: string) => `Read the text.\n\n${STORY}\n\nQuestion: ${q}`
const CLOZE = 'Sunee and Chet (16) ___ married. They live (17) ___ an apartment.'
const gap = (n: number) => `Read the text.\n\n${CLOZE}\n\nChoose the correct word for space (${n}).`

test('splitPrompt: lời dẫn, đoạn văn nhiều đoạn, bỏ nhãn "Question:"', () => {
  assert.deepEqual(splitPrompt(read('Who is Luis?')), { instruction: 'Read the text.', passage: STORY, question: 'Who is Luis?' })
  assert.deepEqual(splitPrompt('His name ___ Matt.'), { instruction: '', passage: '', question: 'His name ___ Matt.' })
  // Không có lời dẫn: khối đầu là đoạn văn.
  assert.equal(splitPrompt(`${STORY}\n\nQuestion: Where?`).passage, STORY)
  // Dòng trống có dấu cách, xuống dòng kiểu Windows vẫn tách đúng.
  assert.equal(splitPrompt('Read the text.\r\n \r\nA long text.\r\n\r\nQ?').question, 'Q?')
})

test('layoutExam: gom câu lẻ, đọc hiểu, điền từ thành từng Phần theo thứ tự đề', () => {
  const prompts = ['His name ___ Matt.', 'I ___ an orange.', read('When?'), read('How?'), gap(16), gap(17)]
  const { parts, sections } = layoutExam(prompts)
  assert.deepEqual(sections.map((s) => [s.kind, s.start, s.end]), [['single', 0, 1], ['reading', 2, 3], ['cloze', 4, 5]])
  assert.equal(sections[1].passage, STORY)
  assert.equal(sections[1].instruction, 'Read the text.')
  assert.equal(parts[3].question, 'How?')
  assert.equal(parts[0].question, 'His name ___ Matt.')
  assert.equal(sectionOf(sections, 4), 2)
  assert.equal(sectionOf(sections, 99), 0)
})

test('layoutExam: một câu có dòng trống nhưng đoạn đầu ngắn thì giữ nguyên đề bài', () => {
  const lone = 'Look at the sign.\n\nNo parking here.\n\nWhat does it mean?'
  const { parts, sections } = layoutExam(['A ___ b.', lone])
  assert.equal(parts[1].passage, '')
  assert.equal(parts[1].question, lone)
  assert.deepEqual(sections.map((s) => s.kind), ['single'])
})

test('layoutExam: làm lại câu chưa đúng chỉ còn một câu đọc hiểu, đoạn văn dài vẫn được tách', () => {
  const long = `Read the text.\n\n${'Spirit bears are rare. '.repeat(10).trim()}\n\nQuestion: Why?`
  const { parts, sections } = layoutExam([long])
  assert.equal(parts[0].question, 'Why?')
  assert.equal(sections[0].kind, 'reading')
})

test('layoutExam: hai đoạn văn khác nhau liền nhau là hai Phần', () => {
  const other = 'Read the text.\n\nAnother story about a bear and a river.\n\nQuestion: Where?'
  const { sections } = layoutExam([read('A?'), read('B?'), other, other])
  assert.deepEqual(sections.map((s) => [s.start, s.end]), [[0, 1], [2, 3]])
  assert.deepEqual(layoutExam([]).sections, [])
})

test('chỗ trống: lấy số câu hỏi tới và cắt đoạn văn để tô sáng', () => {
  assert.equal(blankNumber('Choose the correct word for space (17).'), '17')
  assert.equal(blankNumber('Who is Luis?'), '')
  assert.deepEqual(passageBits(CLOZE), [
    { text: 'Sunee and Chet ', blank: '' }, { text: '(16) ___', blank: '16' },
    { text: ' married. They live ', blank: '' }, { text: '(17) ___', blank: '17' }, { text: ' an apartment.', blank: '' },
  ])
  assert.deepEqual(passageBits('No gaps.'), [{ text: 'No gaps.', blank: '' }])
  // Nhận dạng Phần điền từ ngay trước đó không được làm mất chỗ trống đầu tiên (regex /g dùng chung giữ lastIndex).
  layoutExam([gap(16), gap(17)])
  assert.equal(passageBits(CLOZE).filter((b) => b.blank).map((b) => b.blank).join(), '16,17')
  assert.deepEqual(paragraphs(STORY), ['Hugo is a student. He has English class on Monday.', 'He works on Tuesday. He takes the train to work.'])
  assert.equal(optionLetter(0), 'A')
  assert.equal(optionLetter(3), 'D')
})
