// Windows: mở thư mục bằng "f:\..." và "F:\..." khiến vitest nạp hai bản module ("failed to find the current suite").
// Launcher này chuẩn hóa chữ ổ đĩa thành chữ hoa rồi chạy `vitest run` (tham số thêm được chuyển tiếp).
import { spawnSync } from 'node:child_process'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const upper = (p) => p.replace(/^[a-z]:/, (d) => d.toUpperCase())
const root = upper(join(dirname(fileURLToPath(import.meta.url)), '..'))
const bin = join(root, 'node_modules', 'vitest', 'vitest.mjs')
const result = spawnSync(process.execPath, [bin, 'run', ...process.argv.slice(2)], { cwd: root, stdio: 'inherit' })
process.exit(result.status ?? 1)
