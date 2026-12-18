// Phần thuần của trang Từ vựng (src/lib/vocab.ts).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { filterWords, groupSets, mergeMissed, nextReviewLabel, shuffle } from '../src/lib/vocab.ts'
import type { VocabSetSummary, VocabWordRow } from '../src/types'

const word = (over: Partial<VocabWordRow>): VocabWordRow => ({
  word: 'ticket', pos: 'noun', level: 'A1', meaning_vi: 'vé', common_mistake_vi: '', example: null,
  status: 'learning', hard: false, own: false, box: 1, due_at: null, due_today: false, lapses: 0, ...over,
})

test('nhãn ngày ôn lại', () => {
  const now = new Date(2026, 11, 17, 20, 0)
  const at = (day: number) => new Date(2026, 11, day, 0, 0).toISOString()
  assert.equal(nextReviewLabel(word({ status: 'new' }), now), '')
  assert.equal(nextReviewLabel(word({ due_at: at(17), due_today: true }), now), 'Ôn hôm nay')
  assert.equal(nextReviewLabel(word({ due_at: at(18) }), now), 'Ôn ngày mai')
  assert.equal(nextReviewLabel(word({ due_at: at(21) }), now), 'Ôn sau 4 ngày')
  assert.equal(nextReviewLabel(word({ status: 'mastered' }), now), 'Đã học xong')
})

test('lọc từ của tôi', () => {
  const words = [word({ word: 'a', hard: true }), word({ word: 'b', status: 'mastered' }), word({ word: 'c', status: 'new', own: true })]
  const names = (f: Parameters<typeof filterWords>[1]) => filterWords(words, f).map((w) => w.word).join('')
  assert.deepEqual([names('all'), names('learning'), names('mastered'), names('hard'), names('own')], ['abc', 'a', 'b', 'a', 'c'])
})

test('nhóm bộ từ giữ thứ tự máy chủ trả về', () => {
  const sets = ['kids', 'topic', 'kids'].map((kind, i) => ({ id: String(i), kind }) as VocabSetSummary)
  assert.deepEqual(groupSets(sets).map((g) => [g.title, g.sets.length]), [['Cho các bạn nhỏ', 2], ['Theo chủ đề', 1]])
})

test('xáo trộn giữ đủ phần tử và không đổi mảng gốc', () => {
  const src = [1, 2, 3, 4, 5]
  assert.deepEqual([...shuffle(src)].sort(), src)
  assert.deepEqual(shuffle(src, () => 0), [2, 3, 4, 5, 1])
  assert.deepEqual(src, [1, 2, 3, 4, 5])
})

test('từ chưa đúng ở nhiều lượt chỉ hiện một lần, theo trạng thái mới nhất', () => {
  const merged = mergeMissed([word({ word: 'airport', box: 1 }), word({})], [word({ word: 'airport', box: 2 })])
  assert.deepEqual(merged.map((w) => [w.word, w.box]), [['airport', 2], ['ticket', 1]])
})
