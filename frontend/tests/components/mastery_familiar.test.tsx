// Tuần 15 (C3 — sau đăng ký): chủ đề làm ít bài hiện "Đang làm quen" thay cho phần trăm. Dữ liệu giả, không mạng.
import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen, within } from '@testing-library/react'
import { MasteryList } from '../../src/components/Charts'
import { COPY } from '../../src/copy/vi'
import { buildLearnPath } from '../../src/lib/learnPath'
import { isGettingFamiliar } from '../../src/lib/progress'
import type { MasteryItem } from '../../src/types'

afterEach(cleanup)

const NEW_TOPIC: MasteryItem = {
  document_id: 'gram-en-a1-be-001', title: 'Động từ to be', level: 'A1', mastery: 0.405,
  attempts: 1, mastery_confidence: 0.25, getting_familiar: true,
}
const KNOWN_TOPIC: MasteryItem = {
  document_id: 'gram-en-a1-plural-001', title: 'Danh từ số nhiều', level: 'A1', mastery: 0.62,
  attempts: 5, mastery_confidence: 0.625, getting_familiar: false,
}

describe('Tuần 15 — nhãn "Đang làm quen"', () => {
  it('hiện "Đang làm quen" và KHÔNG hiện phần trăm khi máy chủ báo getting_familiar', () => {
    render(<MasteryList items={[NEW_TOPIC, KNOWN_TOPIC]} />)
    const familiar = screen.getByTestId('mastery-familiar')
    expect(within(familiar).getByText(COPY.MASTERY_GETTING_FAMILIAR)).toBeTruthy()
    expect(familiar.textContent).not.toMatch(/\d+%/)
    expect(screen.getByText('62%')).toBeTruthy() // chủ đề đã làm đủ bài vẫn hiện phần trăm như cũ
    expect(screen.getAllByText(COPY.MASTERY_GETTING_FAMILIAR)).toHaveLength(1)
  })

  it('máy chủ cũ chưa gửi trường mới → giữ nguyên cách hiển thị phần trăm', () => {
    const legacy = { document_id: 'd', title: 'Chủ đề', level: 'A1', mastery: 0.5 }
    expect(isGettingFamiliar(legacy)).toBe(false)
    render(<MasteryList items={[legacy]} />)
    expect(screen.getByText('50%')).toBeTruthy()
    expect(screen.queryByText(COPY.MASTERY_GETTING_FAMILIAR)).toBeNull()
  })

  it('đường học gắn cờ familiar đúng chủ đề', () => {
    const lessons = [NEW_TOPIC, KNOWN_TOPIC].map((m) => ({ document_id: m.document_id, title: m.title, level: m.level }))
    const [level] = buildLearnPath(lessons, [NEW_TOPIC, KNOWN_TOPIC], [])
    expect(level.items.find((i) => i.id === NEW_TOPIC.document_id)?.familiar).toBe(true)
    expect(level.items.find((i) => i.id === KNOWN_TOPIC.document_id)?.familiar).toBeUndefined()
  })

  it('câu chữ mới không có từ tiêu cực', () => {
    for (const text of [COPY.MASTERY_GETTING_FAMILIAR, COPY.MASTERY_GETTING_FAMILIAR_HINT]) {
      expect(text).not.toMatch(/(^|[^\p{L}])(sai|kém|yếu|tệ|dở|dốt)(?![\p{L}])/iu)
    }
  })
})
