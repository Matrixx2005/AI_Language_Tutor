import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api } from '../../src/api/client'
import { ChatTutorCards } from '../../src/components/ChatTutorCards'
import { COMPOSER_MAX_ROWS, composerRows } from '../../src/lib/chat'
import { CHAT_SCALE_STORAGE_KEY, isSourceQuery, parseTutorResponseCards } from '../../src/lib/chatCards'
import { ChatPage } from '../../src/pages/ChatPage'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  window.localStorage.clear()
})

const FULL_REPLY = `Quy tắc: Dùng thì hiện tại đơn cho thói quen hằng ngày.

Cấu trúc: S + V(s/es) + O

Ví dụ:
- She **plays** football every day. — Cô ấy chơi bóng đá mỗi ngày.

Lỗi thường gặp:
- She play football -> She plays football (Chủ ngữ She cần thêm s)

Tự kiểm tra:
Chọn câu đúng:
A. He go to school.
B. He goes to school.
Đáp án: B`

describe('Giai đoạn 1 — Giao diện Chat khối xếp & nguồn ẩn mặc định', () => {
  it('parser tách đủ 4 thẻ khi có dữ liệu và KHÔNG render thẻ rỗng khi thiếu mục', () => {
    const parsed = parseTutorResponseCards(FULL_REPLY)
    expect(parsed.lead.length).toBeGreaterThan(0)
    expect(parsed.structure).toEqual(['S', 'V(s/es)', 'O'])
    expect(parsed.examples).toHaveLength(1)
    expect(parsed.mistakes).toHaveLength(1)
    expect(parsed.quiz?.options).toHaveLength(2)

    const { container, unmount } = render(
      <ChatTutorCards
        messageId="m1"
        content={FULL_REPLY}
        sources={[{ document_id: 'gram-en-a1-present-simple-002', title: 'Present simple', level: 'A1' }]}
      />,
    )
    expect(screen.getByTestId('card-structure')).toBeTruthy()
    expect(screen.getByTestId('card-examples')).toBeTruthy()
    expect(screen.getByTestId('card-mistakes')).toBeTruthy()
    expect(screen.getByTestId('card-quiz')).toBeTruthy()
    // Từ khóa **plays** được tô nền <mark>
    expect(container.querySelector('mark')?.textContent).toBe('plays')
    // Tự kiểm tra: chọn sai -> phản hồi nhẹ nhàng, chọn đúng -> Chính xác
    fireEvent.click(screen.getByRole('button', { name: 'He go to school.' }))
    expect(screen.getByText(/Gần đúng rồi, thử lại nhé/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'He goes to school.' }))
    expect(screen.getByText(/Chính xác!/)).toBeTruthy()
    unmount()

    // Câu trả lời ngắn chỉ có lead -> KHÔNG render bất kỳ thẻ rỗng nào
    render(<ChatTutorCards messageId="m2" content="Chào bạn, mình sẵn sàng giúp!" sources={[]} />)
    expect(screen.queryByTestId('card-structure')).toBeNull()
    expect(screen.queryByTestId('card-examples')).toBeNull()
    expect(screen.queryByTestId('card-mistakes')).toBeNull()
    expect(screen.queryByTestId('card-quiz')).toBeNull()
  })

  it('nguồn ẩn mặc định, mở/đóng được với aria-expanded, và ẩn luôn nút khi không có nguồn', () => {
    const { unmount } = render(
      <ChatTutorCards
        messageId="m-src"
        content="Dùng 'an' trước âm nguyên âm."
        sources={[{ document_id: 'gram-en-a1-articles-003', title: 'A, an, and the', level: 'A1' }]}
      />,
    )
    // Mặc định ẩn khối nguồn
    expect(screen.queryByTestId('sources-panel')).toBeNull()
    const btn = screen.getByTestId('toggle-sources-btn')
    expect(btn.getAttribute('aria-expanded')).toBe('false')
    expect(btn.textContent).toContain('Xem nguồn')

    // Bấm mở -> hiện khối nguồn + aria-expanded=true
    fireEvent.click(btn)
    expect(screen.getByTestId('sources-panel')).toBeTruthy()
    expect(screen.getByText(/Mình lấy thông tin từ/)).toBeTruthy()
    expect(screen.getByText(/A, an, and the · A1/)).toBeTruthy()
    expect(btn.getAttribute('aria-expanded')).toBe('true')
    expect(btn.textContent).toContain('Ẩn nguồn')

    // Bấm lại -> ẩn
    fireEvent.click(btn)
    expect(screen.queryByTestId('sources-panel')).toBeNull()
    expect(btn.getAttribute('aria-expanded')).toBe('false')
    unmount()

    // Không có nguồn -> ẩn luôn nút Xem nguồn
    render(<ChatTutorCards messageId="m-nosrc" content="Chào bạn!" sources={[]} />)
    expect(screen.queryByTestId('toggle-sources-btn')).toBeNull()
    expect(screen.queryByTestId('sources-panel')).toBeNull()
  })

  it('ChatPage: đổi cỡ chữ A-/A+ lưu localStorage, chọn chế độ ánh xạ đúng tutor_mode, hỏi nguồn không gọi LLM và dedupe gửi', async () => {
    expect(isSourceQuery('nguồn ở đâu?')).toBe(true)
    expect(isSourceQuery('sao bạn biết')).toBe(true)
    expect(isSourceQuery('Khi nào dùng present perfect?')).toBe(false)

    vi.spyOn(api, 'getMyProfile').mockResolvedValue({ current_level_code: 'A2' } as never)
    vi.spyOn(api, 'getRagConfig').mockResolvedValue({ default_mode: 'hybrid', modes: ['hybrid', 'dense'] } as never)
    vi.spyOn(api, 'chatQuickReplies').mockResolvedValue({ tutor_mode: 'free_chat', quick_replies: [] })
    vi.spyOn(api, 'listChatSessions').mockResolvedValue([{ session_id: 's1', title: 'Phiên 1', created_at: '', updated_at: '' }])
    vi.spyOn(api, 'listChatMessages').mockResolvedValue([
      {
        message_id: 'a1',
        role: 'assistant',
        status: 'ok',
        content: 'Dùng "an" trước âm nguyên âm.',
        sources: [{ document_id: 'gram-en-a1-articles-003', title: 'A, an, and the', level: 'A1' }],
        created_at: '',
      } as never,
    ])

    let resolveSend: ((v: unknown) => void) | null = null
    const sendSpy = vi.spyOn(api, 'sendChatMessage').mockImplementation(
      () => new Promise((resolve) => { resolveSend = resolve }) as never,
    )

    render(
      <MemoryRouter initialEntries={['/chat']}>
        <ChatPage />
      </MemoryRouter>,
    )

    await screen.findByText(/ · trình độ A2/)
    await screen.findByText(/Dùng "an" trước âm nguyên âm\./)
    // Người học không thấy ô chọn kỹ thuật (hybrid/dense); máy tự chọn cách trả lời.
    expect(screen.queryByLabelText('Chế độ trả lời')).toBeNull()

    // 1) Đổi cỡ chữ A+ -> lưu 1.1 vào localStorage & cập nhật --chat-scale
    fireEvent.click(screen.getByRole('button', { name: 'Tăng cỡ chữ' }))
    expect(window.localStorage.getItem(CHAT_SCALE_STORAGE_KEY)).toBe('1.1')

    // 2) Hỏi "nguồn ở đâu" -> tự mở nguồn sẵn có, KHÔNG gọi LLM
    const textarea = screen.getByLabelText(/Hỏi quy tắc ngữ pháp/)
    fireEvent.change(textarea, { target: { value: 'nguồn ở đâu?' } })
    fireEvent.submit(textarea.closest('form')!)
    await waitFor(() => expect(screen.getByTestId('sources-panel')).toBeTruthy())
    expect(sendSpy).toHaveBeenCalledTimes(0)

    // 3) Chọn chip chế độ "Kiểm tra câu của mình" -> aria-pressed=true, gửi đúng tutor_mode="analyze_text" + dedupe
    const analyzeBtn = within(screen.getByRole('group', { name: 'Chế độ gia sư' })).getByRole('button', { name: 'Kiểm tra câu của mình' })
    fireEvent.click(analyzeBtn)
    expect(analyzeBtn.getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByText('Gõ câu tiếng Anh của bạn, mình sẽ xem giúp.')).toBeTruthy()

    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'She go to school.' } })
    const form = screen.getByRole('textbox').closest('form')!
    fireEvent.submit(form)
    // Gửi trùng ngay khi đang chờ -> phải bị chặn (chỉ gọi đúng 1 lần)
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'She go to school.' } })
    fireEvent.submit(form)

    await waitFor(() => expect(sendSpy).toHaveBeenCalledTimes(1))
    expect(sendSpy).toHaveBeenCalledWith('s1', 'She go to school.', undefined, undefined, 'analyze_text')
    resolveSend?.({
      user_message: { message_id: 'u2', role: 'user', status: 'ok', content: 'She go to school.', created_at: '' },
      assistant_message: { message_id: 'a2', role: 'assistant', status: 'ok', content: 'Sửa thành She goes to school.', rag_mode: 'llm_only', sources: [], created_at: '' },
    })
    await screen.findByText('Sửa thành She goes to school.')
    expect(screen.queryByText('AI trả lời, không dựa trên bài học cụ thể.')).toBeNull()
  })

  it('G7: ô soạn tin Chat thu gọn 1 dòng khi trống/chưa focus, mở rộng khi focus hoặc gõ và không vượt 3 dòng', async () => {
    expect(COMPOSER_MAX_ROWS).toBe(3)
    expect(composerRows('', false)).toBe(1)
    expect(composerRows('', true)).toBe(2)
    expect(composerRows('Line 1\nLine 2\nLine 3\nLine 4\nLine 5', true)).toBe(3)
    expect(composerRows('Line 1\nLine 2\nLine 3\nLine 4\nLine 5', false)).toBe(3)

    vi.spyOn(api, 'getMyProfile').mockResolvedValue({ current_level_code: 'A1' } as never)
    vi.spyOn(api, 'getRagConfig').mockResolvedValue({ default_mode: 'llm_only', modes: ['llm_only', 'hybrid'], show_picker: true } as never)
    vi.spyOn(api, 'chatQuickReplies').mockResolvedValue({ tutor_mode: 'free_chat', quick_replies: [] })
    vi.spyOn(api, 'listChatSessions').mockResolvedValue([])

    render(
      <MemoryRouter initialEntries={['/chat']}>
        <ChatPage />
      </MemoryRouter>,
    )
    await screen.findByText(/ · trình độ A1/)

    const form = screen.getByTestId('chat-composer-form')
    const textarea = screen.getByLabelText(/Hỏi quy tắc ngữ pháp/) as HTMLTextAreaElement

    // Trống & chưa focus -> gọn 1 dòng
    expect(form.getAttribute('data-compact')).toBe('true')
    expect(textarea.getAttribute('rows')).toBe('1')
    expect(textarea.className).toContain('min-h-12')
    expect(textarea.className).toContain('h-12')

    // Focus -> mở rộng
    fireEvent.focus(textarea)
    expect(form.getAttribute('data-compact')).toBe('false')
    expect(textarea.getAttribute('rows')).toBe('2')

    // Focus chuyển sang chip/ô chọn TRONG khung soạn -> không thu gọn (nếu không, nút xê dịch khi đang bấm)
    const chip = within(screen.getByRole('group', { name: 'Chế độ gia sư' })).getByRole('button', { name: 'Kiểm tra câu của mình' })
    fireEvent.blur(textarea, { relatedTarget: chip })
    expect(form.getAttribute('data-compact')).toBe('false')
    expect(screen.getByLabelText('Chế độ trả lời')).toBeTruthy()

    // Gõ 6 dòng -> tối đa 3 dòng, không vượt 3 dòng
    fireEvent.change(textarea, { target: { value: 'D1\nD2\nD3\nD4\nD5\nD6' } })
    expect(Number(textarea.getAttribute('rows'))).toBe(3)
    expect(textarea.className).toContain('max-h-[6.25rem]')

    // Xóa hết & blur -> thu gọn lại 1 dòng
    fireEvent.change(textarea, { target: { value: '' } })
    fireEvent.blur(textarea)
    expect(form.getAttribute('data-compact')).toBe('true')
    expect(textarea.getAttribute('rows')).toBe('1')
  })

  // Tối ưu giao diện mục 5: chip gợi ý khi chưa có tin — bấm = gửi đúng câu như người dùng gõ.
  it('ChatPage trống: hiện 4 chip gợi ý; bấm chip gửi câu qua cùng luồng gửi tin; có tin rồi thì ẩn chip', async () => {
    vi.spyOn(api, 'getMyProfile').mockResolvedValue({ current_level_code: 'A1' } as never)
    vi.spyOn(api, 'getRagConfig').mockResolvedValue({ default_mode: 'hybrid', modes: ['hybrid'] } as never)
    vi.spyOn(api, 'chatQuickReplies').mockResolvedValue({ tutor_mode: 'free_chat', quick_replies: [] })
    vi.spyOn(api, 'listChatSessions').mockResolvedValue([{ session_id: 's1', title: 'Phiên 1', created_at: '', updated_at: '' }])
    vi.spyOn(api, 'listChatMessages').mockResolvedValue([])
    const sendSpy = vi.spyOn(api, 'sendChatMessage').mockImplementation(() => new Promise(() => {}) as never)
    render(<MemoryRouter><ChatPage /></MemoryRouter>)
    const chips = await screen.findByRole('list', { name: 'Gợi ý câu hỏi' })
    const buttons = Array.from(chips.querySelectorAll('button'))
    expect(buttons.map((b) => b.textContent)).toEqual(['Giải thích in/on/at', 'Sửa câu của mình', 'Dịch giúp mình', 'Cho ví dụ'])
    fireEvent.click(buttons[0])
    await waitFor(() => expect(sendSpy).toHaveBeenCalledTimes(1))
    expect(sendSpy.mock.calls[0][0]).toBe('s1')
    expect(sendSpy.mock.calls[0][1]).toBe('Giải thích giúp mình cách dùng in, on, at nhé.')
    await waitFor(() => expect(screen.queryByRole('list', { name: 'Gợi ý câu hỏi' })).toBeNull())  // đang gửi: có tin chờ → ẩn chip
  })
})
