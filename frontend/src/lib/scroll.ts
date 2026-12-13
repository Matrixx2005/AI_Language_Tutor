/** Cuộn tới một vùng rồi đưa focus vào đó (hoặc vào `focusEl` nằm trong vùng); tôn trọng `prefers-reduced-motion` (khi bật thì nhảy thẳng, không trượt). */
export function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

export function scrollAndFocus(el: HTMLElement | null | undefined, focusEl: HTMLElement | null | undefined = el): void {
  if (!el) return
  el.scrollIntoView?.({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'start' })
  ;(focusEl ?? el).focus?.({ preventScroll: true })
}
