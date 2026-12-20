// Test component (Tuần 7A): jsdom + Testing Library. Test hàm thuần vẫn chạy bằng node:test (tests/*.test.ts).
// Chạy qua tests/run-vitest.mjs (xử lý chữ ổ đĩa trên Windows).
import { cpus } from 'node:os'
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['tests/components/**/*.test.tsx'],
    restoreMocks: true,
    // Chống chập chờn khi máy bận (2026-12-20: 3–29 test quá giờ, cả bộ 33–156 giây thay vì ~9 giây).
    setupFiles: ['tests/setup.ts'], // findBy/waitFor chờ tối đa 5 giây
    testTimeout: 30_000,
    hookTimeout: 30_000,
    // Mỗi file một jsdom riêng, rất tốn CPU: chạy song song tối đa nửa số luồng CPU (≤ 8) để không tự làm nghẽn máy.
    maxWorkers: Math.min(8, Math.max(1, Math.floor(cpus().length / 2))),
  },
})
