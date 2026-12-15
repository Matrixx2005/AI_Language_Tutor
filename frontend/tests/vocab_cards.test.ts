// Gộp thẻ từ vựng (src/lib/vocabCards.ts): không lặp từ, không lặp câu ví dụ khi còn câu khác.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mergeVocabCards } from '../src/lib/vocabCards.ts'

const card = (word: string, ...sentences: string[]) => ({
  word, ngsl_rank: 1, level: 'A1', level_note: '', pos: '', meaning_vi: '', common_mistake_vi: '', review_status: 'approved',
  box: 0, due_at: null, lapses: 0,
  examples: sentences.map((en) => ({ id: en, en, vi: '', source: 'Tatoeba', review_status: 'approved' })),
})
const view = (cards: ReturnType<typeof mergeVocabCards>) => cards.map((c) => [c.word, c.examples.map((e) => e.en)])

test('một từ chỉ có một thẻ, thẻ đến hạn đứng trước', () => {
  assert.deepEqual(view(mergeVocabCards([card('go', 'A')], [card('go', 'A'), card('be', 'B')])), [['go', ['A']], ['be', ['B']]])
})

test('câu ví dụ đã hiện ở thẻ trước thì bỏ ở thẻ sau', () => {
  assert.deepEqual(view(mergeVocabCards([card('can', 'A', 'B')], [card('go', 'A', 'C')])), [['can', ['A', 'B']], ['go', ['C']]])
})

test('thẻ chỉ có câu đã hiện vẫn giữ ví dụ', () => {
  assert.deepEqual(view(mergeVocabCards([card('can', 'A')], [card('go', 'A')])), [['can', ['A']], ['go', ['A']]])
})
