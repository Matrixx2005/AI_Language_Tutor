import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { api, ApiRequestError } from '../../src/api/client'
import { moreNavItems, MORE_NAV } from '../../src/lib/nav'
import { correctionChipText, isInputLocked, practiceLink, safeTeacherText, touchClass, turnCounterText } from '../../src/lib/teacher'
import type { TeacherScenarioList, TeacherSessionState } from '../../src/lib/teacher'
import { TeacherPage } from '../../src/pages/TeacherPage'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

const LIST: TeacherScenarioList = {
  scenarios: [
    { scenario_id: 'ordering_food', title_vi: 'Gọi món', emoji: '🍜', levels: ['A1', 'A2', 'B1'], suitable: true, goals: [] },
    { scenario_id: 'family', title_vi: 'Gia đình', emoji: '🏡', levels: ['A1', 'A2', 'B1'], suitable: true, goals: [] },
  ],
  age_group: 'adult', level_code: 'A1', max_turns: 12, max_sessions_per_day: 5, sessions_today: 0, max_message_chars: 300,
}

function session(over: Partial<TeacherSessionState> = {}): TeacherSessionState {
  return {
    session_id: 's1', scenario_id: 'ordering_food', scenario_title_vi: 'Gọi món', status: 'open',
    goals: [{ kind: 'vocab', label_vi: 'Từ gọi món', words: ['please', 'water'], code: '' }],
    turn_count: 0, max_turns: 12, locked: false,
    turns: [{ role: 'teacher', content: 'Hello! What would you like to eat today?', corrections: [] }],
    summary: null, ...over,
  }
}

