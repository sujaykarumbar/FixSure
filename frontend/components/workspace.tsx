import { useEffect, useRef, useState, type ComponentProps, type ReactNode } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import * as Dialog from '@radix-ui/react-dialog'
import { Download as DownloadLucide, Inbox, X, ChevronRight } from 'lucide-react'
import Link from 'next/link'
import { useApi } from '@/hooks/useApi'
import { api, download, upload } from '@/services/api'
import { date, words } from '@/lib/utils'
import type { Job } from '@/types'
import { Button } from './ui/button'
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <Inbox size={24} />
      {children}
    </div>
  )
}
export function Loading({ error }: { error?: Error | null }) {
  return error ? (
    <div className="error">
      {error.message} <button onClick={() => location.reload()}>Retry</button>
    </div>
  ) : (
    <div className="skeleton animate-pulse" aria-label="Loading" />
  )
}
export function Badge({ text }: { text: string }) {
  return <span className={'badge ' + text}>{words(text)}</span>
}
export function Card({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section className="card stack">
      {title && <h3>{title}</h3>}
      {children}
    </section>
  )
}
export function Modal({
  label,
  title,
  children,
  variant = 'outline',
}: {
  label: string
  title?: string
  children: ReactNode
  variant?: ComponentProps<typeof Button>['variant']
}) {
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>
        <Button variant={variant} size="sm">
          {label}
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content aria-describedby={undefined} className="modal stack">
          <div className="split">
            <Dialog.Title>{title || label}</Dialog.Title>
            <Dialog.Close aria-label="Close">
              <X size={20} />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
export const val = (f: FormData, k: string) => String(f.get(k) || '').trim()
export async function fileId(f: FormData, k: string, purpose: string, old?: string) {
  const a = f.get(k)
  return a instanceof File && a.size ? (await upload(a, purpose)).id : old || null
}
export function Field({
  label,
  required = true,
  ...props
}: ComponentProps<'input'> & { label: string }) {
  return (
    <label>
      {label}
      <input required={required} {...props} />
    </label>
  )
}
export function PhotoInput({
  label = 'Photo',
  name = 'photo',
  required = false,
  doc = false,
}: {
  label?: string
  name?: string
  required?: boolean
  doc?: boolean
}) {
  return (
    <Field
      label={label + ' · up to 4 MB'}
      name={name}
      type="file"
      required={required}
      accept={'image/png,image/jpeg,image/webp' + (doc ? ',application/pdf' : '')}
    />
  )
}
export function Text({ label, name = 'body', value }: { label: string; name?: string; value?: string }) {
  return (
    <label>
      {label}
      <textarea name={name} defaultValue={value} minLength={3} required maxLength={2000} />
    </label>
  )
}
export function Form({
  children,
  run,
  label = 'Save changes',
  feedback = 'Saved',
  variant = 'default',
}: {
  children?: ReactNode
  run: (f: FormData) => Promise<unknown>
  label?: string
  feedback?: string
  variant?: ComponentProps<typeof Button>['variant']
}) {
  const cache = useQueryClient()
  const task = useMutation({ mutationFn: run, onSuccess: () => cache.invalidateQueries() })
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        if (!task.isPending) task.mutate(new FormData(e.currentTarget))
      }}
    >
      {children}
      {task.isError && (
        <div className="error" role="alert">
          {task.error.message}
        </div>
      )}
      {task.isSuccess && feedback && (
        <div role="status" className="success">
          {feedback}
        </div>
      )}
      <Button disabled={task.isPending} variant={variant}>
        {task.isPending ? 'Working…' : label}
      </Button>
    </form>
  )
}
export function Act({
  label,
  path,
  body,
  action,
  variant = 'outline',
}: {
  label: string
  path?: string
  body?: unknown
  action?: () => Promise<unknown>
  variant?: ComponentProps<typeof Button>['variant']
}) {
  const cache = useQueryClient()
  const task = useMutation({
    mutationFn: () => (action ? action() : api(path!, 'POST', body)),
    onSuccess: () => cache.invalidateQueries(),
  })
  return (
    <span className="action">
      <Button
        type="button"
        size="sm"
        variant={variant}
        disabled={task.isPending}
        onClick={() => task.mutate()}
      >
        {task.isPending ? 'Working…' : label}
      </Button>
      {task.isSuccess && <small role="status">Updated</small>}
      {task.error && (
        <small className="error" role="alert">
          {task.error.message}
        </small>
      )}
    </span>
  )
}
export function Reason({
  label,
  path,
  method = 'POST',
  extra = {},
  hint,
}: {
  label: string
  path: string
  method?: string
  extra?: object
  hint?: string
}) {
  return (
    <Modal label={label}>
      <Form
        run={(f) => api(path, method, { reason: val(f, 'reason'), ...extra })}
        label="Confirm"
        feedback="Decision recorded. Close to continue."
      >
        {hint && <p>{hint}</p>}
        <Text name="reason" label="Reason or resolution" />
      </Form>
    </Modal>
  )
}
export function FileView({
  id,
  mime = 'image/jpeg',
  label = 'Attachment',
}: {
  id: string
  mime?: string
  label?: string
}) {
  const q = useApiBlob(id)
  const anchor = useRef<HTMLAnchorElement>(null),
    video = useRef<HTMLVideoElement>(null)
  useEffect(() => {
    if (!q.data) return
    const url = URL.createObjectURL(q.data)
    if (anchor.current) {
      anchor.current.href = url
      anchor.current.style.backgroundImage = 'url(' + url + ')'
    }
    if (video.current) video.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [q.data])
  if (!q.data) return <small>{q.error?.message || 'Loading file…'}</small>
  return (
    <figure className="file">
      {mime === 'video/mp4' ? (
        <video ref={video} controls />
      ) : (
        <a ref={anchor} target="_blank" rel="noreferrer" aria-label={label} />
      )}
      <figcaption>{label}</figcaption>
    </figure>
  )
}
import { useQuery } from '@tanstack/react-query'
function useApiBlob(id: string) {
  return useQuery({
    queryKey: ['file', id],
    queryFn: () => api<Blob>('/files/' + id, 'GET', undefined, true, true),
    staleTime: Infinity,
  })
}
export function Download({ path, label, name }: { path: string; label: string; name: string }) {
  const op = useMutation({ mutationFn: () => download(path, name) })
  return (
    <span className="action">
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={op.isPending}
        onClick={() => op.mutate()}
      >
        <DownloadIcon />
        {label}
      </Button>
      {op.error && <small className="error">{op.error.message}</small>}
    </span>
  )
}
function DownloadIcon() {
  return <DownloadLucide size={15} />
}
export function Paged<T extends { id: string }>({
  path,
  render,
  empty = 'No records yet.',
}: {
  path: string
  render: (item: T) => ReactNode
  empty?: string
}) {
  const [page, setPage] = useState(0)
  const q = useApi<T[]>(
    path + (path.includes('?') ? '&' : '?') + 'limit=20&offset=' + page * 20,
    true,
    path.startsWith('/bookings') || path.startsWith('/notifications') ? 6000 : 30000,
  )
  if (!q.data) return <Loading error={q.error} />
  return (
    <div className="stack">
      {!q.data.length && <Empty>{empty}</Empty>}
      {q.data.map((i) => (
        <div key={i.id}>{render(i)}</div>
      ))}
      {(page > 0 || q.data.length === 20) && (
        <div className="split">
          <Button variant="outline" disabled={!page} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <small>Page {page + 1}</small>
          <Button disabled={q.data.length < 20} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      )}
    </div>
  )
}
export function JobLink({ job: j }: { job: Job }) {
  return (
    <Link className="jobline" href={'/desk/jobs/' + j.id}>
      <div>
        <strong>
          {j.device.brand} · {j.device.category}
        </strong>
        <small>
          {date(j.appointment)} · {j.pin}
        </small>
      </div>
      <Badge text={j.status} />
      <ChevronRight size={17} />
    </Link>
  )
}
