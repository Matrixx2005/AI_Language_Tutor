// Test component (Tuần 7A): jsdom + Testing Library. Test hàm thuần vẫn chạy bằng node:test (tests/*.test.ts).
// Chạy qua tests/run-vitest.mjs (xử lý chữ ổ đĩa trên Windows).
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['tests/components/**/*.test.tsx'],
    restoreMocks: true,
  },
})
