'use client'
import { useEffect, useState } from 'react'
import { Bell, BellRing, X, MessageCircle } from 'lucide-react'
import Link from 'next/link'
import { useQueryClient, useMutation } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Card, Form, Text, Loading, val } from '@/components/workspace'
import { api } from '@/services/api'
import { useApi } from '@/hooks/useApi'
import { date } from '@/lib/utils'
import type { Notice, User, Row } from '@/types'

type Live = { cursor: string; unread: number; latest: Notice | null }
type PushState = { public_key: string | null; enabled: boolean }
export type Enquiry = Row & {
  email: string
  name: string
  body: string
  reply: string | null
  user_id: string | null
  updated_at: string
}
type Support = { staffed: boolean; setup: boolean; messages: Enquiry[] }

function destination(n: Notice) {
  return n.target || (n.booking_id ? '/desk/jobs/' + n.booking_id : '/desk/notifications')
}

export function LiveBell({ user }: { user: User }) {
  const cache = useQueryClient()
  const [unread, count] = useState(0)
  const [toast, show] = useState<Notice | null>(null)
  const [offline, setOffline] = useState(false)
  useEffect(() => {
    const key = 'fixsure-cursor-' + user.id
    let previous = sessionStorage.getItem(key) || ''
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function wait() {
      const signal = controller.signal
      try {
        const state = await api<Live>(
          '/notifications/live' + (previous && !first ? '?after=' + encodeURIComponent(previous) : ''),
          'GET',
          undefined,
          true,
          false,
          signal,
        )
        if (signal.aborted) return
        setOffline(false)
        count(state.unread)
        const old = previous
        previous = state.cursor
        sessionStorage.setItem(key, previous)
        if (old !== previous) {
          if (old && state.latest && !state.latest.seen && !old.startsWith(state.latest.id)) {
            show(state.latest)
          }
          if (!state.unread) show(null)
          if (old || state.unread)
            void cache.invalidateQueries({
              predicate: (q) => {
                const p = String(q.queryKey[0])
                return [
                  '/notifications',
                  '/bookings',
                  '/dashboard',
                  '/me',
                  '/support',
                  '/admin/users',
                  '/admin/list/contact',
                  '/technicians',
                ].some((s) => p.startsWith(s))
              },
            })
        }
        first = false
        timer = setTimeout(wait, 100)
      } catch {
        if (!signal.aborted) {
          setOffline(true)
          timer = setTimeout(wait, 4000)
        }
      }
    }
    let first = true
    void wait()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [cache, user.id])
  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => show(null), 8000)
    return () => clearTimeout(timer)
  }, [toast])
  return (
    <>
      <Link
        className="fs-bell"
        href="/desk/notifications"
        aria-label={'Notifications, ' + unread + ' unread'}
        title={offline ? 'Reconnecting to alerts' : 'Notifications'}
      >
        {unread ? <BellRing size={21} /> : <Bell size={21} />}
        {!!unread && <b>{unread > 99 ? '99+' : unread}</b>}
        {offline && <span>Reconnecting</span>}
      </Link>
      {toast && (
        <div role="status" className="fs-toast">
          <BellRing size={21} />
          <Link href={destination(toast)} onClick={() => show(null)}>
            <strong>FixSure update</strong>
            <span>{toast.body}</span>
          </Link>
          <button aria-label="Dismiss alert" onClick={() => show(null)}>
            <X size={19} />
          </button>
        </div>
      )}
    </>
  )
}

