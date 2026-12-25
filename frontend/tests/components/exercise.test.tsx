// A7: component bài tập — escape nội dung API, phím tắt, reorder, đáp án chỉ sau khi chấm.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { ExerciseRunner } from '../../src/components/ExerciseRunner'
import { ResultPanel } from '../../src/components/ResultPanel'
import type { Attempt, Exercise } from '../../src/types'

afterEach(cleanup)

const base = { language_code: 'en', level_code: 'A2', document_id: 'gram-en-a2-past-simple-006', topic: 'past simple', review_status: 'unreviewed' }

function ex(type: Exercise['exercise_type'], prompt: Exercise['prompt']): Exercise {
  return { ...base, exercise_id: `ex-${type}`, exercise_type: type, prompt }
}

const graded: Attempt = {
  attempt_id: 'a1', exercise_id: 'ex-mcq', grading_status: 'graded', graded_by: 'rule', is_correct: false, score: 0,
  feedback: { feedback_vi: 'Chưa đúng.' }, error_types: ['tense_form'], answer: { text: 'go' }, created_at: '2026-11-30T00:00:00Z',
  solution: { correct_answers: ['went'], explanation: 'Quá khứ của go là went.', source: { title: 'Thì quá khứ đơn' } },
  stars_earned: 0, review: { box_before: null, box: 1, due_at: null, completed: false, lapses: 0 },
}

describe('ExerciseRunner', () => {
  it('hiển thị đề từ API dạng CHỮ, không tạo phần tử HTML', () => {
    const evil = '<img src=x onerror="alert(1)"><script>alert(2)</script>'
    const { container } = render(<ExerciseRunner exercise={ex('mcq', { question: evil, options: ['<b>go</b>', 'went'] })} onSubmit={() => {}} />)
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('script')).toBeNull()
    expect(container.querySelector('b')).toBeNull()
    expect(screen.getByText(evil)).toBeTruthy()
    expect(screen.getByText('<b>go</b>')).toBeTruthy()
  })

  it('trắc nghiệm: phím 2 chọn phương án thứ hai, Nộp gửi đúng chuỗi', () => {
    const onSubmit = vi.fn()
    render(<ExerciseRunner exercise={ex('mcq', { question: 'Yesterday I ___ home.', options: ['go', 'went', 'gone'] })} onSubmit={onSubmit} />)
    const submit = screen.getByRole('button', { name: /^Kiểm tra$/ }) as HTMLButtonElement
    expect(submit.disabled).toBe(true)
    fireEvent.keyDown(window, { key: '2' })
    expect(screen.getByRole('radio', { name: /went/ }).getAttribute('aria-checked')).toBe('true')
    fireEvent.click(submit)
    expect(onSubmit).toHaveBeenCalledWith('went')
  })

  it('sắp xếp câu: bấm từ theo thứ tự, chỉ nộp được khi dùng hết từ', () => {
    const onSubmit = vi.fn()
    render(<ExerciseRunner exercise={ex('reorder', { tokens: ['apple', 'She', '.', 'an', 'eats'] })} onSubmit={onSubmit} />)
    for (const word of ['She', 'eats', 'an', 'apple']) fireEvent.click(screen.getByRole('button', { name: word }))
    expect((screen.getByRole('button', { name: /^Kiểm tra$/ }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: '.' }))
    fireEvent.click(screen.getByRole('button', { name: /^Kiểm tra$/ }))
    expect(onSubmit).toHaveBeenCalledWith('She eats an apple.')
  })

  it('dịch: Enter trong ô nhập nộp bài; 5 dạng đều hiển thị', () => {
    const onSubmit = vi.fn()
    render(<ExerciseRunner exercise={ex('translate_vi_en', { source_vi: 'Tôi đã đi chợ.' })} onSubmit={onSubmit} />)
    const box = screen.getByLabelText('Bản dịch tiếng Anh')
    fireEvent.change(box, { target: { value: 'I went to the market.' } })
    fireEvent.keyDown(box, { key: 'Enter' })
    expect(onSubmit).toHaveBeenCalledWith('I went to the market.')
    cleanup()
    render(<ExerciseRunner exercise={ex('cloze', { sentence: 'She ___ home.' })} onSubmit={() => {}} />)
    expect(screen.getByLabelText('Từ còn thiếu')).toBeTruthy()
    cleanup()
    render(<ExerciseRunner exercise={ex('error_correction', { sentence: 'She go home.' })} onSubmit={() => {}} />)
    expect(screen.getByLabelText('Câu đã sửa')).toBeTruthy()
  })
})

describe('ResultPanel', () => {
  it('bài PENDING không bao giờ hiện đáp án/giải thích, kể cả khi dữ liệu có solution', () => {
    render(<ResultPanel attempt={{ ...graded, grading_status: 'pending', is_correct: null }} pending={{ nextInSeconds: 5, autoTriesLeft: 3, checking: false }} />)
    expect(screen.queryByTestId('solution')).toBeNull()
    expect(screen.queryByText(/went/)).toBeNull()
    expect(screen.queryByText(/Quá khứ của go/)).toBeNull()
    expect(screen.getByText(/đang chờ chấm/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Hỏi gia sư/ })).toBeNull()
  })

  it('bài đã chấm: đáp án, giải thích, loại lỗi (tên tiếng Việt), hộp ôn, hỏi gia sư', () => {
    const ask = vi.fn()
    render(<ResultPanel attempt={graded} errorNames={{ tense_form: 'Thì động từ' }} onAskTutor={ask} onNext={() => {}} />)
    expect(screen.getByTestId('solution').textContent).toContain('went')
    expect(screen.getByText('Thì động từ')).toBeTruthy()
    expect(screen.getByText(/thêm vào ôn tập \(hộp 1\/5\)/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Hỏi gia sư/ }))
    expect(ask).toHaveBeenCalled()
  })

  it('câu trả lời của người học chứa HTML vẫn hiển thị dạng chữ; sao khi đúng lần đầu', () => {
    const { container } = render(<ResultPanel attempt={{ ...graded, is_correct: true, score: 1, stars_earned: 3, answer: { text: '<script>x</script>' } }} />)
    expect(container.querySelector('script')).toBeNull()
    expect(screen.getByText('<script>x</script>')).toBeTruthy()
    expect(screen.getByText('+3 sao')).toBeTruthy()
  })
})

describe('FeedbackButtons trong ResultPanel', () => {
  it('chỉ hiện khi đã chấm; bài pending không có nút phản hồi', () => {
    render(<ResultPanel attempt={graded} />)
    expect(screen.getByRole('button', { name: 'Hữu ích' })).toBeTruthy()
    cleanup()
    render(<ResultPanel attempt={{ ...graded, grading_status: 'pending' }} />)
    expect(screen.queryByRole('button', { name: 'Hữu ích' })).toBeNull()
  })
})
