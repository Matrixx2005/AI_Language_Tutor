// V2 mục 8: chip không chứa chữ người dùng và không tự gọi LLM; "Chưa hiểu" đếm theo từng câu; nhãn, nguồn, cột phải, báo câu lạ.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api } from '../../src/api/client'
import { ChatPage } from '../../src/pages/ChatPage'

const SECRET = 'Mình tên An, số 0912345678'
const DOC = 'gram-en-a1-be-001'
const msg = (id: string, role: 'user' | 'assistant', content: string, over = {}) =>
  ({ message_id: id, role, content, status: 'ok', error_code: null, truncated: false, created_at: '', ...over })
const src = { document_id: DOC, title: 'Động từ to be', level: 'A1', cited: true }
const card = (tier: number, examples: { en: string; vi: string }[] = []) =>
  ({ tier, next_tier: null, fallback_used: false, source: 'x', message_vi: `Tầng ${tier}`, examples, lesson_card: null })

function setup(sources: unknown[], width = 390) {
  window.matchMedia = ((q: string) => ({ matches: width >= Number(/min-width:\s*(\d+)/.exec(q)?.[1] ?? 1e9), media: q, addEventListener() {}, removeEventListener() {} })) as never
  vi.spyOn(api, 'listChatSessions').mockResolvedValue([{ session_id: 's', title: 't' }] as never)
  vi.spyOn(api, 'listChatMessages').mockResolvedValue([msg('u', 'user', SECRET), msg('a', 'assistant', 'Dùng is với she.', { sources })] as never)
  const send = vi.spyOn(api, 'sendChatMessage').mockResolvedValue({ user_message: msg('u2', 'user', 'hỏi'), assistant_message: msg('a2', 'assistant', 'Đây.'), has_citations: false, tutor_mode: 'explain' } as never)
  const prepared = vi.spyOn(api, 'chatNotUnderstood').mockImplementation(async ({ tier }) => card(tier, tier === 2 ? [{ en: 'She is kind.', vi: 'Cô ấy tốt bụng.' }] : []) as never)
  render(<MemoryRouter><ChatPage /></MemoryRouter>)
  return { send, prepared }
}
const chips = async (n = 0) => (await screen.findAllByRole('group', { name: 'Gợi ý hỏi tiếp' }))[n]
const press = (box: HTMLElement, name: string) => fireEvent.click(within(box).getByRole('button', { name }))

