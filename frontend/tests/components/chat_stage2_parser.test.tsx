import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ChatTutorCards } from '../../src/components/ChatTutorCards'
import { parseTutorResponseCards } from '../../src/lib/chatCards'

afterEach(() => cleanup())

const SAMPLE_CONCEPT = [
  'Thì hiện tại hoàn thành dùng để nói về hành động đã xảy ra trong quá khứ nhưng còn liên quan đến hiện tại hoặc chưa rõ thời điểm.',
  'Cấu trúc: S + have/has + V3/ed',
  'Ví dụ:',
  '- I have finished my homework (Mình đã làm xong bài tập)',
  '- She has lived in Hanoi for 5 years (Cô ấy đã sống ở Hà Nội được 5 năm)',
  'Lỗi thường gặp: Sai: I have saw him yesterday -> Đúng: I saw him yesterday (có thời gian xác định quá khứ dùng quá khứ đơn)',
  'Tự kiểm tra: Chia động từ: He (visit) Da Nang twice.',
].join('\n')

const SAMPLE_QUICK_VOCAB = [
  'Từ "borrow" nghĩa là mượn đồ từ người khác để dùng tạm rồi trả lại.',
  'Ví dụ:',
  '- Can I borrow your pen? (Mình mượn bút của bạn được không?)',
].join('\n')

const SAMPLE_SENTENCE_CHECK = [
  'Câu đúng: She goes to school every day.',
  'Vì chủ ngữ She là ngôi thứ ba số ít ở thì hiện tại đơn nên động từ go phải thêm es thành goes.',
].join('\n')

const SAMPLE_COMPARE = [
  'Few dùng cho danh từ đếm được số nhiều, còn little dùng cho danh từ không đếm được.',
  'Ví dụ:',
  '- I have few friends here (Mình có rất ít bạn ở đây)',
  '- We have little time left (Chúng ta còn rất ít thời gian)',
].join('\n')

const SAMPLE_CHILD = [
  'Dùng "an" trước từ bắt đầu bằng âm u, e, o, a, i; dùng "a" cho các từ còn lại.',
  'Ví dụ:',
  '- an apple (một quả táo)',
  '- a cat (một con mèo)',
  'Tự kiểm tra: Điền a hoặc an: ___ orange.',
].join('\n')