function Where() {
  const loc = useLocation()
  return <p data-testid="where">{loc.pathname}{loc.search}</p>
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/teacher']}>
      <Routes>
        <Route path="/teacher" element={<TeacherPage />} />
        <Route path="*" element={<Where />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('Tuần 13 — hàm thuần Giáo viên ảo', () => {
  it('bộ đếm, khóa nhập, chip, link luyện, cỡ nút, chặn JSON thô', () => {
    expect(turnCounterText(3, 12)).toBe('3/12')
    expect(turnCounterText(15, 8)).toBe('8/8')
    expect(isInputLocked({ status: 'open', turn_count: 11, max_turns: 12 })).toBe(false)
    expect(isInputLocked({ status: 'open', turn_count: 12, max_turns: 12 })).toBe(true)
    expect(isInputLocked({ status: 'expired', turn_count: 1, max_turns: 12 })).toBe(true)
    expect(correctionChipText({ wrong: 'I want rice', right: 'I would like rice', code: 'x' })).toBe('Nói tự nhiên hơn: “I would like rice”')
    expect(correctionChipText({ wrong: 'a', right: 'b', code: 'x' })).not.toMatch(/sai/i)
    expect(practiceLink('article')).toBe('/practice?error=article&size=5')
    expect(touchClass('child')).toContain('min-h-12')
    expect(touchClass('adult')).toContain('min-h-11')
    expect(safeTeacherText('{"reply": "hi", "corrections": [')).not.toContain('{')
    expect(safeTeacherText('Nice! What do you like?')).toBe('Nice! What do you like?')
  })

  it('menu: mục Giáo viên ảo chỉ có khi cờ bật', () => {
    expect(moreNavItems(false)).toEqual(MORE_NAV)
    expect(moreNavItems(true).some((m) => m.kind === 'link' && m.to === '/teacher')).toBe(true)
    expect(moreNavItems(false).some((m) => m.kind === 'link' && m.to === '/teacher')).toBe(false)
  })
})

describe('Tuần 13 — TeacherPage', () => {
  it('cờ tắt → thông báo "Tính năng chưa mở", không lỗi', async () => {
    vi.spyOn(api, 'teacherScenarios').mockRejectedValue(new ApiRequestError('x', 404, 'teacher_disabled'))
    renderPage()
    expect(await screen.findByRole('heading', { name: 'Tính năng chưa mở' })).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('chọn kịch bản → màn hội thoại có mục tiêu, bộ đếm, gửi lượt hiện chip sửa lỗi', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue(LIST)
    const create = vi.spyOn(api, 'createTeacherSession').mockResolvedValue(session())
    const turn = vi.spyOn(api, 'sendTeacherTurn').mockResolvedValue({
      reply: 'You would like rice. What drink do you want?', turn_count: 1, max_turns: 12, locked: false,
      corrections: [{ wrong: 'I want rice', right: 'I would like rice', code: 'word_choice_literal', explain_vi: 'Khi gọi món, dùng I would like cho lịch sự.' }], pii_redacted: false, structured: true,
    })
    renderPage()
    fireEvent.click(await screen.findByTestId('scenario-ordering_food'))
    expect(create).toHaveBeenCalledWith('ordering_food')
    expect(await screen.findByText(/Từ gọi món/)).toBeTruthy()
    expect(screen.getByTestId('turn-counter').textContent).toContain('0/12')
    fireEvent.change(screen.getByLabelText('Câu trả lời của bạn (tiếng Anh)'), { target: { value: 'I want rice' } })
    fireEvent.click(screen.getByRole('button', { name: /Gửi/ }))
    await waitFor(() => expect(turn).toHaveBeenCalledWith('s1', 'I want rice'))
    expect((await screen.findByTestId('correction-chip')).textContent).toBe('Nói tự nhiên hơn: “I would like rice”')
    expect(screen.getByTestId('turn-counter').textContent).toContain('1/12')
    expect(screen.getByTestId('correction-explain').textContent).toContain('Khi gọi món, dùng I would like cho lịch sự.')
    expect(screen.getByTestId('correction-card').textContent).toContain('I want rice')
  })

  it('A-/A+ đổi --chat-scale, lưu lại, và chữ hội thoại dùng cỡ theo thang (tscale-*)', async () => {
    window.localStorage.removeItem('ai_tutor_chat_scale')
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue(LIST)
    vi.spyOn(api, 'createTeacherSession').mockResolvedValue(session())
    const { container } = renderPage()
    fireEvent.click(await screen.findByTestId('scenario-ordering_food'))
    await screen.findByTestId('turn-counter')
    const root = container.querySelector('.chat-scaled') as HTMLElement
    expect(root.style.getPropertyValue('--chat-scale')).toBe('1')
    fireEvent.click(screen.getByRole('button', { name: 'Tăng cỡ chữ' }))
    expect(root.style.getPropertyValue('--chat-scale')).toBe('1.1')
    expect(window.localStorage.getItem('ai_tutor_chat_scale')).toBe('1.1')
    fireEvent.click(screen.getByRole('button', { name: 'Giảm cỡ chữ' }))
    fireEvent.click(screen.getByRole('button', { name: 'Giảm cỡ chữ' }))
    expect(root.style.getPropertyValue('--chat-scale')).toBe('0.9')
    const bubble = screen.getByText('Hello! What would you like to eat today?')
    expect(bubble.closest('[class*="tscale-"]')).not.toBeNull()
    // không còn cỡ chữ cố định theo rem (text-sm/xs/...) trong trang giáo viên → A-/A+ luôn có tác dụng
    expect(container.innerHTML).not.toMatch(/(^|[^\w-])text-(xs|sm|base|lg|xl|2xl|3xl)(?![\w-])/)
  })

  it('hết lượt → khóa ô nhập và các nút gửi', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue(LIST)
    vi.spyOn(api, 'createTeacherSession').mockResolvedValue(session({ turn_count: 11 }))
    vi.spyOn(api, 'sendTeacherTurn').mockResolvedValue({
      reply: 'Great job today. Shall we stop here?', turn_count: 12, max_turns: 12, locked: true, corrections: [], pii_redacted: false, structured: true,
    })
    renderPage()
    fireEvent.click(await screen.findByTestId('scenario-ordering_food'))
    const input = await screen.findByLabelText('Câu trả lời của bạn (tiếng Anh)')
    fireEvent.change(input, { target: { value: 'Water please' } })
    fireEvent.click(screen.getByRole('button', { name: /Gửi/ }))
    await screen.findByText(/Hết lượt rồi/)
    expect((screen.getByLabelText('Câu trả lời của bạn (tiếng Anh)') as HTMLTextAreaElement).disabled).toBe(true)
    expect((screen.getByRole('button', { name: /Mình bí rồi/ }) as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByTestId('turn-counter').textContent).toContain('12/12')
  })

  it('JSON thô trong lời giáo viên không bao giờ hiện ra', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue(LIST)
    vi.spyOn(api, 'createTeacherSession').mockResolvedValue(session({ turns: [{ role: 'teacher', content: '{"reply": "Hi", "corrections": [', corrections: [] }] }))
    renderPage()
    fireEvent.click(await screen.findByTestId('scenario-ordering_food'))
    await screen.findByTestId('turn-counter')
    expect(document.body.textContent).not.toContain('"reply"')
  })

  it('kết thúc → màn tóm tắt ≤ 3 lỗi, từ mục tiêu, "Luyện 5 câu" nối vào /practice', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue(LIST)
    vi.spyOn(api, 'createTeacherSession').mockResolvedValue(session())
    const errs = ['article', 'tense_form', 'preposition', 'word_order'].map((code, i) => ({
      code, count: 4 - i, label: 'gợi ý', example: { wrong: 'w', right: `r-${code}` },
      practice: { method: 'POST' as const, path: '/api/v1/practice/sets', body: { target_error_type: code, size: 5 } },
    }))
    vi.spyOn(api, 'endTeacherSession').mockResolvedValue(session({
      status: 'ended', locked: true, turn_count: 5,
      summary: { turns: 5, max_turns: 12, status: 'ended', top_errors: errs, taxonomy_note: 'Nhãn lỗi là gợi ý (danh mục lỗi chưa duyệt).',
        goals: [{ label_vi: 'Từ gọi món', kind: 'vocab', words: ['please', 'water'], used_words: ['please'], achieved: true }] },
    }))
    renderPage()
    fireEvent.click(await screen.findByTestId('scenario-ordering_food'))
    fireEvent.click(await screen.findByRole('button', { name: /Kết thúc/ }))
    expect(await screen.findByText(/Bạn đã nói 5\/12 lượt/)).toBeTruthy()
    const practice = screen.getAllByRole('button', { name: 'Luyện 5 câu' })
    expect(practice).toHaveLength(3)
    expect(screen.getByText(/đã dùng: please/)).toBeTruthy()
    expect(screen.getAllByText(/gợi ý/).length).toBeGreaterThan(0)
    fireEvent.click(practice[0])
    expect((await screen.findByTestId('where')).textContent).toBe('/practice?error=article&size=5')
  })

  it('nút cho trẻ em cao ≥ 48 px (min-h-12)', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue({ ...LIST, age_group: 'child', max_turns: 8 })
    renderPage()
    const card = await screen.findByTestId('scenario-family')
    expect(card.className).toContain('min-h-12')
    expect(screen.getByRole('button', { name: 'Tăng cỡ chữ' }).className).toContain('min-h-12')
  })

  it('Tuần 13 bước 4: hết phiên trong ngày → thẻ kịch bản bị khóa, báo rõ lý do (không phải "gia sư AI đang bận")', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue({ ...LIST, sessions_today: 5, max_sessions_per_day: 5 })
    const create = vi.spyOn(api, 'createTeacherSession')
    renderPage()
    const card = await screen.findByTestId('scenario-family')
    expect((card as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByTestId('teacher-day-full').getAttribute('role')).toBe('status')
    expect(screen.getByTestId('teacher-day-full').textContent).toContain('Hôm nay bạn đã luyện đủ 5 phiên rồi')
    fireEvent.click(card)
    expect(create).not.toHaveBeenCalled()
  })

  it('Tuần 13 bước 4: 429 teacher_daily_limit giữa chừng → câu báo đúng lý do, kèm thời gian chờ', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValue(LIST)
    vi.spyOn(api, 'createTeacherSession').mockRejectedValue(new ApiRequestError('x', 429, 'teacher_daily_limit', undefined, 600))
    renderPage()
    fireEvent.click(await screen.findByTestId('scenario-family'))
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Hôm nay bạn đã luyện đủ số phiên với giáo viên rồi')
    expect(alert.textContent).not.toContain('đang bận')
  })

  it('G2: hiển thị dòng nhắc nhẹ vào Hồ sơ khi age_group = child, ẩn khi adult và không chặn chọn kịch bản', async () => {
    vi.spyOn(api, 'teacherScenarios').mockResolvedValueOnce({ ...LIST, age_group: 'child', max_turns: 8, max_sessions_per_day: 3 })
    vi.spyOn(api, 'createTeacherSession').mockResolvedValueOnce(session({ max_turns: 8 }))
    renderPage()
    const hint = await screen.findByTestId('teacher-child-mode-hint')
    expect(hint.textContent).toContain('Đang dùng chế độ cho bé. Muốn đổi sang người lớn?')
    expect(hint.textContent).toContain('Vào Hồ sơ.')
    const profileLink = screen.getByRole('link', { name: 'Vào Hồ sơ.' })
    expect(profileLink.getAttribute('href')).toBe('/profile')
    // Không chặn bắt đầu kịch bản
    fireEvent.click(screen.getByTestId('scenario-ordering_food'))
    expect(await screen.findByTestId('turn-counter')).toBeTruthy()
    expect(screen.getByTestId('teacher-child-mode-hint')).toBeTruthy()

    cleanup()
    vi.spyOn(api, 'teacherScenarios').mockResolvedValueOnce(LIST)
    renderPage()
    await screen.findByTestId('scenario-ordering_food')
    expect(screen.queryByTestId('teacher-child-mode-hint')).toBeNull()
  })
})
