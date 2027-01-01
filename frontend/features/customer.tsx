import { useState, useRef, useEffect } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import Link from 'next/link'
import { ArrowRight, Mic, Plus, Sparkles } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { useApi } from '@/hooks/useApi'
import { api, upload } from '@/services/api'
import { Button } from '@/components/ui/button'
import { Product } from '@/components/brand'
import {
  Card,
  Form,
  Field,
  PhotoInput,
  Loading,
  FileView,
  Badge,
  Empty,
  Modal,
  Act,
  Paged,
  fileId,
  val,
} from '@/components/workspace'
import type { Device, Job, Category, Tech, User, Health, Attachment } from '@/types'
import { money, date } from '@/lib/utils'
import { RecordDetails } from './job'
export function DeviceForm({
  device: d,
  category,
  done,
}: {
  device?: Device
  category?: string
  done?: (id: string) => void
}) {
  const cats = useApi<Category[]>('/categories', false)
  return (
    <Form
      label={d ? 'Update appliance' : 'Save appliance'}
      run={async (f) => {
        const result = await api<Device>('/appliances' + (d ? '/' + d.id : ''), d ? 'PUT' : 'POST', {
          category_id: val(f, 'category'),
          brand: val(f, 'brand'),
          model: val(f, 'model'),
          serial: val(f, 'serial'),
          purchased: val(f, 'purchased') || null,
          warranty: val(f, 'warranty') || null,
          photo_id: await fileId(f, 'photo', 'appliance', d?.photo_id),
        })
        done?.(result.id)
      }}
    >
      <label>
        Appliance category
        <select
          name="category"
          required
          defaultValue={d?.category_id || category || ''}
          key={cats.data?.length}
        >
          <option value="">Choose category</option>
          {cats.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      <div className="two">
        <Field label="Brand" name="brand" minLength={2} defaultValue={d?.brand} />
        <Field label="Model" name="model" minLength={2} defaultValue={d?.model} />
      </div>
      <Field name="serial" label="Serial number (optional)" required={false} defaultValue={d?.serial} />
      <div className="two">
        <Field
          name="purchased"
          label="Purchased on"
          type="date"
          required={false}
          defaultValue={d?.purchased || ''}
        />
        <Field
          name="warranty"
          label="Warranty expiry"
          type="date"
          required={false}
          defaultValue={d?.warranty || ''}
        />
      </div>
      <PhotoInput label="Appliance photo (optional)" />
    </Form>
  )
}
export function Appliances() {
  const [archived, archive] = useState(false)
  const devices = useApi<Device[]>('/appliances?archived=' + archived)
  const cats = useApi<Category[]>('/categories', false)
  const router = useRouter()
  return (
    <>
      <div className="split">
        <Button size="sm" variant="outline" onClick={() => archive(!archived)}>
          {archived ? 'Current appliances' : 'View archived'}
        </Button>
        <Modal label="Add appliance" variant="default">
          <DeviceForm done={(id) => router.push('/desk/appliances/' + id)} />
        </Modal>
      </div>
      {!devices.data ? (
        <Loading error={devices.error} />
      ) : devices.data.length ? (
        <div className="two">
          {devices.data.map((a) => (
            <Card key={a.id}>
              <div className="row">
                {a.photo_id ? (
                  <FileView label="Appliance" id={a.photo_id} />
                ) : (
                  <Product position={cats.data?.find((c) => c.id === a.category_id)?.position ?? 8} />
                )}
                <div>
                  <h3>
                    {a.brand} {a.model}
                  </h3>
                  <p>{cats.data?.find((c) => c.id === a.category_id)?.name}</p>
                  <small>Warranty · {a.warranty || 'Not recorded'}</small>
                </div>
              </div>
              <Link className="link" href={'/desk/appliances/' + a.id}>
                View Repair Passport <ArrowRight size={16} />
              </Link>
            </Card>
          ))}
        </div>
      ) : (
        <Empty>
          {archived ? 'No archived appliances.' : 'Add an appliance to start its Repair Passport.'}
        </Empty>
      )}
    </>
  )
}
export function Passport({ id }: { id: string }) {
  const { data, error } = useApi<{ appliance: Device; repairs: Job[] }>(
    '/appliances/' + id + '/passport',
  )
  const router = useRouter()
  if (!data) return <Loading error={error} />
  const a = data.appliance
  return (
    <>
      <Card>
        <div className="split">
          <h3>
            {a.brand} {a.model}
          </h3>
          <Badge text={a.archived ? 'archived' : 'registered'} />
        </div>
        {a.photo_id && <FileView id={a.photo_id} label="Appliance" />}
        <p>
          Serial · {a.serial || 'Unrecorded'}
          <br />
          Purchased · {a.purchased || 'Unrecorded'}
          <br />
          Warranty expiry · {a.warranty || 'Unrecorded'}
        </p>
        {!a.archived && (
          <div className="actions">
            <Button asChild size="sm">
              <Link href={'/desk/book?device=' + a.id}>Book a repair</Link>
            </Button>
            <Modal label="Edit details">
              <DeviceForm device={a} />
            </Modal>
            <Modal label="Delete appliance" variant="destructive">
              <p>This archives the appliance and keeps past records available.</p>
              <Act
                label="Confirm deletion"
                action={async () => {
                  await api('/appliances/' + id, 'DELETE')
                  router.push('/desk/appliances')
                }}
              />
            </Modal>
          </div>
        )}
      </Card>
      <h3>Service history</h3>
      {!data.repairs.length && <Empty>No completed repairs yet.</Empty>}
      {data.repairs.map((j) => (
        <Card key={j.id}>
          <div className="split">
            <Link className="link" href={'/desk/jobs/' + j.id}>
              {date(j.repair?.finished)}
            </Link>
            <strong>{money(j.payment!.amount)}</strong>
          </div>
          <p>Reported · {j.problem}</p>
          <RecordDetails job={j} />
        </Card>
      ))}
    </>
  )
}
function TechInfo({ t }: { t: Tech }) {
  return (
    <>
      <div className="row">
        <FileView id={t.photo_id} label="Verified" />
        <div>
          <h3>{t.name}</h3>
          <small>
            {t.business} · {t.experience} years’ experience
          </small>
          <p>
            {t.completed} repairs · {t.rating ? Number(t.rating).toFixed(1) + ' / 5' : 'No ratings yet'}
          </p>
        </div>
      </div>
      <p>
        {t.skills}
        <br />
        {t.categories.join(', ')}
      </p>
      <small>Service PIN codes · {t.pins.join(', ')}</small>
      {t.reviews.length > 0 && (
        <details>
          <summary>Recent reviews</summary>
          {t.reviews.map((r, i) => (
            <p key={i}>
              {r.rating}/5 · {r.body}
            </p>
          ))}
        </details>
      )}
    </>
  )
}
export function Discover() {
  const [pin, setPin] = useState(''),
    [cat, setCat] = useState('')
  const cats = useApi<Category[]>('/categories', false)
  const path = '/technicians?pin=' + encodeURIComponent(pin) + (cat ? '&category=' + cat : '')
  return (
    <>
      <div className="two">
        <Field
          label="Service PIN code"
          placeholder="All areas"
          value={pin}
          maxLength={6}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
        />
        <label>
          Appliance category
          <select value={cat} onChange={(e) => setCat(e.target.value)}>
            <option value="">All services</option>
            {cats.data?.map((c) => (
              <option value={c.id} key={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Paged<Tech>
        key={path}
        path={path}
        empty="No verified professionals match these filters."
        render={(t) => (
          <Card>
            <TechInfo t={t} />
            <Link
              className="link"
              href={'/desk/book?technician=' + t.id + '&pin=' + (pin || t.pins[0]) + '&category=' + cat}
            >
              Request a quote <ArrowRight size={16} />
            </Link>
          </Card>
        )}
      />
    </>
  )
}
export function Assistant({
  job,
  apply,
  initial = '',
  photo,
  category,
}: {
  job?: Job
  apply?: (s: string) => void
  initial?: string
  photo?: string
  category?: string
}) {
  const health = useApi<Health>('/health', false)
  const [lang, setLang] = useState('English'),
    [mode, setMode] = useState(apply ? 'classify' : job?.repair ? 'summary' : 'support'),
    [input, setInput] = useState<string>()
  const [recording, setRecording] = useState(false),
    [error, setError] = useState('')
  const recorder = useRef<MediaRecorder | null>(null)
  useEffect(
    () => () => {
      recorder.current?.stream.getTracks().forEach((t) => t.stop())
    },
    [],
  )
  const task = useMutation({
    mutationFn: (audio?: Blob) => {
      if (audio) {
        const form = new FormData()
        form.append('file', audio, 'voice.webm')
        return api<{ text: string }>('/ai/transcribe', 'POST', form)
      }
      return api<{ text: string }>('/ai/ask', 'POST', {
        text: mode === 'summary' ? null : (input ?? initial),
        mode,
        language: lang,
        category: category || '',
        booking_id: job?.id,
        photo_id: mode === 'classify' ? photo : undefined,
      })
    },
  })
  async function record() {
    if (recording) {
      recorder.current?.stop()
      return
    }
    try {
      if (!MediaRecorder.isTypeSupported('audio/webm')) throw Error()
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mic = new MediaRecorder(stream, { mimeType: 'audio/webm' })
      recorder.current = mic
      mic.ondataavailable = (e) => {
        stream.getTracks().forEach((t) => t.stop())
        setRecording(false)
        task.mutate(e.data)
      }
      mic.start()
      setRecording(true)
      setError('')
      setTimeout(() => {
        if (mic.state === 'recording') mic.stop()
      }, 45000)
    } catch {
      setError('Allow microphone access in a browser with WebM support.')
    }
  }
  return (
    <div className="stack">
      <p>
        Optional assistance · Review all suggestions. Only send relevant details. Selected text and any
        attached fault photo for classification go to the AI provider.
      </p>
      <div className="two">
        <label>
          Language
          <select value={lang} onChange={(e) => setLang(e.target.value)}>
            {['English', 'Hindi', 'Kannada'].map((l) => (
              <option key={l}>{l}</option>
            ))}
          </select>
        </label>
        <label>
          Task
          <select
            value={mode}
            onChange={(e) => {
              task.reset()
              setMode(e.target.value)
            }}
          >
            <option value="support">Ask about service</option>
            {apply && <option value="classify">Preliminary fault estimate</option>}
            {!job && <option value="draft">Draft service request</option>}
            {job?.repair && <option value="summary">Summarise report</option>}
          </select>
        </label>
      </div>
      {mode !== 'summary' && (
        <label>
          Question or symptoms
          <textarea value={input ?? initial} onChange={(e) => setInput(e.target.value)} />
        </label>
      )}
      {health.data?.ai ? (
        <Button type="button" disabled={task.isPending} onClick={() => task.mutate(undefined)}>
          <Sparkles size={16} />
          Request suggestion
        </Button>
      ) : (
        <small>AI assistance is not configured.</small>
      )}
      {apply &&
        (health.data?.voice ? (
          <Button type="button" variant="outline" onClick={record}>
            <Mic size={16} />
            {recording ? 'Stop and transcribe' : 'Record symptoms · 45 seconds'}
          </Button>
        ) : (
          <small>Voice transcription is not configured.</small>
        ))}
      {task.isPending && <p>Working…</p>}
      {(task.error || error) && <div className="error">{task.error?.message || error}</div>}
      {task.data && (
        <div className="hint stack">
          <b>Draft only · Verify before use</b>
          <p>{task.data.text}</p>
          {(task.variables || mode === 'draft') &&
            (apply ? (
              <Button type="button" onClick={() => apply(task.data.text)}>
                Use in description
              </Button>
            ) : (
              <Link
                className="link"
                href="/desk/book"
                onClick={() => sessionStorage.setItem('draft', task.data.text)}
              >
                Review and book
              </Link>
            ))}
        </div>
      )}
    </div>
  )
}
export function Book({
  user,
  existing,
  onEdited,
}: {
  user: User
  existing?: Job
  onEdited?: () => void
}) {
  const search = useSearchParams(),
    router = useRouter()
  const devices = useApi<Device[]>('/appliances')
  const cats = useApi<Category[]>('/categories', false)
  const category = search.get('category') || ''
  const [id, setId] = useState(existing?.appliance_id || search.get('device') || '')
  const selected =
    devices.data?.find((d) => d.id === id) ||
    (!id ? devices.data?.find((d) => d.category_id === category) : undefined)
  const [adding, setAdding] = useState(false),
    [pin, setPin] = useState(existing?.pin || search.get('pin') || user.profile.pin || '')
  const [problem, setProblem] = useState(
    () =>
      existing?.problem || (typeof window === 'undefined' ? '' : sessionStorage.getItem('draft') || ''),
  )
  useEffect(() => {
    if (!existing) sessionStorage.removeItem('draft')
  }, [existing])
  const [media, setMedia] = useState<Attachment[]>(existing?.media || [])
  const files = useMutation({
    mutationFn: async (list: File[]) => {
      if (list.length + media.length > 6) throw Error('Up to six attachments')
      for (const file of list) {
        const item = await upload(file, 'request')
        setMedia((m) => [...m, item])
      }
    },
  })
  const matches = useApi<Tech[]>(
    pin.length === 6 && selected
      ? '/technicians?pin=' + encodeURIComponent(pin) + '&category=' + selected.category_id
      : '',
    true,
    15000,
  )
  if (!devices.data) return <Loading error={devices.error} />
  const needsNew = adding || (!devices.data.length && !id) || (!id && category && !selected)
  if (needsNew)
    return (
      <Card title="First, register your appliance">
        <DeviceForm
          category={category}
          done={(id) => {
            setId(id)
            setAdding(false)
          }}
        />
        {!!devices.data.length && (
          <Link className="link" href="/desk/book">
            Use an existing appliance
          </Link>
        )}
      </Card>
    )
  return (
    <Card title={existing ? 'Edit request' : 'Request a technician'}>
      <Form
        label={existing ? 'Update request' : 'Submit service request'}
        run={async (f) => {
          if (!selected || files.isPending)
            throw Error('Choose an appliance and finish uploading files.')
          if (matches.isLoading) throw Error('Wait for technician matching to finish.')
          const requested = search.get('technician')
          const technicians = f.getAll('technicians')
          if (requested && !technicians.length)
            throw Error('Select an available technician or start a new request without a preference.')
          const j = await api<Job>(
            existing ? '/requests/' + existing.id : '/requests',
            existing ? 'PUT' : 'POST',
            {
              appliance_id: selected.id,
              problem,
              address: val(f, 'address'),
              pin,
              urgency: val(f, 'urgency'),
              appointment: new Date(val(f, 'appointment')).toISOString(),
              technicians,
              media: media.map((m) => m.id),
            },
          )
          if (existing) onEdited?.()
          else router.push('/desk/jobs/' + j.id)
        }}
      >
        <div className="split">
          <label className="grow">
            Appliance
            <select
              required
              value={selected?.id || ''}
              disabled={!!existing}
              onChange={(e) => setId(e.target.value)}
            >
              <option value="">Choose appliance</option>
              {devices.data.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.brand} {d.model} · {cats.data?.find((c) => c.id === d.category_id)?.name}
                </option>
              ))}
            </select>
          </label>
          {!existing && (
            <Button type="button" variant="outline" onClick={() => setAdding(true)}>
              <Plus size={15} />
              Add new
            </Button>
          )}
        </div>
        <label>
          What’s wrong?
          <textarea
            required
            placeholder="Describe the symptoms and when they started"
            minLength={3}
            value={problem}
            onChange={(e) => setProblem(e.target.value)}
          />
        </label>
        <Field
          type="file"
          multiple
          required={false}
          label="Photos or MP4 clips · 4 MB each, up to six"
          accept="image/jpeg,image/png,image/webp,video/mp4"
          onChange={(e) => {
            files.mutate(Array.from(e.target.files || []))
            e.target.value = ''
          }}
        />
        {files.isPending && <small>Uploading…</small>}
        {files.error && <small className="error">{files.error.message}</small>}
        <div className="actions">
          {media.map((m) => (
            <div key={m.id}>
              <FileView id={m.id} mime={m.mime} />
              <button
                className="link"
                type="button"
                onClick={() => setMedia(media.filter((x) => x.id !== m.id))}
              >
                Remove
              </button>
            </div>
          ))}
        </div>
        <details>
          <summary>AI suggestions and voice input</summary>
          <Assistant
            apply={setProblem}
            initial={problem}
            key={selected?.id}
            photo={media.find((m) => m.mime === 'image/jpeg')?.id}
            category={cats.data?.find((c) => c.id === selected?.category_id)?.name}
          />
        </details>
        <Field
          label="Service address"
          defaultValue={existing?.address || user.profile.address}
          name="address"
          minLength={3}
        />
        <div className="two">
          <Field
            label="PIN code"
            inputMode="numeric"
            value={pin}
            maxLength={6}
            pattern="[1-9][0-9]{5}"
            onChange={(e) => setPin(e.target.value)}
          />
          <label>
            Urgency
            <select name="urgency" defaultValue={existing?.urgency}>
              {['standard', 'urgent', 'flexible'].map((u) => (
                <option key={u}>{u}</option>
              ))}
            </select>
          </label>
        </div>
        <Field name="appointment" type="datetime-local" label="Preferred visit · local date and time" />
        {matches.data && (
          <div className="stack">
            <strong>Local technicians</strong>
            {matches.data.length ? (
              <>
                <small>
                  Choose up to 10 or leave blank to invite up to 10 matching professionals. Request
                  photos and descriptions will be shared with invitees.
                </small>
                {matches.data.map((t) => (
                  <label className="row" key={t.id}>
                    <input
                      type="checkbox"
                      name="technicians"
                      defaultChecked={t.id === search.get('technician')}
                      value={t.id}
                    />
                    {t.name} · {t.skills} · {t.completed} jobs
                  </label>
                ))}
              </>
            ) : (
              <p>
                No verified technician covers this PIN and category yet. We’ll automatically invite a
                match if one becomes available before your visit.
              </p>
            )}
          </div>
        )}
        <label className="row">
          <input type="checkbox" required />
          I’ve reviewed the description, attachments and appointment.
        </label>
      </Form>
    </Card>
  )
}
