/** "Xóa tài khoản" (Tuần 8 UI): máy chủ CHƯA có chức năng này (tuần này không sửa backend) — nói rõ, không giả vờ xóa. */
import { Link } from 'react-router-dom'
import { Download, Info } from 'lucide-react'

export function AccountDeletePage() {
  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <h1 className="text-2xl font-bold">Xóa tài khoản</h1>
      <div className="status-info flex items-start gap-3 rounded-2xl px-5 py-4" role="note">
        <Info size={20} aria-hidden="true" className="mt-0.5 shrink-0" />
        <div className="space-y-2">
          <p className="font-semibold">Chức năng tự xóa tài khoản chưa có trong bản demo này.</p>
          <p>Nếu bạn muốn xóa tài khoản và toàn bộ dữ liệu học tập, hãy báo cho người quản lý bản demo. Dữ liệu sẽ được xóa thủ công.</p>
          <p>Bạn có thể tải bản sao dữ liệu của mình trước bằng mục <strong>Xem thêm → Xuất dữ liệu</strong>.</p>
        </div>
      </div>
      <Link to="/profile" className="pill-button" data-feature="chat"><Download size={16} aria-hidden="true" />Về trang Hồ sơ</Link>
    </div>
  )
}
