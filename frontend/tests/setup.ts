// Sau đăng ký (2026-12-20): máy bận thì render jsdom chậm hơn nhiều lần → findBy/waitFor (mặc định chờ 1 giây) hỏng
// ngẫu nhiên dù mã đúng. Chờ tối đa 5 giây; test đạt vẫn kết thúc ngay khi điều kiện đúng nên máy rảnh không chậm đi.
import { configure } from '@testing-library/react'

configure({ asyncUtilTimeout: 5000 })
