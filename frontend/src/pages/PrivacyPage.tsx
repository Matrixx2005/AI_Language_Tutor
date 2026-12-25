/** Trang tĩnh Chính sách riêng tư (tóm tắt docs/PRIVACY_NOTES.md) — xem được cả khi chưa đăng nhập. */
import { ArrowLeft, ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { tr } from '../i18n.ts'

export function PrivacyPage() {
  const backTo = api.hasToken ? '/learn' : '/login'
  const backLabel = api.hasToken ? tr('Quay lại học') : tr('Quay lại đăng nhập')
  return (
    <article className="mx-auto max-w-2xl space-y-5" data-feature="explore">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">{tr('Chính sách riêng tư (bản demo)')}</h1>
        <Link to={backTo} className="ghost-button"><ArrowLeft size={16} aria-hidden="true" />{backLabel}</Link>
      </div>

      <section className="status-warning flex items-start gap-3 rounded-2xl px-5 py-4" role="note">
        <ShieldAlert size={20} aria-hidden="true" className="mt-0.5 shrink-0" />
        <div className="space-y-1.5 text-sm">
          <p className="font-bold">{tr('Lưu ý quan trọng về gói Gemini miễn phí')}</p>
          <p>{tr('Ứng dụng demo này dùng Google Gemini API gói miễn phí. Nội dung bạn gửi tới gia sư AI hoặc bài tập chấm bằng AI có thể được Google dùng để cải thiện sản phẩm và có thể được người đánh giá đọc.')}</p>
          <p className="font-semibold">{tr('Đừng nhập thông tin cá nhân (họ tên đầy đủ, số điện thoại, địa chỉ, số giấy tờ) vào ô chat hay bài làm. Không dùng bản demo này với trẻ em.')}</p>
        </div>
      </section>

      <section className="card space-y-3 p-5 text-sm">
        <h2 className="text-lg font-bold">{tr('1. Dữ liệu gửi tới dịch vụ AI')}</h2>
        <p>{tr('Khi hỏi gia sư AI hoặc nộp bài dịch/sửa lỗi, máy chủ gửi câu hỏi, câu trả lời bài tập và ngữ cảnh học tập tóm tắt (trình độ, tên chủ đề cần luyện thêm) tới Gemini. Máy chủ')}{' '}<strong>{tr('không')}</strong>{' '}{tr('gửi email, mật khẩu hay tên hiển thị của bạn.')}</p>
        <p>{tr('Với tài khoản người lớn, câu hỏi (đã che email, số điện thoại) có thể được gửi thêm tới Jev của TypeSafe AI để chọn bài học phù hợp.')}</p>
      </section>

      <section className="card space-y-3 p-5 text-sm">
        <h2 className="text-lg font-bold">{tr('2. Dữ liệu lưu trên máy chủ demo')}</h2>
        <p>{tr('Máy chủ lưu email, mật khẩu đã băm (Argon2id), hồ sơ học tập, lịch sử chat, bài làm, lịch ôn và phản hồi 👍/👎 để ứng dụng hoạt động. Nhật ký hệ thống không ghi nội dung học tập hay mật khẩu.')}</p>
      </section>

      <section className="card space-y-3 p-5 text-sm">
        <h2 className="text-lg font-bold">{tr('3. Quyền kiểm soát của bạn')}</h2>
        <p>{tr('Sau khi đăng nhập, bạn có thể tải bản sao dữ liệu của mình tại')}{' '}<strong>{tr('Xem thêm → Xuất dữ liệu')}</strong>{tr(', hoặc liên hệ người quản lý bản demo để yêu cầu xóa toàn bộ dữ liệu.')}</p>
      </section>
    </article>
  )
}
