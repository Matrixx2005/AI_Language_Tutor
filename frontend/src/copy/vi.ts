/**
 * Bộ câu chữ tiếng Việt thống nhất cho giao diện trẻ em (Tuần 11B — Mục B.2 & C.3).
 * Giọng điệu nhẹ nhàng, khích lệ ("chưa đúng", "thử lại nhé"); không dùng "sai rồi",
 * không hiển thị nhãn "AI soạn" hay "chưa duyệt" cho người học.
 */
export const COPY = {
  CONTENT_PREPARING: 'Phần này đang được chuẩn bị. Bạn quay lại sau nhé!',
  VOCAB_DAILY_DONE: (n: number) => `Hôm nay bạn đã học đủ ${n} từ mới rồi. Mai quay lại học tiếp nhé!`,
  TRY_AGAIN_GENTLE: 'Chưa đúng lắm, mình thử lại nhé!',
  ALMOST_THERE: 'Gần đúng rồi, cố thêm một chút nhé!',
  WELL_DONE: 'Tuyệt vời! Bạn làm tốt lắm!',
  DEMO_PROFILE_NOTE: 'Bản demo học tập — vui lòng không nhập thông tin cá nhân thật.',
  PRIVACY_LINK: 'Chính sách riêng tư',
  LOADING: 'Đang tải…',
  RETRY: 'Thử lại nhé',
  // Tuần 12 — Gợi ý học, thẻ học nhanh, bộ luyện tập & gia sư
  RECOMMENDED_HEADING: 'Gợi ý học tiếp cho bạn',
  QUICK_CARD_OPEN: 'Xem thẻ học nhanh (2 phút)',
  QUICK_CARD_START_PRACTICE: 'Bắt đầu làm bài nhé',
  QUICK_CARD_LOADING: 'Đang mở thẻ học nhanh…',
  QUICK_CARD_ERROR: 'Chưa mở được thẻ. Bạn thử lại nhé!',
  PRACTICE_5_FOR_ERROR: 'Luyện 5 câu về lỗi này',
  ASK_TUTOR_ABOUT_ERROR: 'Hỏi gia sư về lỗi này',
  NOT_UNDERSTOOD_BTN: 'Chưa hiểu',
  NOT_UNDERSTOOD_MORE: 'Vẫn chưa rõ, xem thêm nhé',
  AGE_GROUP_LABEL: 'Nhóm tuổi (điều chỉnh cách gia sư giải thích)',
  AGE_GROUP_CHILD: 'Trẻ em (câu ngắn, nhẹ nhàng)',
  AGE_GROUP_TEEN: 'Thiếu niên',
  AGE_GROUP_ADULT: 'Người lớn',
  // Tuần 12B — Luồng thử lại, 5 dạng bài mới & phiên luyện 5 câu
  RETRY_HINT_L1_BADGE: 'Gợi ý nhỏ (lần 1)',
  RETRY_HINT_L2_BADGE: 'Gợi ý rõ hơn (lần 2)',
  RETRY_LEFT: (n: number) => `Còn ${n} lần thử lại`,
  RETRY_BTN: 'Thử lại',
  PRACTICE_SESSION_TITLE: 'Phiên luyện tập tập trung',
  PRACTICE_PROGRESS: (current: number, total: number) => `Câu ${current}/${total}`,
  PRACTICE_SUMMARY_TITLE: 'Hoàn thành phiên luyện tập!',
  PRACTICE_SUMMARY_SCORE: (correct: number, total: number) => `Bạn làm đúng ${correct}/${total} câu.`,
  PRACTICE_BACK_ERRORS: 'Quay lại Sổ lỗi',
  PRACTICE_BACK_LEARN: 'Tiếp tục Học hôm nay',
  LISTEN_PLAY: 'Nghe câu tiếng Anh',
  LISTEN_NO_VOICE: 'Trình duyệt chưa có giọng đọc tiếng Anh — mình hiện chữ để bạn chọn nhé:',
  KIDS_TOPICS_HEADING: 'Chủ đề khám phá',
} as const
