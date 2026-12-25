/** Pháo giấy CSS thuần, < 2 giây, chỉ trang trí (aria-hidden); tắt khi giảm chuyển động. Đặt trong khung position: relative/sticky. */
export function Confetti() {
  return (
    <span className="confetti" aria-hidden="true">
      {Array.from({ length: 14 }, (_, i) => <span key={i} style={{ '--i': i } as React.CSSProperties} />)}
    </span>
  )
}
