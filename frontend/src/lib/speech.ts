/**
 * Tuần 10 (C2–C4): Lớp bọc Web Speech API (chỉ phát âm tiếng Anh, KHÔNG autoplay, KHÔNG micro).
 * Ưu tiên giọng cục bộ (`voice.localService === true`) để giữ quyền riêng tư; không có giọng → báo false
 * để giao diện chuyển sang chế độ "đọc rồi gõ lại".
 */

export interface SpeechVoiceLike {
  lang: string
  localService: boolean
  name: string
}

/** Chọn giọng tiếng Anh ưu tiên cục bộ (localService=true), sau đó en-US/en-GB, cuối cùng bất kỳ en*. */
export function pickEnglishVoice<T extends SpeechVoiceLike>(voices: readonly T[]): T | null {
  const english = voices.filter((v) => /^en(-|_|$)/i.test(v.lang))
  if (english.length === 0) return null
  const localPreferred = english.find((v) => v.localService && /^en[-_](US|GB)/i.test(v.lang))
  if (localPreferred) return localPreferred
  const anyLocal = english.find((v) => v.localService)
  if (anyLocal) return anyLocal
  return english.find((v) => /^en[-_](US|GB)/i.test(v.lang)) ?? english[0]
}

export function isSpeechSupported(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined'
}

export function speakEnglish(text: string, rate = 1.0): boolean {
  if (!isSpeechSupported() || !text.trim()) return false
  try {
    const synth = window.speechSynthesis
    synth.cancel()
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = 'en-US'
    utter.rate = Math.min(1.2, Math.max(0.5, rate))
    const chosen = pickEnglishVoice(synth.getVoices())
    if (chosen) utter.voice = chosen
    synth.speak(utter)
    return true
  } catch {
    return false
  }
}