function supported() {
  return (
    window.isSecureContext &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    'Notification' in window
  )
}
export function AlertSettings() {
  const device = useApi<PushState>('/notifications/device')
  const cache = useQueryClient()
  const enable = useMutation({
    mutationFn: async () => {
      if (device.data?.enabled) {
        await api('/notifications/device', 'DELETE')
        return
      }
      const key = device.data?.public_key
      if (!key || !supported()) throw Error('This browser supports in-app alerts only.')
      const permission = await Notification.requestPermission()
      if (permission !== 'granted')
        throw Error('Allow notifications in your browser’s site settings to receive background alerts.')
      await navigator.serviceWorker.register('/fixsure-alerts.js')
      const reg = await navigator.serviceWorker.ready
      const sub =
        (await reg.pushManager.getSubscription()) ||
        (await reg.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: key,
        }))
      const info = sub.toJSON()
      await api('/notifications/device', 'PUT', {
        endpoint: info.endpoint,
        public_key: info.keys?.p256dh,
        auth_secret: info.keys?.auth,
      })
    },
    onSuccess: () => cache.invalidateQueries({ queryKey: ['/notifications/device'] }),
  })
  if (!device.data) return <Loading error={device.error} />
  const active = device.data.enabled
  return (
    <Card title="Booking alerts">
      <p>
        Live alerts appear here while you’re signed in. Turn on browser notifications to receive updates
        even when this tab is closed.
      </p>
      {active || (supported() && device.data.public_key) ? (
        <div className="actions">
          <Button
            size="sm"
            variant={active ? 'outline' : 'default'}
            disabled={enable.isPending}
            onClick={() => enable.mutate()}
          >
            <BellRing size={16} />
            {enable.isPending
              ? 'Updating…'
              : active
                ? 'Turn off browser notifications'
                : 'Enable browser notifications'}
          </Button>
          {active && <small>Enabled for this account on this browser</small>}
        </div>
      ) : (
        <small>Background alerts aren’t available here. Keep the app open for live updates.</small>
      )}
      {enable.error && (
        <small role="alert" className="error">
          {enable.error.message}
        </small>
      )}
    </Card>
  )
}

export function HelpLinks() {
  const info = useApi<Support>('/support', true, 30000)
  return (
    <>
      <div className="actions">
        <Button asChild variant="outline" size="sm">
          <Link href="/desk/support">
            <MessageCircle size={16} />
            Contact support
          </Link>
        </Button>
        <Button asChild variant="outline" size="sm">
          <Link href="/desk/notifications">Notification settings</Link>
        </Button>
      </div>
      {info.data?.setup && (
        <div className="hint">
          <strong>Administrator setup required</strong>
          <p>
            The first administrator must be set up before anyone can review applications. Your
            application stays saved.
          </p>
          <Link className="link" href="/setup" target="_blank" rel="noopener noreferrer">
            Site owner · Set up administrator →
          </Link>
        </div>
      )}
    </>
  )
}

export function SupportInbox({ user }: { user: User }) {
  const info = useApi<Support>('/support', true, 20000)
  if (!info.data) return <Loading error={info.error} />
  return (
    <>
      <Card
        title={user.role === 'technician' ? 'Contact the verification team' : 'Contact the support team'}
      >
        <p>
          Send a private message to the administrators. Your account is linked automatically. Leave out
          passwords and identity numbers.
        </p>
        {!info.data.staffed && (
          <div className="hint">
            No administrator is active yet. Your message will wait in the support inbox.{' '}
            {info.data.setup && (
              <Link href="/setup" target="_blank" rel="noopener noreferrer" className="link">
                Site owner · Set up administrator
              </Link>
            )}
          </div>
        )}
        <Form
          label="Send to support"
          feedback="Message saved. Replies appear below and in Notifications."
          run={(f) => api('/support', 'POST', { body: val(f, 'body') })}
        >
          <Text label="How can we help?" />
        </Form>
      </Card>
      {info.data.messages.map((m) => (
        <Card title={m.reply ? 'Support replied' : 'Waiting for a reply'} key={m.id}>
          <small>{date(m.created_at)}</small>
          <p>{m.body}</p>
          {m.reply && (
            <div className="hint">
              <strong>Support · {date(m.updated_at)}</strong>
              <p>{m.reply}</p>
            </div>
          )}
        </Card>
      ))}
    </>
  )
}
