import { notFound } from 'next/navigation'
import { Suspense } from 'react'
import { Public } from '@/features/public'
import { Auth } from '@/features/auth'
const publicPages = [
  'services',
  'how-it-works',
  'customers',
  'technicians',
  'about',
  'contact',
  'faq',
  'privacy',
  'terms',
  'passport',
]
const authPages = ['login', 'register', 'forgot', 'reset', 'verify']
export function generateStaticParams() {
  return [...publicPages, ...authPages].map((page) => ({ page }))
}
export default async function Page({ params }: { params: Promise<{ page: string }> }) {
  const { page } = await params
  if (publicPages.includes(page)) return <Public page={page} />
  if (authPages.includes(page))
    return (
      <Suspense>
        <Auth page={page} />
      </Suspense>
    )
  notFound()
}
