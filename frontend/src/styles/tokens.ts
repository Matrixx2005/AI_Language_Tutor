/**
 * Design tokens — Phong cách "Khối xếp đồ chơi" (Tuần 11).
 * Nguồn sự thật duy nhất cho màu; `tokens.css` khai báo đúng các giá trị này dưới dạng CSS variable
 * (test `tokens.test.ts` so khớp hai file và kiểm tra tương phản WCAG AA mọi cặp chữ/nền).
 */
export type Feature = 'chat' | 'learn' | 'review' | 'progress'
/** Bảng màu: thêm tím của Gia sư (V2 mục 3). Các nhóm cũ giữ nguyên giá trị. */
export type PaletteName = Feature | 'tutor'

export interface FeaturePalette {
  /** Màu chủ đạo: chữ/biểu tượng trên nền trắng hoặc nền nhạt; nền của nút chính (chữ trắng). */
  accent: string
  /** Đậm hơn accent: hover của nút, bóng khối, chữ tiêu đề trên nền nhạt. */
  strong: string
  /** Nền nhạt của khối/thẻ thuộc tính năng. */
  soft: string
  /** Viền nhạt. */
  border: string
}

export const FEATURES: Record<PaletteName, FeaturePalette> = {
  chat: { accent: '#17803a', strong: '#0e5a28', soft: '#e8faee', border: '#9bdab0' },
  learn: { accent: '#9c4a00', strong: '#7a3800', soft: '#ffe3bf', border: '#f0b870' },
  review: { accent: '#1b54b8', strong: '#133e8a', soft: '#cfe2ff', border: '#99c0ff' },
  progress: { accent: '#7a5200', strong: '#5c3d00', soft: '#fff0b0', border: '#ebd06b' },
  tutor: { accent: '#5b2db0', strong: '#43208a', soft: '#e9ddff', border: '#c4a8f5' },
}

export const BASE = {
  page: '#fff3dc',
  surface: '#ffffff',
  text: '#2b2a33',
  muted: '#5b5866',
  border: '#e5dbc7',
  onAccent: '#ffffff',
} as const

export const BRICK = {
  cream: '#fff3dc',
  sky: '#bfe3ff',
  grass: '#2e9f4b',
  grassShadow: '#1e7334',
  green: '#17803a',
  greenShadow: '#0e5a28',
  blue: '#2e8cff',
  blueShadow: '#1b54b8',
  orange: '#ffa024',
  orangeShadow: '#c47410',
  yellow: '#ffc800',
  yellowShadow: '#c79a00',
  red: '#f0483e',
  redShadow: '#b72e26',
  locked: '#d9d5cb',
  lockedShadow: '#a8a398',
  demoBg: '#ffe08a',
  demoBorder: '#c79a00',
  errorsSoft: '#ffd6dc',
  errorsBorder: '#f2a4b0',
  errorsText: '#9e1b2e',
  chatStructTitle: '#6b4e00',
  chatExampleBg: '#dff5e3',
  chatMistakeBg: '#ffe4e8',
  chatMistakeTitle: '#8a1f36',
  chatQuizTitle: '#7a3e00',
} as const

export const STATUS = {
  correct: { text: '#0e5a28', soft: '#dcf5e4', border: '#8fd4a4' },
  wrong: { text: '#b72e26', soft: '#ffd6dc', border: '#f2a4b0' },
  warning: { text: '#7a4500', soft: '#ffe08a', border: '#c79a00' },
  info: { text: '#1b54b8', soft: '#cfe2ff', border: '#99c0ff' },
} as const

/** Màu của nhân vật / bong bóng thoại — giữ tên biến để tương thích ngược, cập nhật theo bảng khối xếp. */
export const MASCOT = {
  skin: '#4cc46b',
  skinDark: '#17803a',
  shell: '#ffa024',
  shellDark: '#c47410',
  belly: '#ffe8c2',
  scarf: '#2e8cff',
  ink: '#2b2a33',
  cheek: '#ffb3c1',
  bubbleBg: '#ffffff',
  bubbleText: '#2b2a33',
  bubbleBorder: '#e5dbc7',
} as const

/** Xanh dương của trang Ôn tập (bản gộp mục 7); chế độ tối chỉ đổi nền nhạt. */
export const REVIEW_BLUE = { blue: '#2563d6', dark: '#1b49a3', soft: '#e6efff', softDark: '#1a2c4d' } as const

export const TYPE_SCALE = { xs: '0.85rem', sm: '0.95rem', base: '1.0625rem', lg: '1.25rem', xl: '1.75rem', '2xl': '2.5rem' } as const
export const RADIUS = { sm: '0.875rem', md: '1.125rem', lg: '1.5rem', pill: '9999px' } as const
export const SHADOW = { card: '0 6px 0 #e5dbc7' } as const

export interface ContrastPair {
  name: string
  fg: string
  bg: string
  /** Chữ lớn (≥ 18,66px đậm hoặc ≥ 24px) chỉ cần 3:1; mặc định là chữ thường (4,5:1). */
  large?: boolean
}

/** Chữ trên khối gạch sáng (cam, vàng, demo): luôn tối, ở cả chế độ tối (tối ưu giao diện mục 7). */
export const INK_ON_BRICK = '#2b2a33'

/**
 * Chế độ tối (tối ưu giao diện mục 7 — sau đăng ký): ghi đè CÙNG TÊN biến trong :root[data-theme="dark"].
 * Màu gạch đậm (--brick-green/blue/orange/yellow/red...) giữ nguyên; chỉ đổi nền nhạt và chữ đi kèm.
 * Accent sáng hơn → chữ trên nút accent là màu tối (onAccent).
 */
