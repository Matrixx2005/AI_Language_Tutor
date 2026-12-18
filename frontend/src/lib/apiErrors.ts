/** Ánh xạ mã lỗi máy chủ → thông điệp tiếng Việt và cách xử lý. Thuần TypeScript, không phụ thuộc React. */
import { tr } from '../i18n.ts'

/** Giới hạn tần suất của ứng dụng (khác lỗi của nhà cung cấp AI). Luôn kèm Retry-After. */
export const LIMIT_CODES = [
  'chat_rate_limited',
  'chat_daily_limit_reached',
  'chat_busy',
  'service_busy',
  'auth_rate_limited',
  'placement_rate_limited',
  'exercise_rate_limited',
  'exercise_daily_limit_reached',
  'teacher_rate_limited',
  'teacher_daily_limit',
  'exam_rate_limited',
] as const

/** Lỗi phía gia sư AI (nhà cung cấp LLM). */
export const LLM_CODES = [
  'llm_timeout',
  'llm_provider_error',
  'llm_invalid_response',
  'llm_content_blocked',
  'llm_not_configured',
  'llm_rate_limited',
  'llm_quota_exhausted',
] as const

const MESSAGES: Record<string, string> = {
  // Giới hạn của ứng dụng
  chat_rate_limited: tr('Bạn đang gửi tin hơi nhanh.'),
  chat_daily_limit_reached: tr('Bạn đã dùng hết lượt hỏi gia sư AI hôm nay.'),
  chat_busy: tr('Gia sư AI đang trả lời tin trước của bạn.'),
  service_busy: tr('Hệ thống đang bận.'),
  auth_rate_limited: tr('Bạn đã thử quá nhiều lần.'),
  // Gia sư AI
  llm_timeout: tr('Gia sư AI phản hồi quá lâu nên chưa trả lời được.'),
  llm_provider_error: tr('Gia sư AI tạm thời không phản hồi.'),
  llm_invalid_response: tr('Gia sư AI trả lời không hợp lệ.'),
  llm_content_blocked: tr('Nội dung này không thể xử lý. Hãy diễn đạt câu hỏi theo cách khác.'),
  llm_not_configured: tr('Gia sư AI chưa được cấu hình trên máy chủ.'),
  llm_rate_limited: tr('Gia sư AI đang quá tải.'),
  llm_quota_exhausted: tr('Gia sư AI đã hết lượt dùng trong hôm nay.'),
  internal_error: tr('Đã có lỗi ngoài dự kiến.'),
  network_error: tr('Không thể kết nối máy chủ.'),
  // Chat
  chat_session_not_found: tr('Không tìm thấy cuộc trò chuyện.'),
  // Placement
  placement_not_available: tr('Chưa có bài kiểm tra đầu vào cho ngôn ngữ của bạn.'),
  placement_already_submitted: tr('Bài kiểm tra này đã được nộp.'),
  placement_questions_changed: tr('Bộ câu hỏi vừa được cập nhật nên bài làm dở không còn dùng được.'),
  placement_superseded: tr('Đã có kết quả mới hơn.'),
  placement_not_completed: tr('Hãy nộp bài trước khi cập nhật trình độ.'),
  placement_not_found: tr('Không tìm thấy bài kiểm tra.'),
  placement_rate_limited: tr('Bạn thao tác bài kiểm tra hơi nhanh, đợi một chút nhé.'),
  incomplete_answers: tr('Bạn vui lòng trả lời đủ các câu trước khi nộp bài nhé.'),
  // Bài tập, ôn tập (Tuần 7A)
  exercise_rate_limited: tr('Bạn nộp bài hơi nhanh, nghỉ một chút rồi làm tiếp nhé.'),
  exercise_daily_limit_reached: tr('Bạn đã làm rất nhiều bài hôm nay! Hẹn gặp lại vào ngày mai.'),
  // Giáo viên ảo (Tuần 13): giới hạn của ứng dụng, KHÔNG phải "gia sư AI đang bận".
  teacher_rate_limited: tr('Bạn đang gửi hơi nhanh. Đợi một chút nhé.'),
  teacher_daily_limit: tr('Hôm nay bạn đã luyện đủ số phiên với giáo viên rồi. Mai mình nói tiếp nhé!'),
  exercise_not_available: tr('Chưa có bài phù hợp lúc này.'),
  exercise_not_found: tr('Không tìm thấy bài tập.'),
  exercise_attempt_not_found: tr('Không tìm thấy bài làm.'),
  attempt_not_graded: tr('Bài làm chưa chấm xong nên gia sư chưa thể giải thích.'),
  level_up_not_eligible: tr('Chưa đủ điều kiện lên trình độ tiếp theo.'),
  exam_rate_limited: tr('Bạn thao tác hơi nhanh, đợi một chút nhé.'),
  exam_not_for_child: tr('Luyện đề hiện dành cho teen và người lớn.'),
  exam_not_found: tr('Đề này hiện không mở được.'),
  exam_attempt_not_found: tr('Không tìm thấy bài làm.'),
  exam_already_submitted: tr('Bài này đã được nộp.'),
  feedback_rate_limited: tr('Bạn gửi góp ý hơi nhanh, đợi một chút nhé.'),
  feedback_target_not_found: tr('Không tìm thấy nội dung để góp ý.'),
}

/**
 * Thông điệp thân thiện khi bị giới hạn hoặc AI bận (429/503, lỗi nhà cung cấp AI): nói rõ KHÔNG phải lỗi của người học.
 * null = không thuộc nhóm này.
 */
export function busyMessage(status: number, code: string): string | null {
  if (status !== 429 && status !== 503 && !isLlmCode(code)) return null
  if (code === 'exercise_rate_limited' || code === 'chat_rate_limited' || code === 'teacher_rate_limited') return MESSAGES[code]
  if (code === 'exercise_daily_limit_reached' || code === 'chat_daily_limit_reached' || code === 'teacher_daily_limit') return MESSAGES[code]
  return tr('Gia sư AI đang bận hoặc tạm nghỉ — không phải lỗi của bạn. Bài làm của bạn vẫn được giữ lại.')
}

/** Lỗi mà gửi lại y nguyên vô ích (phải sửa nội dung hoặc cấu hình). */
const NOT_RETRYABLE = new Set(['llm_content_blocked', 'llm_not_configured', 'message_too_long', 'validation_error'])

export function isLimitCode(code: string): boolean {
  return (LIMIT_CODES as readonly string[]).includes(code)
}

export function isLlmCode(code: string): boolean {
  return (LLM_CODES as readonly string[]).includes(code)
}

export function canRetry(code: string): boolean {
  return !NOT_RETRYABLE.has(code)
}

/**
 * Thông điệp hiển thị. Ưu tiên bản dịch theo mã; riêng lỗi kiểm tra dữ liệu (message_too_long,
 * validation_error...) dùng thông điệp máy chủ vì nó chứa chi tiết (ví dụ giới hạn ký tự).
 */
export function messageForCode(code: string | null | undefined, serverMessage?: string): string {
  if (code && MESSAGES[code]) return MESSAGES[code]
  if (serverMessage) return serverMessage
  return tr('Yêu cầu chưa thành công. Vui lòng thử lại.')
}
