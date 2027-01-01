import '@fontsource-variable/inter'
import '@fontsource-variable/manrope'
import './globals.css'
import type { Metadata } from 'next'
import { Provider } from '@/components/provider'
export const metadata: Metadata = {
  title: 'FixSure · Home appliance repair',
  description: 'Reliable repairs. Verified professionals. Complete transparency.',
}
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Provider>{children}</Provider>
      </body>
    </html>
  )
}
