/**
 * Design tokens (Tuần 7A). Nguồn sự thật cho màu; `tokens.css` khai báo đúng các giá trị này dưới dạng CSS variable
 * (test `tokens.test.ts` so khớp hai file và kiểm tra tương phản mọi cặp chữ/nền trong CONTRAST_PAIRS).
 *
 * Màu theo tính năng: Chat xanh lá, Bài tập cam, Ôn tập xanh lam, Tiến bộ (dashboard) trung tính ấm.
 */
export type Feature = 'chat' | 'learn' | 'review' | 'progress'

export interface FeaturePalette {
  /** Màu chủ đạo: chữ/biểu tượng trên nền trắng hoặc nền nhạt; nền của nút chính (chữ trắng). */
  accent: string
  /** Đậm hơn accent: hover của nút, chữ tiêu đề trên nền nhạt. */
  strong: string
  /** Nền nhạt của khối/thẻ thuộc tính năng. */
  soft: string
  /** Viền nhạt. */
  border: string
}

export const FEATURES: Record<Feature, FeaturePalette> = {
  chat: { accent: '#1f6f50', strong: '#155a40', soft: '#e8f5ee', border: '#c6e3d3' },
  learn: { accent: '#b4530a', strong: '#8a3f07', soft: '#fff3e6', border: '#f6d3ad' },
  review: { accent: '#1d5fa8', strong: '#164a84', soft: '#e9f1fb', border: '#c3d8f1' },
  progress: { accent: '#6b4f3a', strong: '#523b2b', soft: '#f6f0e9', border: '#e4d6c7' },
}

export const BASE = {
  page: '#f5f7f2',
  surface: '#ffffff',
  text: '#19342d',
  muted: '#55675f',
  border: '#dfe7e0',
  onAccent: '#ffffff',
} as const

export const STATUS = {
  correct: { text: '#166534', soft: '#e3f6e8', border: '#a7dcb6' },
  wrong: { text: '#9f1239', soft: '#fdeaee', border: '#f3b9c6' },
  warning: { text: '#8a4b06', soft: '#fdf3d7', border: '#efd38c' },
  info: { text: '#1d5fa8', soft: '#e9f1fb', border: '#c3d8f1' },
} as const

/** Màu của Rùa Bảo (Tuần 8 UI) — nhân vật nguyên bản; chỉ phần bong bóng thoại có chữ (có kiểm tra tương phản). */
export const MASCOT = {
  skin: '#8fcf9f',
  skinDark: '#3d7a52',
  shell: '#d9a24e',
  shellDark: '#8a5a1c',
  belly: '#f6e7c1',
  scarf: '#3f7fc7',
  ink: '#2b3b33',
  cheek: '#f2a3a0',
  bubbleBg: '#fffaf0',
  bubbleText: '#19342d',
  bubbleBorder: '#e8c98f',
} as const

export const TYPE_SCALE = { xs: '0.75rem', sm: '0.875rem', base: '1rem', lg: '1.125rem', xl: '1.375rem', '2xl': '1.75rem' } as const
export const RADIUS = { sm: '0.5rem', md: '0.85rem', lg: '1.25rem', pill: '9999px' } as const
export const SHADOW = { card: '0 1px 2px rgb(25 52 45 / 6%), 0 4px 16px rgb(25 52 45 / 5%)' } as const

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
  { name: 'mascot.bubbleText/bubbleBg', fg: MASCOT.bubbleText, bg: MASCOT.bubbleBg },
  { name: 'mascot.zText/skin (chữ lớn "z")', fg: MASCOT.skinDark, bg: BASE.surface, large: true },
  ...Object.entries(STATUS).flatMap(([s, c]) => [
    { name: `${s}.text/soft`, fg: c.text, bg: c.soft },
    { name: `${s}.text/surface`, fg: c.text, bg: BASE.surface },
  ]),
]
