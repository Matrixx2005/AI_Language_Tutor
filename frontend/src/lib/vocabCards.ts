/** Gộp thẻ từ vựng đến hạn + thẻ mới cho một lượt học (thuần, test được). */
import type { VocabCard } from '../types'

/**
 * Mỗi từ một thẻ (thẻ đến hạn đứng trước). Nhiều từ dùng chung câu ví dụ ("I could do it." cho cả "I", "could", "do"):
 * câu đã hiện ở thẻ trước thì bỏ ở thẻ sau, trừ khi thẻ đó không còn câu nào khác.
 */
export function mergeVocabCards(due: VocabCard[], fresh: VocabCard[]): VocabCard[] {
  const words = new Set<string>()
  const shown = new Set<string>()
  const merged: VocabCard[] = []
  for (const card of [...due, ...fresh]) {
    if (words.has(card.word)) continue
    words.add(card.word)
    const unseen = card.examples.filter((ex) => !shown.has(ex.en))
    const examples = unseen.length > 0 ? unseen : card.examples
    for (const ex of examples) shown.add(ex.en)
    merged.push({ ...card, examples })
  }
  return merged
}
