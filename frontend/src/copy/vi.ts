import { tr } from '../i18n.ts'
/**
 * Bộ câu chữ tiếng Việt thống nhất cho giao diện trẻ em (Tuần 11B — Mục B.2 & C.3).
 * Giọng điệu nhẹ nhàng, khích lệ ("chưa đúng", "thử lại nhé"); không dùng "sai rồi",
 * không hiển thị nhãn "AI soạn" hay "chưa duyệt" cho người học.
 */
export const COPY = {
  CONTENT_PREPARING: tr('Phần này đang được chuẩn bị. Bạn quay lại sau nhé!'),
  VOCAB_DAILY_DONE: (n: number) => tr('Hôm nay bạn đã học đủ {0} từ mới rồi. Mai quay lại học tiếp nhé!', n),
  TRY_AGAIN_GENTLE: tr('Chưa đúng lắm, mình thử lại nhé!'),
  ALMOST_THERE: tr('Gần đúng rồi, cố thêm một chút nhé!'),
  WELL_DONE: tr('Tuyệt vời! Bạn làm tốt lắm!'),
  DEMO_PROFILE_NOTE: tr('Bản demo học tập — vui lòng không nhập thông tin cá nhân thật.'),
  PRIVACY_LINK: tr('Chính sách riêng tư'),
  LOADING: tr('Đang tải…'),
  RETRY: tr('Thử lại nhé'),
  // Tuần 12 — Gợi ý học, thẻ học nhanh, bộ luyện tập & gia sư
  RECOMMENDED_HEADING: tr('Gợi ý học tiếp cho bạn'),
  QUICK_CARD_OPEN: tr('Xem thẻ học nhanh (2 phút)'),
  QUICK_CARD_START_PRACTICE: tr('Bắt đầu làm bài nhé'),
  QUICK_CARD_LOADING: tr('Đang mở thẻ học nhanh…'),
  QUICK_CARD_ERROR: tr('Chưa mở được thẻ. Bạn thử lại nhé!'),
  PRACTICE_5_FOR_ERROR: tr('Luyện 5 câu về lỗi này'),
  ASK_TUTOR_ABOUT_ERROR: tr('Hỏi gia sư về lỗi này'),
  NOT_UNDERSTOOD_BTN: tr('Chưa hiểu'),
  NOT_UNDERSTOOD_MORE: tr('Vẫn chưa rõ, xem thêm nhé'),
  AGE_GROUP_LABEL: tr('Nhóm tuổi (điều chỉnh cách gia sư giải thích)'),
  AGE_GROUP_CHILD: tr('Trẻ em (câu ngắn, nhẹ nhàng)'),
  AGE_GROUP_TEEN: tr('Thiếu niên'),
  AGE_GROUP_ADULT: tr('Người lớn'),
  // Tuần 12B — Luồng thử lại, 5 dạng bài mới & phiên luyện 5 câu
  RETRY_HINT_L1_BADGE: tr('Gợi ý nhỏ (lần 1)'),
  RETRY_HINT_L2_BADGE: tr('Gợi ý rõ hơn (lần 2)'),
  RETRY_LEFT: (n: number) => tr('Còn {0} lần thử lại', n),
  RETRY_BTN: tr('Thử lại'),
  PRACTICE_SESSION_TITLE: tr('Phiên luyện tập tập trung'),
  PRACTICE_PROGRESS: (current: number, total: number) => tr('Câu {0}/{1}', current, total),
  PRACTICE_SUMMARY_TITLE: tr('Hoàn thành phiên luyện tập!'),
  PRACTICE_SUMMARY_SCORE: (correct: number, total: number) => tr('Bạn làm đúng {0}/{1} câu.', correct, total),
  PRACTICE_BACK_ERRORS: tr('Quay lại Sổ lỗi'),
  PRACTICE_BACK_LEARN: tr('Tiếp tục Học hôm nay'),
  LISTEN_PLAY: tr('Nghe câu tiếng Anh'),
  LISTEN_NO_VOICE: tr('Trình duyệt chưa có giọng đọc tiếng Anh — mình hiện chữ để bạn chọn nhé:'),
  KIDS_TOPICS_HEADING: tr('Chủ đề khám phá'),
  // Tuần 15 (C3): chủ đề mới làm ít bài → chưa đủ bằng chứng để nói phần trăm
  MASTERY_GETTING_FAMILIAR: tr('Đang làm quen'),
  MASTERY_GETTING_FAMILIAR_HINT: tr('Làm thêm vài bài để biết bạn nắm chủ đề này tới đâu.'),
  // V2: hạn mức hỏi gia sư (GET /chat/quota)
  QUOTA_LEFT: (n: number) => tr('Còn {0} lượt', n),
  QUOTA_LEFT_HINT: (n: number, limit: number) => tr('Hôm nay bạn còn {0}/{1} lượt hỏi gia sư.', n, limit),
  QUOTA_OUT: tr('Hôm nay hết lượt hỏi, mình dùng thẻ học nhanh nhé'),
  QUOTA_OUT_ACTION: tr('Mở thẻ học nhanh'),
  // V2 mục 4: trang Học
  GREETING: (hour: number) => hour >= 4 && hour < 12 ? tr('Chào buổi sáng,') : hour >= 12 && hour < 18 ? tr('Chào buổi chiều,') : tr('Chào buổi tối,'),
  LEARN_HEADING: tr('Hôm nay học gì nào?'),
  LEARN_HEADING_NAME: (name: string) => tr('{0}, hôm nay học gì nào?', name),
  CONTINUE_MASTERY: (percent: number) => tr('Đã nắm {0}%', percent),
  SHORTCUT_DUE: (n: number) => tr('{0} thẻ đến hạn', n),
  SHORTCUT_PACKS: (n: number) => tr('{0} gói', n),
  // V2 mục 7: Ôn tập và thẻ lật
  REVIEW_SUBTITLE: tr('Nhớ lâu hơn nhờ ôn đúng lúc'),
  REVIEW_TODAY_TAG: tr('HÔM NAY'),
  FLIP_HINT: tr('Nghĩ đáp án rồi lật thẻ'),
} as const
