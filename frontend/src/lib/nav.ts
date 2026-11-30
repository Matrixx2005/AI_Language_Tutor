/** Huy hiệu số bài ôn trên thanh điều hướng: ẩn khi 0/không rõ, "9+" khi nhiều. */
export function badgeText(count: number | null | undefined): string | null {
  if (count == null || count <= 0 || !Number.isFinite(count)) return null
  return count > 9 ? '9+' : String(Math.floor(count))
}