export const DARK = {
  base: { page: '#16181d', surface: '#22252d', text: '#f3f1ea', muted: '#b9b5c4', border: '#3a3e49', onAccent: '#11161c' },
  features: {
    chat: { accent: '#5fd38a', strong: '#a6f0c1', soft: '#173525', border: '#2f6b48' },
    learn: { accent: '#ffaa55', strong: '#ffd2a3', soft: '#3a2614', border: '#7a4a1c' },
    review: { accent: '#86b6ff', strong: '#c2daff', soft: '#172a4a', border: '#34558f' },
    progress: { accent: '#f2c94c', strong: '#ffe69a', soft: '#362c0d', border: '#6e5a17' },
    tutor: { accent: '#c3a6ff', strong: '#dccbff', soft: '#2c2146', border: '#5f4699' },
  } as Record<PaletteName, FeaturePalette>,
  status: {
    correct: { text: '#8fe3ab', soft: '#163222', border: '#2f7048' },
    wrong: { text: '#ff9aa2', soft: '#3d1a1f', border: '#8a3a44' },
    warning: { text: '#ffd479', soft: '#3a2d0c', border: '#7d6216' },
    info: { text: '#9cc3ff', soft: '#162a48', border: '#355a92' },
  },
  brick: {
    cream: '#16181d', errorsSoft: '#3d1a1f', errorsBorder: '#8a3a44', errorsText: '#ffb3bb',
    chatStructTitle: '#ffe08a', chatExampleBg: '#173525', chatMistakeBg: '#3d1a1f', chatMistakeTitle: '#ffb3bb', chatQuizTitle: '#ffc98a',
  },
} as const

interface Palette {
  base: { page: string; surface: string; text: string; muted: string; onAccent: string }
  features: Record<PaletteName, FeaturePalette>
  status: Record<string, { text: string; soft: string }>
  brick: { errorsText: string; errorsSoft: string; chatStructTitle: string; chatExampleBg: string; chatMistakeBg: string; chatMistakeTitle: string; chatQuizTitle: string }
}

/** Mọi cặp chữ/nền thực sự được dùng trong giao diện, cho một bảng màu. Thêm token mới → thêm cặp ở đây. */
export function contrastPairs(p: Palette): ContrastPair[] {
  const B = p.base
  return [
    { name: 'text/page', fg: B.text, bg: B.page },
    { name: 'text/surface', fg: B.text, bg: B.surface },
    { name: 'muted/surface', fg: B.muted, bg: B.surface },
    { name: 'muted/page', fg: B.muted, bg: B.page },
    ...(Object.entries(p.features) as [PaletteName, FeaturePalette][]).flatMap(([f, c]) => [
      { name: `${f}.accent/surface`, fg: c.accent, bg: B.surface },
      { name: `${f}.accent/page`, fg: c.accent, bg: B.page },
      { name: `${f}.accent/soft`, fg: c.accent, bg: c.soft },
      { name: `${f}.strong/soft`, fg: c.strong, bg: c.soft },
      { name: `${f}.text/soft`, fg: B.text, bg: c.soft },
      { name: `${f}.muted/soft`, fg: B.muted, bg: c.soft },
      { name: `${f}.onAccent/accent`, fg: B.onAccent, bg: c.accent },
      { name: `${f}.onAccent/strong`, fg: B.onAccent, bg: c.strong },
    ]),
    { name: 'brick.onGreen/green', fg: BASE.onAccent, bg: BRICK.green },
    { name: 'brick.onBlue/blue (nút chữ lớn >=20px đậm)', fg: BASE.onAccent, bg: BRICK.blue, large: true },
    { name: 'brick.ink/orange', fg: INK_ON_BRICK, bg: BRICK.orange },
    { name: 'brick.ink/yellow', fg: INK_ON_BRICK, bg: BRICK.yellow },
    { name: 'brick.ink/locked', fg: INK_ON_BRICK, bg: BRICK.locked },
    { name: 'brick.onRed/red (nút chữ lớn >=20px đậm)', fg: BASE.onAccent, bg: BRICK.red, large: true },
    { name: 'brick.ink/demoBg', fg: INK_ON_BRICK, bg: BRICK.demoBg },
    { name: 'brick.errorsText/errorsSoft', fg: p.brick.errorsText, bg: p.brick.errorsSoft },
    { name: 'chat.structTitle/progressSoft', fg: p.brick.chatStructTitle, bg: p.features.progress.soft },
    { name: 'chat.exampleTitle/exampleBg', fg: p.features.chat.strong, bg: p.brick.chatExampleBg },
    { name: 'chat.text/exampleBg', fg: B.text, bg: p.brick.chatExampleBg },
    { name: 'chat.mistakeTitle/mistakeBg', fg: p.brick.chatMistakeTitle, bg: p.brick.chatMistakeBg },
    { name: 'chat.text/mistakeBg', fg: B.text, bg: p.brick.chatMistakeBg },
    { name: 'chat.quizTitle/learnSoft', fg: p.brick.chatQuizTitle, bg: p.features.learn.soft },
    { name: 'mascot.bubbleText/bubbleBg', fg: MASCOT.bubbleText, bg: MASCOT.bubbleBg },
    { name: 'mascot.zText/skin (chữ lớn "z")', fg: MASCOT.skinDark, bg: B.surface, large: true },
    ...Object.entries(p.status).flatMap(([s, c]) => [
      { name: `${s}.text/soft`, fg: c.text, bg: c.soft },
      { name: `${s}.text/surface`, fg: c.text, bg: B.surface },
    ]),
  ]
}

export const CONTRAST_PAIRS: ContrastPair[] = contrastPairs({ base: BASE, features: FEATURES, status: STATUS, brick: BRICK })
export const DARK_CONTRAST_PAIRS: ContrastPair[] = contrastPairs(DARK as unknown as Palette)
