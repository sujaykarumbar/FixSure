import { useState } from 'react'
import Link from 'next/link'
import { useApi } from '@/hooks/useApi'
import { money, date, words } from '@/lib/utils'
import type { User, Job, Quote, Health, Payment } from '@/types'
import { api } from '@/services/api'
import { Button } from '@/components/ui/button'
import {
  Card,
  Field,
  Form,
  PhotoInput,
  Text,
  Loading,
  FileView,
  Badge,
  Modal,
  Act,
  Reason,
  Paged,
  fileId,
  val,
  Download,
  JobLink,
} from '@/components/workspace'
import { Assistant, Book } from './customer'
const open = [
  'request_received',
  'technician_assigned',
  'accepted',
  'quotation_submitted',
  'awaiting_customer_approval',
]
export function Jobs() {
  const [filter, set] = useState('')
  const path = '/bookings?status=' + filter
  return (
    <>
      <label>
        Filter by status
        <select value={filter} onChange={(e) => set(e.target.value)}>
          <option value="">All bookings</option>
          {[...open, 'confirmed', 'on_the_way', 'in_progress', 'completed', 'cancelled', 'disputed'].map(
            (s) => (
              <option key={s} value={s}>
                {words(s)}
              </option>
            ),
          )}
        </select>
      </label>
      <Paged<Job>
        key={path}
        path={path}
        render={(job) => <JobLink job={job} />}
        empty="No bookings match this view."
      />
    </>
  )
}
function QuoteForm({ path }: { path: string }) {
  const [parts, setParts] = useState(0)
  return (
    <Card title="Submit an itemised quotation">
      <Form
        label="Send quotation"
        run={(f) => {
          const amount = (k: string) => Math.round(Number(val(f, k)) * 100)
          return api(path + '/quotes', 'POST', {
            inspection: amount('inspection'),
            labour: amount('labour'),
            additional: amount('additional'),
            explanation: val(f, 'explanation'),
            minutes: Number(val(f, 'minutes')),
            items: Array.from({ length: parts }, (_, i) => ({
              name: val(f, 'item' + i),
              quantity: Number(val(f, 'qty' + i)),
              price: amount('price' + i),
            })),
          })
        }}
      >
        <div className="two">
          {['inspection', 'labour', 'additional'].map((k) => (
            <Field
              key={k}
              type="number"
              min="0"
              step=".01"
              name={k}
              defaultValue="0"
              label={words(k) + ' (₹)'}
            />
          ))}
          <Field name="minutes" type="number" min="1" label="Estimated minutes" />
        </div>
        <Field name="explanation" label="Description of extra charges, if any" required={false} />
        {Array.from({ length: parts }, (_, i) => (
          <div className="part-row" key={i}>
            <Field name={'item' + i} label="Part name" />
            <Field name={'qty' + i} type="number" defaultValue="1" min="1" label="Quantity" />
            <Field name={'price' + i} type="number" step=".01" min="0" label="Unit price (₹)" />
          </div>
        ))}
        <div className="actions">
          <Button
            variant="outline"
            type="button"
            size="sm"
            disabled={parts >= 30}
            onClick={() => setParts(parts + 1)}
          >
            Add part
          </Button>
          {parts > 0 && (
            <Button type="button" size="sm" variant="ghost" onClick={() => setParts(parts - 1)}>
              Remove last
            </Button>
          )}
        </div>
        <small>The approved charges and parts must match your final service report.</small>
      </Form>
    </Card>
  )
}
function Price({ q, canApprove, path }: { q: Quote; canApprove: boolean; path: string }) {
  const base = path + '/quotes/' + q.id
  return (
    <Card>
      <div className="split">
        <h3>{q.technician}</h3>
        <Badge text={q.status} />
      </div>
      <p>Estimated time · {q.minutes} min</p>
      <table>
        <tbody>
          {[
            ['Inspection', q.inspection],
            ['Labour', q.labour],
            ['Additional', q.additional],
          ].map(([k, v]) => (
            <tr key={k}>
              <td>{k}</td>
              <td>{money(Number(v))}</td>
            </tr>
          ))}
          {q.items.map((i) => (
            <tr key={i.id}>
              <td>
                {i.name} · {i.quantity} × {money(i.price)}
              </td>
              <td>{money(i.price * i.quantity)}</td>
            </tr>
          ))}
          <tr>
            <th>Total</th>
            <th>{money(q.total)}</th>
          </tr>
        </tbody>
      </table>
      {q.explanation && <small>{q.explanation}</small>}
      {canApprove && q.status === 'submitted' && (
        <div className="actions">
          <Modal label="Approve quote" variant="default">
            <p>
              Confirm {q.technician} for {money(q.total)}. This closes all other offers.
            </p>
            <Act label="Confirm booking" variant="default" path={base + '/approve'} />
          </Modal>
          <Modal label="Reject quote">
            <p>Decline the quotation from {q.technician}?</p>
            <Act path={base + '/reject'} label="Confirm rejection" />
          </Modal>
        </div>
      )}
    </Card>
  )
}
function Completion({ q, path }: { q: Quote; path: string }) {
  return (
    <Card title="Complete repair">
      <Form
        label="Submit repair record"
        run={async (f) =>
          api(path + '/complete', 'POST', {
            diagnosis: val(f, 'diagnosis'),
            work: val(f, 'work'),
            warranty: val(f, 'warranty'),
            until: val(f, 'until') || null,
            before: await fileId(f, 'before', 'repair'),
            after: await fileId(f, 'after', 'repair'),
            parts: q.items.map((i) => ({
              item_id: i.id,
              brand: val(f, i.id + 'brand'),
              identifier: val(f, i.id + 'id'),
            })),
          })
        }
      >
        <Text label="Actual diagnosis" name="diagnosis" />
        <Text label="Work performed" name="work" />
        {q.items.map((i) => (
          <div key={i.id} className="stack">
            <strong>
              {i.name} × {i.quantity}
            </strong>
            <div className="two">
              <Field label="Part brand, if known" required={false} name={i.id + 'brand'} />
              <Field label="Identifier, if available" required={false} name={i.id + 'id'} />
            </div>
          </div>
        ))}
        <div className="two">
          <PhotoInput label="Before repair" name="before" required />
          <PhotoInput label="After repair" name="after" required />
        </div>
        <Text label="Warranty terms or explicit exclusion" name="warranty" />
        <Field type="date" label="Covered until (if applicable)" name="until" required={false} />
        <label className="row">
          <input type="checkbox" required />I confirm the approved parts and charges of {money(q.total)}{' '}
          match the work performed.
        </label>
      </Form>
    </Card>
  )
}
export function RecordDetails({ job: j }: { job: Job }) {
  const r = j.repair
  if (!r) return null
  return (
    <div className="stack">
      <div>
        <strong>{r.technician_name}</strong>
        <p>
          {date(r.finished)} ·{' '}
          {j.customer_confirmed ? 'Confirmed by customer' : 'Awaiting customer confirmation'}
        </p>
      </div>
      <div>
        <b>Diagnosis</b>
        <p>{r.diagnosis}</p>
      </div>
      <div>
        <b>Work performed</b>
        <p>{r.work}</p>
      </div>
      {r.parts.map((p) => (
        <p key={p.id}>
          {p.name} × {p.quantity} · {p.brand || 'Brand unrecorded'} ·{' '}
          {p.identifier || 'No identifier recorded'} · {money(p.price * p.quantity)}
        </p>
      ))}
      <div>
        <b>Warranty</b>
        <p>
          {r.warranty.terms} {r.warranty.until && ' · Until ' + r.warranty.until}
        </p>
      </div>
      <div className="actions">
        {r.photos.map((p) => (
          <FileView id={p.file_id} key={p.file_id} label={words(p.stage)} />
        ))}
      </div>
      <div className="actions">
        {['report', 'invoice'].map((k) => (
          <Download
            key={k}
            name={'FixSure-' + k + '-' + j.id.slice(0, 8) + '.pdf'}
            path={'/bookings/' + j.id + '/pdf/' + k}
            label={words(k) + ' PDF'}
          />
        ))}
      </div>
    </div>
  )
}
function PaymentInfo({ p, me }: { p: Payment; me: User }) {
  const health = useApi<Health>('/health', false)
  const base = '/bookings/' + p.booking_id
  return (
    <>
      <div className="split">
        <h3>{money(p.amount)}</h3>
        <Badge text={p.status} />
      </div>
      <p>
        {p.reference && 'Reference · ' + p.reference}
        {p.transaction && ' · Transaction ' + p.transaction}
        <br />
        Refunds · {money(p.refunded)}
        {p.commission && (
          <>
            {' '}
            · Commission {money(p.commission.amount)} · Net{' '}
            {money(p.amount - p.refunded - p.commission.amount)}
          </>
        )}
      </p>
      {p.refunds?.map((f) => (
        <small key={f.reference}>
          {f.reference} · {money(f.amount)} · {f.status}
        </small>
      ))}
      {p.payout && (
        <p>
          Payout · {money(p.payout.amount)} · {p.payout.reference}
        </p>
      )}
      {me.role === 'customer' &&
        ['due', 'pending'].includes(p.status) &&
        (health.data?.payments ? (
          <Act
            label="Pay securely"
            variant="default"
            action={async () => {
              location.assign((await api<{ url: string }>(base + '/checkout', 'POST')).url)
            }}
          />
        ) : (
          <small>Online payments are unavailable. The invoice remains unpaid.</small>
        ))}
      {p.reference && me.role !== 'technician' && (
        <Act label="Refresh payment status" path={base + '/sync-payment'} />
      )}
      {me.role === 'admin' && p.commission && !p.payout && p.amount > p.refunded && (
        <Modal label="Record external payout">
          <Form
            label="Record transfer"
            run={(f) => api('/admin/payouts/' + p.id, 'POST', { reference: val(f, 'reference') })}
          >
            <p>Only enter a completed external transfer. This action does not send money.</p>
            <Field name="reference" label="Bank transfer reference" />
          </Form>
        </Modal>
      )}
    </>
  )
}
export function Payments({ me }: { me: User }) {
  return (
    <Paged<Payment>
      path="/payments"
      empty="No repair invoices yet."
      render={(p) => (
        <Card>
          <Link className="link" href={'/desk/jobs/' + p.booking_id}>
            Booking {p.booking_id.slice(0, 8)} · {date(p.created_at)}
          </Link>
          <PaymentInfo p={p} me={me} />
        </Card>
      )}
    />
  )
}
export function JobView({ id, me }: { id: string; me: User }) {
  const path = '/bookings/' + id
  const { data: j, error, dataUpdatedAt } = useApi<Job>(path, true, 6000)
  const [editing, setEditing] = useState(false)
  if (!j) return <Loading error={error} />
  const customer = me.role === 'customer',
    tech = me.role === 'technician',
    admin = me.role === 'admin',
    responding = open.includes(j.status)
  const chosen = j.quotes.find((q) => q.status === 'approved')
  const mine = j.offers.find((o) => o.technician_id === me.id)
  return (
    <>
      <Card>
        <div className="split">
          <h3>
            {j.device.brand} {j.device.model} · {j.device.category}
          </h3>
          <Badge text={j.status} />
        </div>
        <p>{j.problem}</p>
        <p>
          {date(j.appointment)} · {words(j.urgency)}
          <br />
          {j.address} {j.pin}
        </p>
        {!tech && j.status === 'request_received' && j.offers.length === 0 && (
          <p role="status">
            {new Date(j.appointment).getTime() <= dataUpdatedAt
              ? 'This visit time has passed. Reschedule to invite available technicians.'
              : 'Waiting for a verified ' +
                j.device.category.toLowerCase() +
                ' technician in PIN ' +
                j.pin +
                '. No invitation has been sent yet. Matching will run automatically when a technician is approved.'}
          </p>
        )}
        {!tech && j.status === 'technician_assigned' && (
          <p>
            Invitations sent · {j.offers.filter((o) => o.status === 'assigned').length}. Waiting for a
            response.
          </p>
        )}
        {j.technician && <p>Technician · {j.technician}</p>}
        {j.contact && (
          <div className="actions">
            {j.contact.phone && (
              <Button asChild size="sm">
                <a href={'tel:' + j.contact.phone}>Call {j.contact.name}</a>
              </Button>
            )}
            <a href="#conversation" className="link">
              Message {j.contact.name} →
            </a>
          </div>
        )}
        {!admin && (
          <Link className="link" href="/desk/support">
            Contact support
          </Link>
        )}
        <div className="actions">
          {j.media.map((m) => (
            <FileView key={m.id} id={m.id} mime={m.mime} />
          ))}
        </div>
        {j.offers
          .filter((o) => o.reason)
          .map((o) => (
            <small key={o.technician_id}>Declined · {o.reason}</small>
          ))}
        <div className="actions">
          {customer && ['request_received', 'technician_assigned'].includes(j.status) && (
            <Button size="sm" variant="outline" onClick={() => setEditing(!editing)}>
              {editing ? 'Close editor' : 'Edit request'}
            </Button>
          )}
          {!tech && responding && <Act path={path + '/match'} label="Find more technicians" />}
          {customer && (responding || j.status === 'confirmed') && (
            <Modal label="Reschedule">
              <Form
                label="Change appointment"
                run={(f) =>
                  api(path + '/reschedule', 'POST', {
                    appointment: new Date(val(f, 'appointment')).toISOString(),
                  })
                }
              >
                <Field type="datetime-local" label="New appointment" name="appointment" />
              </Form>
            </Modal>
          )}
          {((customer && (responding || j.status === 'confirmed')) ||
            (admin && !['completed', 'cancelled', 'disputed'].includes(j.status))) && (
            <Reason label="Cancel booking" path={path + '/cancel'} />
          )}
          {tech && mine?.status === 'assigned' && (
            <>
              <Act path={path + '/accept'} label="Accept job" variant="default" />
              <Reason label="Decline job" path={path + '/decline'} />
            </>
          )}
          {tech && j.status === 'confirmed' && (
            <Act path={path + '/progress/on_the_way'} label="On my way" variant="default" />
          )}
          {tech && j.status === 'on_the_way' && (
            <Act path={path + '/progress/in_progress'} label="Start repair" variant="default" />
          )}
        </div>
      </Card>
      {editing && <Book user={me} existing={j} onEdited={() => setEditing(false)} />}
      {tech && mine?.status === 'accepted' && <QuoteForm path={path} />}
      {j.quotes.length > 0 && (
        <>
          <h3>Quotations</h3>
          <div className={j.quotes.length > 1 ? 'two' : 'stack'}>
            {j.quotes.map((q) => (
              <Price key={q.id} path={path} q={q} canApprove={customer && responding} />
            ))}
          </div>
        </>
      )}
      {tech && j.status === 'in_progress' && chosen && <Completion path={path} q={chosen} />}
      {j.repair && (
        <Card title="Repair record">
          <RecordDetails job={j} />
          {customer && !j.customer_confirmed && j.status === 'completed' && (
            <Act path={path + '/confirm'} label="Confirm work completed" variant="default" />
          )}
        </Card>
      )}
      {j.payment && (
        <Card title="Invoice and payment">
          <PaymentInfo p={j.payment} me={me} />
        </Card>
      )}
      {j.technician_id && (
        <Card title="Booking messages">
          <div id="conversation" />
          {j.messages.map((m) => (
            <div className="hint" key={m.id}>
              <small>
                {me.id === m.sender_id
                  ? 'You'
                  : m.sender_id === j.technician_id
                    ? 'Technician'
                    : 'Customer'}{' '}
                · {date(m.created_at)}
              </small>
              <p>{m.body}</p>
            </div>
          ))}
          {!admin && j.status !== 'cancelled' && (
            <Form
              key={j.messages.length}
              label="Send message"
              run={(f) => api(path + '/messages', 'POST', { body: val(f, 'body') })}
            >
              <Text label="Message" />
            </Form>
          )}
        </Card>
      )}
      {j.review ? (
        <Card title="Review">
          {j.review.removed ? (
            <p>Removed by moderation</p>
          ) : (
            <>
              <p>
                {j.review.rating}/5 · {j.review.body}
              </p>
              {tech && !j.review.reported && (
                <Reason label="Report review" path={path + '/report-review'} />
              )}
            </>
          )}
        </Card>
      ) : (
        customer &&
        j.status === 'completed' && (
          <Card title="How was the repair?">
            <Form
              label="Submit review"
              run={async (f) =>
                api(path + '/review', 'POST', {
                  rating: Number(val(f, 'rating')),
                  body: val(f, 'body'),
                  evidence_id: await fileId(f, 'photo', 'evidence'),
                })
              }
            >
              <label>
                Rating
                <select name="rating">
                  {[5, 4, 3, 2, 1].map((n) => (
                    <option key={n} value={n}>
                      {n} out of 5
                    </option>
                  ))}
                </select>
              </label>
              <Text label="Your review" />
              <PhotoInput label="Private evidence (optional)" />
            </Form>
          </Card>
        )
      )}
      {j.history.length > 0 && (
        <Card title="Booking timeline">
          {j.history.map((h, i) => (
            <div className="event" key={i}>
              <b>{words(h.status)}</b>
              <small>
                {date(h.created_at)} {h.note}
              </small>
            </div>
          ))}
        </Card>
      )}
      {j.complaints.map((c) => (
        <Card key={c.id} title="Complaint">
          <p>{c.body}</p>
          <strong>{c.resolution || 'Under review'}</strong>
          {admin && !c.resolution && (
            <Reason label="Resolve complaint" path={'/admin/complaints/' + c.id + '/resolve'} />
          )}
        </Card>
      ))}
      {customer && (
        <div className="actions">
          <Modal label="Ask about this booking">
            <Assistant job={j} />
          </Modal>
          {j.status !== 'disputed' && (
            <Modal label="Raise a complaint">
              <Form
                label="Submit complaint"
                run={async (f) =>
                  api(path + '/complaints', 'POST', {
                    body: val(f, 'body'),
                    evidence_id: await fileId(f, 'photo', 'evidence'),
                  })
                }
              >
                <Text label="What happened?" />
                <PhotoInput label="Evidence (optional)" />
              </Form>
            </Modal>
          )}
        </div>
      )}
    </>
  )
}
