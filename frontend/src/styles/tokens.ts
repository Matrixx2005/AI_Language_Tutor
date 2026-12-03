/**
 * Design tokens — Phong cách "Khối xếp đồ chơi" (Tuần 11).
 * Nguồn sự thật duy nhất cho màu; `tokens.css` khai báo đúng các giá trị này dưới dạng CSS variable
 * (test `tokens.test.ts` so khớp hai file và kiểm tra tương phản WCAG AA mọi cặp chữ/nền).
 */
export type Feature = 'chat' | 'learn' | 'review' | 'progress'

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

export const FEATURES: Record<Feature, FeaturePalette> = {
  chat: { accent: '#17803a', strong: '#0e5a28', soft: '#e8faee', border: '#9bdab0' },
  learn: { accent: '#9c4a00', strong: '#7a3800', soft: '#ffe3bf', border: '#f0b870' },
  review: { accent: '#1b54b8', strong: '#133e8a', soft: '#cfe2ff', border: '#99c0ff' },
  progress: { accent: '#7a5200', strong: '#5c3d00', soft: '#fff0b0', border: '#ebd06b' },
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

/** Mọi cặp chữ/nền thực sự được dùng trong giao diện. Thêm token mới → thêm cặp ở đây. */
export const CONTRAST_PAIRS: ContrastPair[] = [
  { name: 'text/page', fg: BASE.text, bg: BASE.page },
  { name: 'text/surface', fg: BASE.text, bg: BASE.surface },
  { name: 'muted/surface', fg: BASE.muted, bg: BASE.surface },
  { name: 'muted/page', fg: BASE.muted, bg: BASE.page },
  ...(Object.entries(FEATURES) as [Feature, FeaturePalette][]).flatMap(([f, p]) => [
    { name: `${f}.accent/surface`, fg: p.accent, bg: BASE.surface },
    { name: `${f}.accent/soft`, fg: p.accent, bg: p.soft },
    { name: `${f}.strong/soft`, fg: p.strong, bg: p.soft },
    { name: `${f}.text/soft`, fg: BASE.text, bg: p.soft },
    { name: `${f}.muted/soft`, fg: BASE.muted, bg: p.soft },
    { name: `${f}.onAccent/accent`, fg: BASE.onAccent, bg: p.accent },
    { name: `${f}.onAccent/strong`, fg: BASE.onAccent, bg: p.strong },
  ]),
  { name: 'brick.onGreen/green', fg: BASE.onAccent, bg: BRICK.green },
  { name: 'brick.onBlue/blue (nút chữ lớn >=20px đậm)', fg: BASE.onAccent, bg: BRICK.blue, large: true },
  { name: 'brick.text/orange', fg: BASE.text, bg: BRICK.orange },
  { name: 'brick.text/yellow', fg: BASE.text, bg: BRICK.yellow },
  { name: 'brick.onRed/red (nút chữ lớn >=20px đậm)', fg: BASE.onAccent, bg: BRICK.red, large: true },
  { name: 'brick.text/demoBg', fg: BASE.text, bg: BRICK.demoBg },
  { name: 'brick.errorsText/errorsSoft', fg: BRICK.errorsText, bg: BRICK.errorsSoft },
  { name: 'chat.structTitle/progressSoft', fg: BRICK.chatStructTitle, bg: FEATURES.progress.soft },
  { name: 'chat.exampleTitle/exampleBg', fg: FEATURES.chat.strong, bg: BRICK.chatExampleBg },
  { name: 'chat.mistakeTitle/mistakeBg', fg: BRICK.chatMistakeTitle, bg: BRICK.chatMistakeBg },
  { name: 'chat.quizTitle/learnSoft', fg: BRICK.chatQuizTitle, bg: FEATURES.learn.soft },
  { name: 'mascot.bubbleText/bubbleBg', fg: MASCOT.bubbleText, bg: MASCOT.bubbleBg },
  { name: 'mascot.zText/skin (chữ lớn "z")', fg: MASCOT.skinDark, bg: BASE.surface, large: true },
  ...Object.entries(STATUS).flatMap(([s, c]) => [
    { name: `${s}.text/soft`, fg: c.text, bg: c.soft },
    { name: `${s}.text/surface`, fg: c.text, bg: BASE.surface },
  ]),
]
