import { Desk } from '@/features/desk'
export default async function Workspace({ params }: { params: Promise<{ view?: string[] }> }) {
  const { view } = await params
  return <Desk key={view?.join('/')} view={view?.[0] || 'overview'} id={view?.[1]} />
}
