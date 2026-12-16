/** Trạng thái Bạn đồng hành phía client — đồng bộ với hồ sơ backend (GET /me, PATCH /me/buddy). */
import { useEffect, useState } from 'react'
import {
  BUDDY_DEFAULT_NAME,
  BUDDY_PALETTE,
  type BuddyColor,
  type BuddyKind,
} from '../components/buddy/Buddy'

export interface BuddyState {
  kind: BuddyKind
  color: BuddyColor
  name: string
}

export const DEFAULT_BUDDY: BuddyState = {
  kind: 'dino',
  color: 'cam',
  name: BUDDY_DEFAULT_NAME.dino,
}

const STORAGE_KEY = 'alt_buddy_state'
const DEFAULT_NAMES = ['Bé Mèo', 'Rùa Bảo', 'Thỏ Bông', 'Kitty', 'Shelly', 'Fluffy'] // i18n-ignore
const VALID_KINDS: BuddyKind[] = ['dino', 'turtle', 'bunny']
const VALID_COLORS: BuddyColor[] = Object.keys(BUDDY_PALETTE) as BuddyColor[]

export function isBuddyKind(v: unknown): v is BuddyKind {
  return typeof v === 'string' && (VALID_KINDS as string[]).includes(v)
}

export function isBuddyColor(v: unknown): v is BuddyColor {
  return typeof v === 'string' && (VALID_COLORS as string[]).includes(v)
}

export function normalizeBuddy(input?: Partial<BuddyState> | null): BuddyState {
  const kind: BuddyKind = isBuddyKind(input?.kind) ? input.kind : DEFAULT_BUDDY.kind
  const color: BuddyColor = isBuddyColor(input?.color) ? input.color : DEFAULT_BUDDY.color
  const rawName = typeof input?.name === 'string' ? input.name.trim() : ''
  // Tên mặc định đi theo ngôn ngữ giao diện; tên người học tự đặt thì giữ nguyên.
  const name = rawName && !DEFAULT_NAMES.includes(rawName) ? rawName.slice(0, 14) : BUDDY_DEFAULT_NAME[kind]
  return { kind, color, name }
}

export function readStoredBuddy(): BuddyState {
  try {
    const raw = globalThis.localStorage?.getItem(STORAGE_KEY)
    if (!raw) return DEFAULT_BUDDY
    return normalizeBuddy(JSON.parse(raw))
  } catch {
    return DEFAULT_BUDDY
  }
}

export function saveStoredBuddy(next: Partial<BuddyState>): BuddyState {
  const normalized = normalizeBuddy(next)
  try {
    globalThis.localStorage?.setItem(STORAGE_KEY, JSON.stringify(normalized))
  } catch {
    // bỏ qua khi localStorage bị chặn
  }
  try {
    globalThis.dispatchEvent?.(new Event('buddy-changed'))
  } catch {
    // môi trường node:test
  }
  return normalized
}

export function useBuddy(): BuddyState {
  const [buddy, setBuddy] = useState<BuddyState>(() => readStoredBuddy())
  useEffect(() => {
    const onChange = () => setBuddy(readStoredBuddy())
    window.addEventListener('buddy-changed', onChange)
    return () => window.removeEventListener('buddy-changed', onChange)
  }, [])
  return buddy
}