beforeEach(() => {
  localStorage.clear()
  vi.spyOn(api, 'getMyProfile').mockResolvedValue({ current_level_code: 'A1' } as never)
  vi.spyOn(api, 'getRagConfig').mockRejectedValue(new Error('x'))
  vi.spyOn(api, 'getLanguage').mockResolvedValue({ levels: [], lessons: [], error_types: [{ id: 'verb_form', name_vi: 'Dạng động từ' }] } as never)
  vi.spyOn(api, 'errorSummary').mockResolvedValue({ top_error_types: [{ error_type: 'verb_form', count: 3 }] } as never)
  vi.spyOn(api, 'chatQuota' as never).mockRejectedValue(new Error('x') as never)
})
afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('Gia sư V2', () => {
  it('có bài học: nguồn có tên, chip không chứa chữ người dùng, ví dụ và 3 tầng "Chưa hiểu" đều 0 LLM', async () => {
    const { send, prepared } = setup([src])
    const box = await chips()
    expect(screen.getByText('Nguồn: bài Động từ to be')).toBeTruthy()
    expect(within(box).getAllByRole('button')).toHaveLength(4)
    expect(box.textContent).not.toMatch(/An|0912/)
    expect(document.body.textContent).not.toContain(DOC)
    press(box, 'Thêm ví dụ')
    expect(await screen.findByText('She is kind.')).toBeTruthy()
    for (const tier of [1, 2]) { press(box, 'Chưa hiểu'); await screen.findByText(`Tầng ${tier}`) }
    await waitFor(() => press(box, 'Xem thẻ học nhanh'))
    await screen.findByText('Tầng 3')
    expect(prepared.mock.calls.map((c) => c[0].tier)).toEqual([2, 1, 2, 3])
    expect(send).not.toHaveBeenCalled()
  })

  it('câu trả lời thật: bỏ số trích dẫn [1], tách Anh–Việt khi có dấu chấm sau ngoặc; ví dụ soạn sẵn không in hai lần', async () => {
    const { prepared } = setup([src])
    vi.mocked(api.listChatMessages).mockResolvedValue([msg('u', 'user', 'a hay an?'), msg('a', 'assistant', 'Chọn a hay an theo âm [1].\n\nVí dụ:\n- She eats an apple (Cô ấy ăn một quả táo).', { sources: [src] })] as never)
    cleanup()
    render(<MemoryRouter><ChatPage /></MemoryRouter>)
    expect(await screen.findByRole('button', { name: 'Nghe ví dụ: She eats an apple' })).toBeTruthy()
    expect(screen.getByText('Cô ấy ăn một quả táo')).toBeTruthy()
    expect(document.body.textContent).not.toContain('[1]')
    prepared.mockResolvedValue({ ...card(2, [{ en: 'She is kind.', vi: 'Cô ấy tốt bụng.' }]), message_vi: 'Xem thêm ví dụ dễ nhớ này nhé: She is kind. (Cô ấy tốt bụng.).' } as never)
    press(await chips(), 'Thêm ví dụ')
    const panel = await screen.findByTestId('not-understood')
    expect(within(panel).getByText('Xem thêm ví dụ dễ nhớ này nhé:')).toBeTruthy()
    expect(panel.textContent!.split('She is kind.')).toHaveLength(2)
  })

  it('không có bài học: chip chỉ điền câu cố định, người học tự gửi; "Chưa hiểu" hỏi gia sư và đếm riêng từng câu', async () => {
    const { send, prepared } = setup([])
    const box = await chips()
    expect(screen.queryByText(/^Nguồn: bài/)).toBeNull()
    expect(within(box).queryByRole('button', { name: 'Làm bài về chủ đề này' })).toBeNull()
    press(box, 'Thêm ví dụ')
    const input = screen.getByRole('textbox') as HTMLTextAreaElement
    await waitFor(() => expect(input.value).toBe('Cho mình thêm ví dụ dễ hiểu về điều bạn vừa giải thích nhé.'))
    press(box, 'Kiểm tra câu của mình')
    expect(document.activeElement).toBe(input)
    expect(send).not.toHaveBeenCalled()
    press(box, 'Chưa hiểu')
    await waitFor(() => expect(send).toHaveBeenCalledTimes(1))
    expect(within(await chips(1)).getByRole('button', { name: 'Chưa hiểu' })).toBeTruthy()  // câu mới đếm lại từ đầu
    await waitFor(() => expect((within(box).getByRole('button', { name: 'Chưa hiểu' }) as HTMLButtonElement).disabled).toBe(false))
    press(box, 'Chưa hiểu')
    await waitFor(() => expect(send).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(within(box).queryByRole('button', { name: 'Chưa hiểu' })).toBeNull())  // hết 2 tầng, không có thẻ bài
    expect(prepared).not.toHaveBeenCalled()
  })

  it('máy tính: cột phải có bài, lỗi hay gặp bằng tên; "Báo câu lạ" mở phản hồi của câu gần nhất', async () => {
    setup([src], 1280)
    const aside = await screen.findByRole('complementary', { name: 'Gia sư đang giúp bạn về' })
    expect(await within(aside).findByText('Bài đang học: Động từ to be')).toBeTruthy()
    expect(await within(aside).findByText('Lỗi hay gặp: Dạng động từ')).toBeTruthy()
    fireEvent.click(await screen.findByRole('button', { name: 'Báo câu lạ' }))
    const feedback = vi.spyOn(api, 'sendFeedback').mockResolvedValue({} as never)
    fireEvent.click(screen.getByRole('button', { name: 'Chưa hữu ích' }))
    await waitFor(() => expect(feedback).toHaveBeenCalledWith(expect.objectContaining({ target_id: 'a', rating: 'down' })))
  })
})
