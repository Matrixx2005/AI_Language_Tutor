/** Tỷ lệ tương phản WCAG 2.x (hàm thuần). Dùng trong test để kiểm mọi cặp token chữ/nền. */
import type { ContrastPair } from '../styles/tokens'
import { tr } from '../i18n.ts'

/** Ngưỡng WCAG AA: chữ thường 4,5:1; chữ lớn 3:1. */
export const MIN_NORMAL = 4.5
export const MIN_LARGE = 3

export function parseHex(hex: string): [number, number, number] {
  const m = /^#([0-9a-f]{6})$/i.exec(hex.trim())
  if (!m) throw new Error(tr('Màu không hợp lệ: {0}', hex))
  const n = parseInt(m[1], 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function channel(c: number): number {
  const s = c / 255
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
}

export function relativeLuminance(hex: string): number {
  const [r, g, b] = parseHex(hex)
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [relativeLuminance(a), relativeLuminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

export interface ContrastResult extends ContrastPair { ratio: number; required: number; ok: boolean }

export function checkPairs(pairs: ContrastPair[]): ContrastResult[] {
  return pairs.map((p) => {
    const ratio = Math.round(contrastRatio(p.fg, p.bg) * 100) / 100
    const required = p.large ? MIN_LARGE : MIN_NORMAL
    return { ...p, ratio, required, ok: ratio >= required }
  })
}
