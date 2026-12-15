/**
 * Lưu nháp câu trả lời của Đề luyện (thuần, test được). Mỗi lần gửi TOÀN BỘ câu trả lời nên chỉ cần bản mới nhất:
 * gộp các thay đổi gần nhau, không bao giờ có hai yêu cầu chạy song song (bản cũ không ghi đè bản mới).
 */
export type Answers = Record<string, string>
export type SaveState = 'saved' | 'pending' | 'error'

export interface AnswerSaver {
  /** Có thay đổi mới: gửi sau `delayMs`. */
  queue: (answers: Answers) => void
  /** Gửi ngay phần chưa lưu. true = mọi thứ đã lưu xong. */
  flush: () => Promise<boolean>
  /** Bỏ phần chưa gửi và chờ yêu cầu đang chạy (dùng trước khi nộp bài, vì nộp bài gửi đủ câu trả lời). */
  stop: () => Promise<void>
}

export function createAnswerSaver(send: (answers: Answers) => Promise<unknown>, onState: (s: SaveState) => void = () => {}, delayMs = 600): AnswerSaver {
  let pending: Answers | null = null
  let timer: ReturnType<typeof setTimeout> | null = null
  let running: Promise<boolean> | null = null

  const clear = () => { if (timer) clearTimeout(timer); timer = null }

  async function drain(): Promise<boolean> {
    while (pending) {
      const batch = pending
      pending = null
      try {
        await send(batch)
      } catch {
        pending = pending ?? batch // giữ lại để lần sau gửi tiếp
        onState('error')
        return false
      }
    }
    onState('saved')
    return true
  }

  async function flush(): Promise<boolean> {
    clear()
    if (running) { const ok = await running; return pending ? flush() : ok }
    if (!pending) return true
    running = drain()
    try { return await running } finally { running = null }
  }

  return {
    queue(answers) {
      pending = { ...answers }
      onState('pending')
      clear()
      timer = setTimeout(() => { void flush() }, delayMs)
    },
    flush,
    async stop() {
      clear()
      pending = null
      if (running) await running
      pending = null
    },
  }
}
