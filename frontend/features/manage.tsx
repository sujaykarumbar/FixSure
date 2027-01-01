import { useState } from 'react'
import { HelpLinks, type Enquiry } from './alerts'
import { Button } from '@/components/ui/button'
import { useMutation } from '@tanstack/react-query'
import Link from 'next/link'
import {
  Card,
  Text,
  PhotoInput,
  Form,
  Field,
  Modal,
  Loading,
  Badge,
  Reason,
  FileView,
  Download,
  Paged,
  val,
  fileId,
} from '@/components/workspace'
import { date, words } from '@/lib/utils'
import { useApi } from '@/hooks/useApi'
import { api, upload } from '@/services/api'
import type { Category, Row, User, Feedback, Health } from '@/types'
export function Profile({ user: u }: { user: User }) {
  const health = useApi<Health>('/health', false)
  return (
    <>
      <Card title="Account details">
        <p>
          {u.email} · {u.verified ? 'Verified email' : 'Email unverified'}
        </p>
        {!u.verified &&
          (health.data?.email ? (
            <Form
              label="Resend verification"
              feedback="Check your inbox"
              run={() => api('/auth/resend', 'POST')}
            />
          ) : (
            <small>
              Email delivery is not configured.{' '}
              {u.role === 'technician' ? (
                <Link className="link" href="/desk/application">
                  Check technician approval separately →
                </Link>
              ) : null}
            </small>
          ))}
        <Form run={(f) => api('/me', 'PUT', Object.fromEntries(f))}>
          <Field label="Full name" name="name" defaultValue={u.name} />
          <Field
            label="Phone"
            name="phone"
            type="tel"
            defaultValue={u.phone}
            required={u.role !== 'admin'}
          />
          {u.role === 'customer' && (
            <>
              <Field
                label="Default address"
                name="address"
                defaultValue={u.profile.address}
                required={false}
              />
              <Field label="PIN code" name="pin" defaultValue={u.profile.pin} required={false} />
            </>
          )}
          {u.role === 'technician' && (
            <small>Changing your name or phone requires administrator review.</small>
          )}
        </Form>
      </Card>
      <Link className="link" href="/forgot">
        Reset password
      </Link>
    </>
  )
}
export function Application({ user: u }: { user: User }) {
  const p = u.profile
  const cats = useApi<Category[]>('/categories', false)
  const [editing, setEditing] = useState(false)
  if (!cats.data) return <Loading error={cats.error} />
  return (
    <Card title="Verification">
      <div className="actions">
        <Badge text={p.status === 'pending' && !p.photo_id ? 'not_submitted' : p.status} />
        <Button type="button" size="sm" variant="outline" onClick={() => location.reload()}>
          Refresh status
        </Button>
        {p.reason && <p>{p.reason}</p>}
      </div>
      {p.status === 'verified' && (
        <Link href="/desk/jobs" className="link">
          Approved · View my jobs →
        </Link>
      )}
      <HelpLinks />
      {p.status === 'pending' && p.photo_id && (
        <p>
          Your application is awaiting administrator approval. Only approved technicians receive jobs.
          Check the PIN codes and categories below against the customer’s request.
        </p>
      )}
      {p.photo_id && (
        <>
          <FileView id={p.photo_id} label={u.name} />
          <p>
            {p.skills} · {p.pins.join(', ')}
            <br />
            {cats.data
              .filter((c) => p.categories.includes(c.id))
              .map((c) => c.name)
              .join(', ')}
          </p>
        </>
      )}
      {p.status === 'pending' && p.photo_id && !editing && (
        <>
          <p role="status" className="success">
            Submitted for administrator review.
          </p>
          <button type="button" className="link" onClick={() => setEditing(true)}>
            Edit submitted details
          </button>
        </>
      )}
      {!['verified', 'suspended'].includes(p.status) &&
        (p.status !== 'pending' || !p.photo_id || editing) && (
          <Form
            label="Submit for verification"
            feedback=""
            run={async (f) => {
              const docs = f.getAll('documents').filter((x): x is File => x instanceof File && !!x.size)
              await api('/technicians/application', 'PUT', {
                skills: val(f, 'skills'),
                business: val(f, 'business'),
                address: val(f, 'address'),
                experience: Number(val(f, 'experience')),
                pins: val(f, 'pins')
                  .split(/[,\s]+/)
                  .filter(Boolean),
                categories: f.getAll('categories'),
                photo_id: await fileId(f, 'photo', 'profile', p.photo_id),
                documents: docs.length
                  ? await Promise.all(docs.map(async (d) => (await upload(d, 'document')).id))
                  : p.documents,
              })
              setEditing(false)
            }}
          >
            <Field label="Residential or business address" name="address" defaultValue={p.address} />
            <div className="two">
              <Field
                label="Business name (optional)"
                name="business"
                defaultValue={p.business}
                required={false}
              />
              <Field
                label="Years of experience"
                name="experience"
                type="number"
                min={0}
                max={80}
                defaultValue={p.experience}
              />
            </div>
            <Text name="skills" label="Skills and specialisations" value={p.skills} />
            <Field
              label="Service PIN codes, comma separated"
              name="pins"
              defaultValue={p.pins?.join(', ')}
            />
            <div className="two">
              {cats.data.map((c) => (
                <label key={c.id} className="row">
                  <input
                    type="checkbox"
                    name="categories"
                    value={c.id}
                    defaultChecked={p.categories.includes(c.id)}
                  />
                  {c.name}
                </label>
              ))}
            </div>
            <PhotoInput label="Profile photo" required={!p.photo_id} />
            <Field
              label="Identity documents · 1–5 photos or PDFs, up to 4 MB each"
              type="file"
              name="documents"
              required={!p.documents.length}
              multiple
              accept="image/png,image/webp,image/jpeg,application/pdf"
            />
            <small>
              New uploads replace your current document selection. Only administrators and you can access
              these files.
            </small>
          </Form>
        )}
    </Card>
  )
}
function ServiceForm({ c }: { c?: Category }) {
  return (
    <Form
      label="Save service"
      run={(f) =>
        api('/admin/categories' + (c ? '/' + c.id : ''), c ? 'PUT' : 'POST', {
          name: val(f, 'name'),
          description: val(f, 'description'),
          active: f.has('active'),
        })
      }
    >
      <Field name="name" label="Category name" defaultValue={c?.name} />
      <Text name="description" label="Service description" value={c?.description} />
      <label className="row">
        <input type="checkbox" name="active" defaultChecked={c?.active ?? true} />
        Available for booking
      </label>
    </Form>
  )
}
type Audit = Row & { action: string; actor_id: string; record: string; details: Record<string, unknown> }
function Log({ path }: { path: string }) {
  return (
    <Paged<Audit>
      path={path}
      render={(r) => (
        <Card>
          <strong>{r.action}</strong>
          <small>
            {date(r.created_at)} · Actor {r.actor_id || 'System'}
            <br />
            Record {r.record}
          </small>
          {Object.keys(r.details).length > 0 && (
            <p>
              {Object.entries(r.details)
                .map(([k, v]) => words(k) + ' · ' + String(v))
                .join(' / ')}
            </p>
          )}
        </Card>
      )}
    />
  )
}
function Activity({ id }: { id: string }) {
  const stats = useApi<{ counts: Record<string, number>; flags: string[] }>('/admin/activity/' + id)
  const health = useApi<Health>('/health', false)
  const review = useMutation({ mutationFn: () => api<{ text: string }>('/ai/activity/' + id, 'POST') })
  return (
    <>
      <h4>Last 24 hours</h4>
      {stats.data && (
        <>
          <p>
            {Object.entries(stats.data.counts)
              .map(([k, n]) => words(k) + ' × ' + n)
              .join(' · ') || 'No activity'}
          </p>
          <small>
            {stats.data.flags.length
              ? 'Check unusual activity for ' + stats.data.flags.join(', ')
              : 'No activity thresholds crossed.'}
          </small>
        </>
      )}
      {health.data?.ai && (
        <button className="link" disabled={review.isPending} onClick={() => review.mutate()}>
          Review anonymous activity counts with AI
        </button>
      )}
      {review.data && <p>Preliminary assessment · {review.data.text}</p>}
      {review.error && <small>{review.error.message}</small>}
      <Log path={'/admin/list/audit?actor=' + id} />
    </>
  )
}
function Users() {
  const [search, setSearch] = useState(''),
    [role, setRole] = useState(''),
    [status, setStatus] = useState('')
  const cats = useApi<Category[]>('/categories', false)
  const path =
    '/admin/users?search=' + encodeURIComponent(search) + '&role=' + role + '&status=' + status
  return (
    <>
      <Card title="Technician verification">
        <p>
          Review the identity document, photo, PIN codes and categories. Select Approve, enter a review
          reason and confirm. The technician gets an alert immediately.
        </p>
        <div className="actions">
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setRole('technician')
              setStatus('pending')
              setSearch('')
            }}
          >
            Pending applications
          </Button>
          <Link href="/desk/contact" className="link">
            Support inbox →
          </Link>
        </div>
      </Card>
      <div className="part-row">
        <Field
          label="Find a user"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Name or email"
        />
        <label>
          Role
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">All roles</option>
            <option value="customer">Customer</option>
            <option value="technician">Technician</option>
          </select>
        </label>
        <label>
          Verification
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option>
            {['pending', 'more_documents', 'verified', 'rejected', 'suspended'].map((s) => (
              <option key={s} value={s}>
                {words(s)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Paged<User>
        path={path}
        key={path}
        render={(u) => (
          <Card>
            <div className="split">
              <h3>{u.name}</h3>
              <Badge text={u.active ? u.role : 'suspended'} />
            </div>
            <p>
              <a className="link" href={'mailto:' + u.email}>
                {u.email}
              </a>{' '}
              ·{' '}
              <a className="link" href={'tel:' + u.phone}>
                {u.phone}
              </a>
              <br />
              {u.profile.address}
            </p>
            {u.role === 'technician' && (
              <>
                <div className="actions">
                  <Badge text={u.profile.status} />
                  <small>{u.profile.reason}</small>
                </div>
                {u.profile.photo_id ? (
                  <>
                    <FileView id={u.profile.photo_id} label="Profile photo" />
                    <p>
                      {u.profile.business} · {u.profile.experience} years · {u.profile.skills}
                      <br />
                      {u.profile.pins.join(', ')}
                      <br />
                      {cats.data
                        ?.filter((c) => u.profile.categories.includes(c.id))
                        .map((c) => c.name)
                        .join(', ')}
                    </p>
                    <div className="actions">
                      {u.profile.documents.map((d, i) => (
                        <Download
                          key={d}
                          label={'Identity document ' + (i + 1)}
                          name={'identity-' + d}
                          path={'/files/' + d}
                        />
                      ))}
                    </div>
                    <div className="actions">
                      {[
                        ['verified', 'Approve'],
                        ['more_documents', 'Request documents'],
                        ['rejected', 'Reject'],
                        ['suspended', 'Suspend verification'],
                      ]
                        .filter(([s]) => s !== u.profile.status)
                        .map(([s, l]) => (
                          <Reason
                            key={s}
                            label={l}
                            path={'/admin/verify/' + u.id}
                            method="PUT"
                            extra={{ status: s }}
                          />
                        ))}
                    </div>
                  </>
                ) : (
                  <small>Awaiting application details.</small>
                )}
              </>
            )}
            <div className="actions">
              <Modal label="View activity">
                <Activity id={u.id} />
              </Modal>
              {u.role !== 'admin' && (
                <Reason
                  label={u.active ? 'Suspend account' : 'Reactivate'}
                  path={'/admin/users/' + u.id}
                  method="PUT"
                  extra={{ active: !u.active }}
                />
              )}
            </div>
          </Card>
        )}
      />
    </>
  )
}
export function Management({ view }: { view: string }) {
  const path = '/admin/list/' + view
  if (view === 'users') return <Users />
  if (view === 'categories')
    return (
      <>
        <div>
          <Modal label="Add category" variant="default">
            <ServiceForm />
          </Modal>
        </div>
        <Paged<Category>
          path={path}
          render={(c) => (
            <Card>
              <div className="split">
                <h3>{c.name}</h3>
                <Badge text={c.active ? 'enabled' : 'disabled'} />
              </div>
              <p>{c.description}</p>
              <div>
                <Modal label="Edit service">
                  <ServiceForm c={c} />
                </Modal>
              </div>
            </Card>
          )}
        />
      </>
    )
  if (view === 'audit' || view === 'flags') return <Log path={path} />
  if (view === 'contact')
    return (
      <Paged<Enquiry>
        path={path}
        render={(c) => (
          <Card title={c.name}>
            <small>
              {c.email} · {date(c.created_at)}
            </small>
            <p>{c.body}</p>
            {c.reply ? (
              <div className="hint">
                <strong>Reply sent</strong>
                <p>{c.reply}</p>
              </div>
            ) : c.user_id ? (
              <Form
                label="Send reply"
                run={(f) => api('/admin/contact/' + c.id + '/reply', 'POST', { body: val(f, 'body') })}
              >
                <Text label="Reply privately" />
              </Form>
            ) : (
              <a className="link" href={'mailto:' + c.email}>
                Reply by email →
              </a>
            )}
          </Card>
        )}
      />
    )
  return (
    <Paged<Feedback>
      path={path}
      render={(r) => (
        <Card>
          <Link className="link" href={'/desk/jobs/' + r.booking_id}>
            Booking {r.booking_id.slice(0, 8)} · {date(r.created_at)}
          </Link>
          <p>
            {r.rating && r.rating + '/5 · '}
            {r.body}
          </p>
          {r.evidence_id && <FileView id={r.evidence_id} label="Private evidence" />}
          {view === 'reviews' ? (
            <>
              {r.reported && <p>Reported · {r.reported}</p>}
              {r.removed ? (
                <p>Removed · {r.removed}</p>
              ) : (
                <Reason
                  label="Remove review"
                  hint="Only for abuse, spam, personal details or unrelated content. Record the specific violation."
                  path={'/admin/reviews/' + r.id + '/remove'}
                />
              )}
            </>
          ) : r.resolution ? (
            <p>Resolved · {r.resolution}</p>
          ) : (
            <Reason label="Resolve complaint" path={'/admin/complaints/' + r.id + '/resolve'} />
          )}
        </Card>
      )}
    />
  )
}
