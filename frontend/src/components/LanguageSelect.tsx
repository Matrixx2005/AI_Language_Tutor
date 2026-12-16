/** Chọn ngôn ngữ giao diện. Dùng ở thanh trên (đã đăng nhập) và trang đăng nhập. Tên ngôn ngữ luôn viết bằng chính ngôn ngữ đó. */
import { changeUiLanguage, tr, uiLanguage, type UiLanguage } from '../i18n.ts'

export function LanguageSelect() {
  return (
    <>
      <label className="sr-only" htmlFor="ui-language">{tr('Ngôn ngữ giao diện')}</label>
      <select id="ui-language" className="top-select" defaultValue={uiLanguage} onChange={(e) => changeUiLanguage(e.target.value as UiLanguage)}>
        <option value="vi" lang="vi">Tiếng Việt</option>
        <option value="en" lang="en">English</option>
      </select>
    </>
  )
}
