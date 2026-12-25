/**
 * Bộ biểu tượng chung (bản gộp mục 3): SVG nội tuyến, nét 2px bo tròn, màu theo chữ (currentColor).
 * Mặc định là trang trí (aria-hidden); icon đứng một mình thì truyền `label` để có tên cho trình đọc màn hình.
 */
export const ICON_PATHS = {
  book: 'M12 7v13M12 7C10 5 6.5 4.5 3 5v13c3.500-.5 7 0 9 2 2-2 5.500-2.500 9-2V5c-3.500-.5-7 0-9 2z',
  cards: 'M9 8h10a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2zM17 4.500A2 2 0 0 0 15.200 3H5a2 2 0 0 0-2 2v10a2 2 0 0 0 1 1.700',
  pen: 'M4 20l1-4.500L16.500 4a2.100 2.100 0 0 1 3 0l.5.5a2.100 2.100 0 0 1 0 3L8.500 19 4 20zM14 6.500l3.500 3.500',
  bolt: 'M13 2.500L4.500 13.500H11l-1 8 8.500-11H12l1-8z',
  target: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.500a4.500 4.500 0 1 0 0 9 4.500 4.500 0 0 0 0-9zM12 12h.01',
  medal: 'M12 9a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM8.500 10L5 3h5l2 4 2-4h5l-3.500 7M12 13v4',
  trophy: 'M7 4h10v5a5 5 0 0 1-10 0V4zM7 6H4a3 3 0 0 0 3.500 4M17 6h3a3 3 0 0 1-3.500 4M12 14v4M8 21h8M9.500 18h5',
  clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.500V12l3 2',
  flame: 'M12 3c.5 3.500 5.500 6 5.500 11a5.500 5.500 0 0 1-11 0c0-2 1-3.500 2-4.500.3 1.500 1 2.300 2 2.500C10 9 10 6 12 3z',
  bulb: 'M9 17c0-2-3-3.500-3-7.500a6 6 0 0 1 12 0C18 13.500 15 15 15 17H9zM10 21h4',
  mic: 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21M9 21h6',
  chat: 'M4 5h12a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H9l-4 3.500V15H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zM21.500 10v7a2 2 0 0 1-2 2H19v2.500L16 19h-3M7 10h.01M11 10h.01',
  compass: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM15.500 8.500l-2 5-5 2 2-5 5-2z',
  home: 'M4 11l8-7 8 7M6 9.500V20h12V9.500M10 20v-6h4v6',
  box: 'M12 3l8 4.500v9L12 21l-8-4.500v-9L12 3zM4 7.500l8 4.500 8-4.500M12 12v9',
  headphones: 'M4 15v-3a8 8 0 0 1 16 0v3M4 14h3v6H6a2 2 0 0 1-2-2v-4zM20 14h-3v6h1a2 2 0 0 0 2-2v-4z',
} as const

export type IconName = keyof typeof ICON_PATHS
export type IconTone = 'blue' | 'orange' | 'green' | 'red' | 'yellow'

export function Icon({ name, size = 24, label, className }: { name: IconName; size?: number; label?: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
      className={className} focusable="false" {...(label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true })}>
      <path d={ICON_PATHS[name]} />
    </svg>
  )
}

/** Ô biểu tượng: nền nhạt theo loại, nét đậm cùng tông (cặp *-strong / *-soft đã kiểm tương phản). */
export function IconTile({ name, tone, size = 22 }: { name: IconName; tone: IconTone; size?: number }) {
  return <span className={`icon-tile icon-tile--${tone}`} aria-hidden="true"><Icon name={name} size={size} /></span>
}
