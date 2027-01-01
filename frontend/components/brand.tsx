import Link from 'next/link'
export function Brand() {
  return (
    <Link className="brand" href="/" aria-label="FixSure home">
      <svg width="36" height="39" viewBox="0 0 42 46" aria-hidden>
        <path d="M21 1 40 8v14q0 14-19 23Q2 36 2 22V8Z" fill="#175df6" />
        <path d="M21 1 2 8v14q0 14 19 23Z" fill="#0947d9" />
        <path
          d="m12 22 6 6 13-14"
          fill="none"
          stroke="white"
          strokeWidth="5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span>
        Fix<b>Sure</b>
      </span>
    </Link>
  )
}
export function Product({ position }: { position: number }) {
  const i = position > 8 ? 8 : position
  return (
    <span
      aria-hidden
      className="product"
      style={{ backgroundPosition: (i % 3) * 50 + '% ' + Math.floor(i / 3) * 50 + '%' }}
    />
  )
}
