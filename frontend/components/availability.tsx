import Link from 'next/link'
import { Brand } from '@/components/brand'

// A Vercel deployment must never send account requests to an unassigned API hostname.
export const catalogueOnly = process.env.NEXT_PUBLIC_CATALOGUE_ONLY === 'true'

export function Unavailable() {
  return (
    <main className="narrow block-section stack">
      <Brand />
      <h1>Bookings are temporarily unavailable</h1>
      <p>You can browse our services while the account and booking system is offline.</p>
      <Link className="link" href="/services">
        Browse services
      </Link>
    </main>
  )
}
