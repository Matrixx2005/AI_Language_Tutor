// V2: thẻ "Còn N lượt" chỉ hiện khi /chat/quota trả số hợp lệ; hết lượt thì chuyển sang thẻ học nhanh (0 LLM).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { api } from '../../src/api/client'
import { validQuota } from '../../src/lib/chat'
import { ChatPage } from '../../src/pages/ChatPage'

const RESET = new Date(Date.now() + 3_600_000).toISOString()
const q = (used: number, limit: number | null = 5) => ({ used, limit, remaining: limit === null ? null : limit - used, resets_at: RESET })
const SESSION = { session_id: 's1', title: 'Hỏi bài', language_code: 'en', level_code: 'A1', retrieval_mode: 'llm_only', created_at: RESET, updated_at: RESET }
const msg = (id: string, role: string, content: string) => ({ message_id: id, role, content, status: 'ok', error_code: null, truncated: false, created_at: RESET, sources: [] })

function setup(quota: () => Promise<unknown>, history: unknown[] = []) {
  vi.spyOn(api, 'getMyProfile').mockRejectedValue(new Error('x'))
  vi.spyOn(api, 'chatQuickReplies').mockRejectedValue(new Error('x'))
  vi.spyOn(api, 'getRagConfig').mockRejectedValue(new Error('x'))
  vi.spyOn(api, 'getLanguage').mockRejectedValue(new Error('x'))
  vi.spyOn(api, 'listChatSessions').mockResolvedValue([SESSION] as never)
  vi.spyOn(api, 'listChatMessages').mockResolvedValue(history as never)
  const quotaSpy = vi.spyOn(api, 'chatQuota').mockImplementation(quota as never)
  const send = vi.spyOn(api, 'sendChatMessage').mockResolvedValue({ user_message: msg('u', 'user', 'Hỏi'), assistant_message: msg('a', 'assistant', 'Trả lời đây.') } as never)
  render(<MemoryRouter><ChatPage /></MemoryRouter>)
  return { quotaSpy, send }
}

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('hạn mức hỏi gia sư', () => {
  it('hiện số thật và giảm sau mỗi lần hỏi', async () => {
    let used = 2
    const { send } = setup(() => Promise.resolve(q(used)))
    expect((await screen.findByTestId('quota-card')).textContent).toBe('Còn 3 lượt')
    const chip = screen.getByRole('button', { name: 'Cho ví dụ' })
    await waitFor(() => expect((chip as HTMLButtonElement).disabled).toBe(false))
    used = 3
    fireEvent.click(chip)
    await waitFor(() => expect(screen.getByTestId('quota-card').textContent).toBe('Còn 2 lượt'))
    expect(send).toHaveBeenCalledTimes(1)
  })

  it('API lỗi, giới hạn đang tắt hoặc số vô lý → ẩn thẻ, vẫn hỏi được', async () => {
    const bad: (() => Promise<unknown>)[] = [
      () => Promise.reject(new Error('500')),
      () => Promise.resolve(q(1, null)),
      () => Promise.resolve({ used: 1, limit: 5, remaining: 9, resets_at: RESET }),
    ]
    for (const quota of bad) {
      const { quotaSpy } = setup(quota)
      await waitFor(() => expect(quotaSpy).toHaveBeenCalled())
      const chip = await screen.findByRole('button', { name: 'Cho ví dụ' })
      await waitFor(() => expect((chip as HTMLButtonElement).disabled).toBe(false))
      expect(screen.queryByTestId('quota-card')).toBeNull()
      expect(screen.queryByTestId('quota-out')).toBeNull()
      cleanup()
      vi.restoreAllMocks()
    }
    expect(validQuota({ used: 0, limit: 5, remaining: '5', resets_at: RESET })).toBeNull()
    expect(validQuota({ used: 0, limit: 5, remaining: 5, resets_at: 'x' })).toBeNull()
  })

  it('hết lượt: đổi câu, khóa gửi, "Chưa hiểu" mở thẻ học nhanh tất định, không gọi gia sư', async () => {
    const { send } = setup(() => Promise.resolve(q(5)), [msg('u', 'user', 'Hỏi'), msg('a', 'assistant', 'Trả lời đây.')])
    vi.spyOn(api, 'learnRecommendations').mockResolvedValue({ recommendations: [{ lesson_id: 'gram-en-a1-be-001', title: 'To be', level: 'A1', reason_vi: '' }] } as never)
    const card = vi.spyOn(api, 'chatNotUnderstood').mockResolvedValue({ tier: 3, next_tier: null, fallback_used: true, source: 'deterministic_card', message_vi: 'Xem thẻ này nhé.', examples: [], lesson_card: null } as never)
    expect((await screen.findByTestId('quota-out')).textContent).toContain('Hôm nay hết lượt hỏi, mình dùng thẻ học nhanh nhé')
    expect(screen.queryByTestId('quota-card')).toBeNull()
    fireEvent.click(await screen.findByRole('button', { name: 'Chưa hiểu' }))
    expect(await screen.findByText('Xem thẻ này nhé.')).toBeTruthy()
    expect(card).toHaveBeenCalledWith({ tier: 3, lesson_id: 'gram-en-a1-be-001' })
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'hỏi thêm' } })
    fireEvent.submit(screen.getByTestId('chat-composer-form'))
    expect(send).not.toHaveBeenCalled()
  })
})
