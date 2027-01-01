'use client'
import { useState } from 'react'
import { LiveBell, AlertSettings, HelpLinks, SupportInbox } from './alerts'
import {
  LayoutDashboard,
  CalendarDays,
  Plus,
  Refrigerator,
  Users,
  Wallet,
  Bell,
  UserRound,
  MessagesSquare,
  ShieldCheck,
  Layers,
  Star,
  ClipboardList,
  MessageSquareWarning,
  Flag,
  Mail,
  Menu,
  X,
  LogOut,
  type LucideIcon,
} from 'lucide-react'
import Link from 'next/link'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from 'recharts'
import { Brand } from '@/components/brand'
import { Button } from '@/components/ui/button'
import { Card, Empty, Loading, Act, Paged, JobLink } from '@/components/workspace'
import { api, setToken, selectSession } from '@/services/api'
import { useApi } from '@/hooks/useApi'
import { money, date, words } from '@/lib/utils'
import type { Dashboard, Job, User, Notice } from '@/types'
import { Appliances, Passport, Discover, Book, Assistant } from './customer'
import { Jobs, JobView, Payments } from './job'
import { Profile, Application, Management } from './manage'
const menu: Record<string, [string, LucideIcon]> = {
  overview: ['Overview', LayoutDashboard],
  book: ['Book a repair', Plus],
  jobs: ['Bookings', CalendarDays],
  appliances: ['My appliances', Refrigerator],
  technicians: ['Find technicians', Users],
  payments: ['Payments', Wallet],
  notifications: ['Notifications', Bell],
  profile: ['Profile', UserRound],
  assistant: ['AI assistant', MessagesSquare],
  application: ['Verification', ShieldCheck],
  support: ['Contact support', Mail],
  categories: ['Services', Layers],
  users: ['Users & verification', Users],
  reviews: ['Reviews', Star],
  audit: ['Audit log', ClipboardList],
  complaints: ['Complaints', MessageSquareWarning],
  flags: ['Activity flags', Flag],
  contact: ['Support inbox', Mail],
}
const sections = {
  customer: ['overview', 'book', 'jobs', 'appliances', 'technicians', 'payments', 'assistant'],
  technician: ['overview', 'application', 'jobs', 'payments'],
  admin: [
    'overview',
    'users',
    'jobs',
    'complaints',
    'categories',
    'payments',
    'reviews',
    'contact',
    'flags',
    'audit',
  ],
}
function Overview({ user: u }: { user: User }) {
  const q = useApi<Dashboard>('/dashboard', true, 10000)
  const jobs = useApi<Job[]>('/bookings?limit=100', true, 8000)
  const notes = useApi<Notice[]>('/notifications?limit=3', true, 10000)
  const d = q.data,
    admin = u.role === 'admin',
    tech = u.role === 'technician'
  if (!d) return <Loading error={q.error} />
  const stats = admin
    ? {
        Customers: d.customers,
        Technicians: d.technicians,
        Verified: d.verified,
        'Awaiting review': d.pending,
        Bookings: d.total,
        Completed: d.statuses.completed || 0,
        Cancelled: d.statuses.cancelled || 0,
        Disputed: d.statuses.disputed || 0,
        'Net commission': money(d.income),
      }
    : tech
      ? {
          'Net earnings': money(d.income),
          'Active jobs': d.active,
          Invitations: d.invitations,
          Completed: d.statuses.completed || 0,
          Rating: d.rating ? Number(d.rating).toFixed(1) + '/5' : '—',
        }
      : {
          Appliances: d.appliances,
          'Active requests': d.active,
          'Completed repairs': d.statuses.completed || 0,
          'Unread alerts': d.unread,
        }
  const active =
    jobs.data
      ?.filter((j) => !['completed', 'cancelled', 'disputed'].includes(j.status))
      .sort((a, b) => a.appointment.localeCompare(b.appointment)) || []
  const history = jobs.data?.filter((j) => j.status === 'completed') || []
  return (
    <>
      <div className="welcome">
        <div>
          <small>{words(u.role)} workspace</small>
          <h2>Welcome, {u.name.split(' ')[0]}</h2>
        </div>
        {u.role === 'customer' && (
          <Button asChild>
            <Link href="/desk/book">
              <Plus size={18} />
              Book a repair
            </Link>
          </Button>
        )}
        {tech && (
          <Button asChild>
            <Link href="/desk/application">Verification · {words(u.profile.status)}</Link>
          </Button>
        )}
      </div>
      {admin && (
        <Card title="Review applications">
          <p>
            {d.pending} technician applications awaiting review. Check documents and service coverage
            before approval.
          </p>
          <div className="actions">
            <Link className="link" href="/desk/users">
              Review technicians →
            </Link>
            <Link className="link" href="/desk/contact">
              Open support inbox →
            </Link>
          </div>
        </Card>
      )}
      <div className={'metrics ' + (admin ? 'admin' : tech ? 'technician' : '')}>
        {Object.entries(stats).map(([k, v]) => (
          <div className="card" key={k}>
            <small>{k}</small>
            <h3>{v}</h3>
          </div>
        ))}
      </div>
      {(admin || tech) && (
        <>
          <div className="two">
            {['bookings', 'income'].map((key) => (
              <Card
                title={
                  key === 'bookings'
                    ? 'Monthly activity'
                    : admin
                      ? 'Commission earned (₹)'
                      : 'Monthly earnings (₹)'
                }
                key={key}
              >
                <div className="chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={d.trends.map((t) => ({
                        ...t,
                        month: t.month.slice(5),
                        income: t.income / 100,
                      }))}
                    >
                      <CartesianGrid vertical={false} stroke="#e3eaf4" />
                      <XAxis dataKey="month" tickLine={false} />
                      <YAxis width={46} allowDecimals={false} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey={key} fill="#185cf2" radius={[5, 5, 0, 0]} />
                      {admin && key === 'bookings' && (
                        <Bar dataKey="customers" fill="#68d4c1" radius={[5, 5, 0, 0]} />
                      )}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            ))}
          </div>
          {admin && (
            <Card title="Technician performance">
              {d.performance.length ? (
                d.performance.map((p, i) => (
                  <div className="split" key={i}>
                    {p.name}
                    <b>{p.completed} completed</b>
                  </div>
                ))
              ) : (
                <Empty>No completed jobs yet.</Empty>
              )}
            </Card>
          )}
        </>
      )}
      <Card title={tech ? 'Incoming jobs and appointments' : 'Active requests and appointments'}>
        {!jobs.data ? (
          <Loading error={jobs.error} />
        ) : !active.length ? (
          <Empty>No active bookings.</Empty>
        ) : (
          active.slice(0, 5).map((j) => <JobLink key={j.id} job={j} />)
        )}
        <Link href="/desk/jobs" className="link">
          View all bookings →
        </Link>
      </Card>
      {history.length > 0 && (
        <Card title="Recent repairs">
          {history.slice(0, 3).map((j) => (
            <JobLink key={j.id} job={j} />
          ))}
        </Card>
      )}
      <Card title="Recent notifications">
        {notes.data?.length ? (
          notes.data.map((n) => (
            <div key={n.id}>
              <p>{n.body}</p>
              {(n.booking_id || n.target) && (
                <Link className="link" href={n.target || '/desk/jobs/' + n.booking_id}>
                  View update →
                </Link>
              )}
              <small>{date(n.created_at)}</small>
            </div>
          ))
        ) : (
          <Empty>No updates yet.</Empty>
        )}
        <Link href="/desk/notifications" className="link">
          All notifications →
        </Link>
      </Card>
    </>
  )
}
function Content({ me, view, id }: { me: User; view: string; id?: string }) {
  switch (view) {
    case 'overview':
      return <Overview user={me} />
    case 'appliances':
      return id ? <Passport id={id} /> : <Appliances />
    case 'book':
      return <Book user={me} />
    case 'technicians':
      return <Discover />
    case 'assistant':
      return (
        <>
          <Card>
            <Assistant />
          </Card>
          <Card title="Quick help">
            <p>
              For a specific repair, open the booking and select Ask about this booking. For help without
              an AI provider, browse common questions or contact our support team.
            </p>
            <div className="actions">
              <Link className="link" href="/faq">
                Frequently asked questions
              </Link>
              <Link className="link" href="/contact">
                Contact support
              </Link>
            </div>
          </Card>
        </>
      )
    case 'jobs':
      return id ? <JobView id={id} me={me} /> : <Jobs />
    case 'payments':
      return <Payments me={me} />
    case 'profile':
      return <Profile user={me} />
    case 'support':
      return <SupportInbox user={me} />
    case 'notifications':
      return (
        <>
          <AlertSettings />
          <Act label="Mark all read" path="/notifications/read" />
          <Paged<Notice>
            path="/notifications"
            render={(n) => (
              <Card>
                <strong>
                  {n.seen ? '' : '• '}
                  {n.body}
                </strong>
                <small>
                  {date(n.created_at)} · {n.seen ? 'Read' : 'Unread'}
                  {n.email_state !== 'unconfigured' && ' · Email ' + n.email_state}
                  {n.mobile_state !== 'unconfigured' && ' · Mobile ' + n.mobile_state}
                </small>
                {n.target && (
                  <Link className="link" href={n.target}>
                    View update →
                  </Link>
                )}
                {n.booking_id && (
                  <Link className="link" href={'/desk/jobs/' + n.booking_id}>
                    Open booking
                  </Link>
                )}
              </Card>
            )}
          />
        </>
      )
    case 'application':
      return <Application user={me} />
    default:
      return <Management view={view} />
  }
}
export function Desk({ view, id }: { view: string; id?: string }) {
  const account = useApi<User>('/me', true, 15000)
  const [open, toggle] = useState(false)
  const me = account.data
  if (!me)
    return (
      <main className="narrow block-section">
        <Brand />
        <Loading error={account.error} />
      </main>
    )
  const routes = [
    ...sections[me.role],
    'notifications',
    ...(me.role === 'admin' ? [] : ['support']),
    'profile',
  ]
  const label = (k: string) =>
    me.role === 'technician' && k === 'payments'
      ? 'Earnings'
      : me.role === 'technician' && k === 'jobs'
        ? 'My jobs'
        : menu[k]?.[0]
  return (
    <div className="desk">
      <div className="deskbar">
        <Brand />
        <button onClick={() => toggle(!open)} aria-label="Menu">
          {open ? <X /> : <Menu />}
        </button>
      </div>
      <aside className={open ? 'visible' : ''}>
        <Brand />
        <nav>
          {routes.map((k) => {
            const Icon = menu[k][1]
            return (
              <Link
                key={k}
                className={k === view ? 'current' : ''}
                onClick={() => toggle(false)}
                href={k === 'overview' ? '/desk' : '/desk/' + k}
              >
                <Icon size={18} />
                {label(k)}
              </Link>
            )
          })}
        </nav>
        <div className="account">
          <strong>{me.name}</strong>
          <small>{words(me.role)}</small>
          <button
            onClick={async () => {
              await api('/auth/logout', 'POST', undefined, false)
              selectSession()
              setToken('')
              location.replace('/login')
            }}
          >
            <LogOut size={16} />
            Log out
          </button>
        </div>
      </aside>
      <main>
        <div className="stack">
          <div className="split">
            <h1>
              {id && view === 'appliances'
                ? 'Repair Passport'
                : id && view === 'jobs'
                  ? 'Booking #' + id.slice(0, 8)
                  : label(view)}
            </h1>
            <LiveBell key={me.id} user={me} />
          </div>
          {me.role === 'technician' && ['overview', 'jobs'].includes(view) && !id && (
            <Card
              title={
                me.profile.status === 'verified' ? 'Your service area' : 'Before you can receive jobs'
              }
            >
              {me.profile.status === 'verified' ? (
                <p>
                  New requests appear automatically for your approved appliance categories in PIN codes{' '}
                  {me.profile.pins.join(', ')}.
                </p>
              ) : (
                <>
                  <p>
                    {me.profile.status === 'pending' && !me.profile.photo_id
                      ? 'Submit your service PIN codes, appliance categories and documents for administrator review.'
                      : me.profile.status === 'pending'
                        ? 'Your application is awaiting administrator approval. Matching upcoming requests will appear in My jobs after approval.'
                        : 'Current verification status · ' +
                          words(me.profile.status) +
                          '. Check your verification details for next steps.'}
                  </p>
                  <Link href="/desk/application" className="link">
                    View verification details →
                  </Link>
                  <HelpLinks />
                </>
              )}
            </Card>
          )}
          {routes.includes(view) ? (
            <Content me={me} view={view} id={id} />
          ) : (
            <Empty>
              This page is unavailable for your role.{' '}
              <Link className="link" href="/desk">
                Return to overview
              </Link>
            </Empty>
          )}
        </div>
      </main>
    </div>
  )
}