describe('Giai đoạn 2 — Parser đọc mẫu trả lời plain-text 4 loại câu hỏi + trẻ em', () => {
  it('đọc đủ 5 mục cho câu hỏi khái niệm và không có thẻ rỗng', () => {
    const parsed = parseTutorResponseCards(SAMPLE_CONCEPT)
    expect(parsed.lead.length).toBe(1)
    expect(parsed.structure).toEqual(['S', 'have/has', 'V3/ed'])
    expect(parsed.examples).toHaveLength(2)
    expect(parsed.examples[0].en).toBe('I have finished my homework')
    expect(parsed.examples[0].vi).toBe('Mình đã làm xong bài tập')
    expect(parsed.mistakes).toHaveLength(1)
    expect(parsed.mistakes[0].wrong).toBe('I have saw him yesterday')
    expect(parsed.mistakes[0].right).toBe('I saw him yesterday')
    expect(parsed.quiz?.question).toContain('He (visit) Da Nang twice.')

    render(<ChatTutorCards messageId="m1" content={SAMPLE_CONCEPT} sources={[]} />)
    expect(screen.getByTestId('card-structure')).toBeTruthy()
    expect(screen.getByTestId('card-examples')).toBeTruthy()
    expect(screen.getByTestId('card-mistakes')).toBeTruthy()
    expect(screen.getByTestId('card-quiz')).toBeTruthy()
  })

  it('câu hỏi nhanh / từ vựng chỉ render lead + 1 ví dụ, KHÔNG render thẻ thừa', () => {
    const parsed = parseTutorResponseCards(SAMPLE_QUICK_VOCAB)
    expect(parsed.lead.length).toBe(1)
    expect(parsed.examples).toHaveLength(1)
    expect(parsed.structure).toHaveLength(0)
    expect(parsed.mistakes).toHaveLength(0)
    expect(parsed.quiz).toBeNull()

    render(<ChatTutorCards messageId="m2" content={SAMPLE_QUICK_VOCAB} sources={[]} />)
    expect(screen.getByTestId('card-examples')).toBeTruthy()
    expect(screen.queryByTestId('card-structure')).toBeNull()
    expect(screen.queryByTestId('card-mistakes')).toBeNull()
    expect(screen.queryByTestId('card-quiz')).toBeNull()
  })

  it('kiểm tra câu chỉ render lead 2 dòng, KHÔNG render bất kỳ thẻ mục phụ nào', () => {
    const parsed = parseTutorResponseCards(SAMPLE_SENTENCE_CHECK)
    expect(parsed.lead.length).toBe(2)
    expect(parsed.structure).toHaveLength(0)
    expect(parsed.examples).toHaveLength(0)
    expect(parsed.mistakes).toHaveLength(0)
    expect(parsed.quiz).toBeNull()

    render(<ChatTutorCards messageId="m3" content={SAMPLE_SENTENCE_CHECK} sources={[]} />)
    expect(screen.getByText(/She goes to school every day/)).toBeTruthy()
    expect(screen.queryByTestId('card-structure')).toBeNull()
    expect(screen.queryByTestId('card-examples')).toBeNull()
    expect(screen.queryByTestId('card-mistakes')).toBeNull()
    expect(screen.queryByTestId('card-quiz')).toBeNull()
  })

  it('so sánh chỉ render lead + 2 ví dụ đối lập, KHÔNG render thẻ thừa', () => {
    const parsed = parseTutorResponseCards(SAMPLE_COMPARE)
    expect(parsed.lead.length).toBe(1)
    expect(parsed.examples).toHaveLength(2)
    expect(parsed.structure).toHaveLength(0)
    expect(parsed.mistakes).toHaveLength(0)
    expect(parsed.quiz).toBeNull()

    render(<ChatTutorCards messageId="m4" content={SAMPLE_COMPARE} sources={[]} />)
    expect(screen.getByTestId('card-examples')).toBeTruthy()
    expect(screen.queryByTestId('card-structure')).toBeNull()
    expect(screen.queryByTestId('card-mistakes')).toBeNull()
    expect(screen.queryByTestId('card-quiz')).toBeNull()
  })

  it('chế độ trẻ em render tối đa 3 mục (lead + Ví dụ + Tự kiểm tra)', () => {
    const parsed = parseTutorResponseCards(SAMPLE_CHILD)
    expect(parsed.lead.length).toBe(1)
    expect(parsed.examples).toHaveLength(2)
    expect(parsed.quiz?.question).toContain('orange')
    expect(parsed.structure).toHaveLength(0)
    expect(parsed.mistakes).toHaveLength(0)

    render(<ChatTutorCards messageId="m5" content={SAMPLE_CHILD} sources={[]} />)
    expect(screen.getByTestId('card-examples')).toBeTruthy()
    expect(screen.getByTestId('card-quiz')).toBeTruthy()
    expect(screen.queryByTestId('card-structure')).toBeNull()
    expect(screen.queryByTestId('card-mistakes')).toBeNull()
  })

  it('chặn không hiển thị JSON thô bị cắt dở từ analyze_text ra bong bóng chat', () => {
    const brokenJson = '{\n"sentences": [\n{\n"sentence": "i will play football tomorrow",\n"is_correct": false,\n"errors": [\n{'
    const parsed = parseTutorResponseCards(brokenJson)
    expect(parsed.lead).toHaveLength(1)
    expect(parsed.lead[0].map((x) => x.text).join('')).toContain('gián đoạn')

    render(<ChatTutorCards messageId="m6" content={brokenJson} sources={[]} />)
    expect(screen.getByText(/bị gián đoạn/i)).toBeTruthy()
    expect(screen.queryByText(/"sentences"/)).toBeNull()
  })
})
