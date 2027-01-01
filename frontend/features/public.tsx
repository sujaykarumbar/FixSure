'use client'
import { catalogueOnly, Unavailable } from '@/components/availability'
import Link from 'next/link'
import { useState } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  ShieldCheck,
  ClipboardCheck,
  FileClock,
  Menu,
  X,
  Search,
  BadgeCheck,
  ReceiptText,
  CalendarDays,
  ChevronRight,
  Wrench,
  History,
  Check,
  Plus,
} from 'lucide-react'
import { Brand, Product } from '@/components/brand'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/useApi'
import type { Category } from '@/types'
import { api } from '@/services/api'
const catalogue = [
  ['Air conditioner', 'Cooling, drainage and airflow'],
  ['Refrigerator', 'Cooling, leaks and unusual noise'],
  ['Washing machine', 'Drainage, spin and wash cycles'],
  ['Television', 'Display, audio and power'],
  ['Microwave', 'Heating, door and turntable'],
  ['Water purifier', 'Filters, water flow and leaks'],
  ['Dishwasher', 'Cleaning, drainage and racks'],
  ['Electrical equipment', 'Water heaters and other electrical equipment'],
  ['Other appliances', 'Tell us which appliance needs attention'],
]
const nav = [
  ['Services', '/services'],
  ['How it works', '/how-it-works'],
  ['Repair Passport', '/passport'],
  ['For technicians', '/technicians'],
]
const links = [
  ['For customers', '/customers'],
  ['About us', '/about'],
  ['Contact us', '/contact'],
  ['FAQs', '/faq'],
  ['Privacy policy', '/privacy'],
  ['Terms of service', '/terms'],
]
const faq = [
  [
    'How much will a repair cost?',
    'A technician sends an itemised quote with inspection, labour, parts and any extra charges. You see the total and estimated time before you choose.',
  ],
  [
    'How do you verify technicians?',
    'An administrator checks each application, including identity documents and service details. Only approved, active technicians can receive new jobs.',
  ],
  [
    'What happens if nobody covers my area?',
    'Your request stays open. Open its details to retry matching, change the address before a response, or cancel.',
  ],
  [
    'Can I reschedule or cancel a visit?',
    'Open the booking before the technician sets out. Choose another time or cancel with a reason. After departure, use the complaint option for support.',
  ],
  [
    'Is my repair covered by a warranty?',
    'Coverage varies by repair. Open your appliance’s Repair Passport to see exactly what the technician recorded.',
  ],
  [
    'How do I report a problem?',
    'Open the booking and select Raise a complaint. You can attach an image and track the response there.',
  ],
]
const copy: Record<string, string[]> = {
  about: [
    'One place for appliance care',
    'FixSure connects households in India with local repair professionals. We built it around three questions. Who is arriving? What will it cost? What work was done?',
    'Compare verified profiles, approve a written price and keep an accessible service record for every appliance.',
  ],
  customers: [
    'Stay in control of every visit',
    'Save your appliances once. Request help when something goes wrong and choose a professional who covers your PIN code.',
    'Compare quotes, message your technician after approval and follow the repair from departure through completion.',
  ],
  technicians: [
    'Grow your repair business',
    'Choose your service areas and appliance categories. Upload a profile photo and identity documents for administrator review.',
    'After approval, respond to local requests, submit transparent quotations and track earnings and recorded payouts.',
  ],
  privacy: [
    'Privacy policy',
    'We store contact information, service details and attachments to arrange repairs and maintain appliance histories. Technicians see the issue, uploaded request media and PIN before selection. The chosen professional receives the service address.',
    'Verification documents are available to the applicant and authorised administrators. Avoid including personal information in problem descriptions or media. Optional AI actions send the selected content to a configured provider. Payments use a hosted provider page.',
    'Session cookies support sign-in. Deleting an appliance archives it to preserve service and financial records. Contact support to request access, correction or deletion of your personal information.',
  ],
  terms: [
    'Terms of service',
    'Provide accurate account and appliance information. Bookings depend on coverage and technician availability. Approval confirms the itemised quotation. No additional charges may be introduced during completion.',
    'Customers can reschedule or cancel until the technician leaves. For later issues open a complaint. Warranty coverage is limited to the recorded terms. A service invoice alone does not confirm payment.',
    'One review is permitted per completed booking. Administrators may remove spam, abuse, unrelated content or personal details and must record a reason. Use the contact page for appeals.',
  ],
}
function Header() {
  const [open, setOpen] = useState(false)
  return (
    <header className="top">
      <div className="wrap topinner">
        <Brand />
        <nav className={open ? 'open' : ''}>
          {nav.map(([text, url]) => (
            <Link key={url} href={url}>
              {text}
            </Link>
          ))}
          <Link className="mobileLogin" href="/login">
            Log in
          </Link>
        </nav>
        <div className="row">
          <Link className="loginlink" href="/login">
            Log in
          </Link>
          <Button asChild>
            <Link href="/register">
              Sign up <ArrowUpRight size={17} />
            </Link>
          </Button>
          <button
            className="toggle"
            aria-expanded={open}
            aria-label="Menu"
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  )
}
function Hero() {
  return (
    <section className="hero">
      <div className="hero-photo" />
      <div className="wrap hero-content">
        <div className="hero-text">
          <div className="eyebrow">
            <ShieldCheck size={17} strokeWidth={2.4} /> Trusted home appliance care
          </div>
          <h1>
            Appliance repairs,
            <br />
            <span>made simple.</span>
          </h1>
          <p>Book verified technicians, compare upfront quotes, and track every repair in one place.</p>
          <div className="hero-actions row">
            <Button asChild size="lg">
              <Link href="/desk/book">
                Book a repair <ArrowRight size={20} />
              </Link>
            </Button>
            <Button variant="outline" size="lg" asChild>
              <Link href="/desk/technicians">
                <Search size={19} />
                Find a technician
              </Link>
            </Button>
          </div>
          <div className="assurances">
            <span>
              <BadgeCheck />
              Verified pros
            </span>
            <span>
              <ReceiptText />
              Clear pricing
            </span>
            <span>
              <History />
              Repair history
            </span>
          </div>
        </div>
        <Link className="floating" href="/passport">
          <span className="iconbox">
            <FileClock />
          </span>
          <div>
            <strong>Digital Repair Passport</strong>
            <small>Every repair, on record</small>
          </div>
          <ChevronRight size={17} />
        </Link>
      </div>
    </section>
  )
}
function Services({ all = false }: { all?: boolean }) {
  const q = useApi<Category[]>(catalogueOnly ? '' : '/categories', false)
  return (
    <section className="wrap service-section">
      <div className="section-heading">
        <h2>{all ? 'All repair services' : 'What needs fixing?'}</h2>
        {!all && (
          <Link href="/services">
            View all services <ArrowRight size={18} />
          </Link>
        )}
      </div>
      {catalogueOnly ? (
        <div className="stack">
          <div className="services">
            {catalogue.slice(0, all ? undefined : 6).map(([name, description], position) => (
              <Link key={name} href={all ? '/how-it-works' : '/services'}>
                <Product position={position} />
                <strong>{name}</strong>
                {all && <small>{description}</small>}
              </Link>
            ))}
          </div>
          <small>Service catalogue only. Accounts and bookings are temporarily unavailable.</small>
        </div>
      ) : q.isError ? (
        <button className="error" onClick={() => q.refetch()}>
          Services unavailable. Retry
        </button>
      ) : (
        <div className="services">
          {q.isLoading
            ? Array.from({ length: 6 }, (_, i) => <div key={i} className="skeleton" />)
            : q.data?.slice(0, all ? undefined : 6).map((c) => (
                <Link key={c.id} href={'/desk/book?category=' + c.id}>
                  <Product position={c.position} />
                  <strong>{c.name}</strong>
                  {all && <small>{c.description}</small>}
                </Link>
              ))}
        </div>
      )}
    </section>
  )
}
function Steps() {
  return (
    <section className="tint">
      <div className="wrap block-section">
        <h2>How FixSure works</h2>
        <div className="trio">
          {[
            [CalendarDays, 'Request a visit', 'Tell us what went wrong and pick a convenient time.'],
            [
              ClipboardCheck,
              'Compare quotes',
              'See the costs for parts and labour before you approve a technician.',
            ],
            [
              Wrench,
              'Follow the repair',
              'Track progress and keep the invoice, photos and warranty together.',
            ],
          ].map(([Icon, label, desc], i) => (
            <article key={i}>
              <span className="iconbox">
                <Icon />
              </span>
              <h3>{String(label)}</h3>
              <p>{String(desc)}</p>
            </article>
          ))}
        </div>
        <Button asChild>
          <Link href="/desk/book">
            Book a repair <ArrowRight size={17} />
          </Link>
        </Button>
      </div>
    </section>
  )
}
function Passport() {
  return (
    <section className="wrap passport block-section">
      <div>
        <span className="kicker">Digital Repair Passport</span>
        <h2>Your appliance’s service history, together.</h2>
        <p>
          Find the diagnosis, replaced parts, before and after photos, invoice and warranty for each
          visit.
        </p>
        <Button asChild>
          <Link href="/desk/appliances">
            Open my appliances <ArrowRight size={17} />
          </Link>
        </Button>
      </div>
      <div className="sample">
        <div className="row">
          <Product position={2} />
          <div>
            <small>Passport preview</small>
            <h3>Washing machine</h3>
          </div>
        </div>
        {['Service report', 'Parts and labour', 'Warranty details'].map((s) => (
          <div className="split" key={s}>
            {s}
            <Check size={18} />
          </div>
        ))}
      </div>
    </section>
  )
}
function FAQ() {
  return (
    <section className="wrap block-section faq">
      <h2>Frequently asked questions</h2>
      {faq.map(([a, b]) => (
        <details key={a}>
          <summary>
            {a}
            <Plus size={18} />
          </summary>
          <p>{b}</p>
        </details>
      ))}
    </section>
  )
}
function Contact() {
  const [msg, setMsg] = useState('')
  if (catalogueOnly) return <Unavailable />
  return (
    <section className="narrow block-section">
      <h1>Contact us</h1>
      <p>
        Send a question to the FixSure team. For an existing repair, raise a complaint from the booking.
      </p>
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          const f = e.currentTarget
          setMsg('Sending…')
          try {
            await api('/contact', 'POST', Object.fromEntries(new FormData(f)), false)
            f.reset()
            setMsg('Your message is in our support inbox.')
          } catch (e) {
            setMsg((e as Error).message)
          }
        }}
      >
        <label>
          Full name
          <input required minLength={2} name="name" />
        </label>
        <label>
          Email
          <input required type="email" name="email" />
        </label>
        <label>
          Message
          <textarea name="body" required minLength={3} />
        </label>
        <Button disabled={msg === 'Sending…'}>Send message</Button>
        <p role="status">{msg}</p>
      </form>
    </section>
  )
}
export function Public({ page }: { page: string }) {
  const home = page === 'home',
    info = copy[page]
  return (
    <>
      <Header />
      <main>
        {home && <Hero />}
        {(home || page === 'services') && <Services all={!home} />}
        {(home || page === 'how-it-works') && <Steps />}
        {home && (
          <section className="wrap block-section why">
            <div>
              <span className="kicker">Why choose FixSure</span>
              <h2>Know who’s coming to your door.</h2>
            </div>
            <div>
              <p>
                Compare verified technicians by their skills, service areas, completed repairs and
                customer reviews.
              </p>
              <Link className="link" href="/desk/technicians">
                Browse technicians <ArrowRight size={16} />
              </Link>
            </div>
          </section>
        )}
        {(home || page === 'passport') && <Passport />}
        {home && (
          <>
            <section className="quote">
              <div className="wrap">
                <small>Illustrative customer story · Demo</small>
                <h3>
                  “I could see exactly what the replacement part would cost before I agreed to the
                  repair.”
                </h3>
              </div>
            </section>
            <section className="wrap join">
              <h2>Repair appliances for a living?</h2>
              <Button asChild>
                <Link href="/register?role=technician">
                  Join as a technician <ArrowRight size={18} />
                </Link>
              </Button>
            </section>
          </>
        )}
        {(home || page === 'faq') && <FAQ />}
        {info && (
          <section className="narrow block-section">
            <h1>{info[0]}</h1>
            {info.slice(1).map((x) => (
              <p key={x}>{x}</p>
            ))}
            <Button asChild>
              <Link
                href={
                  page === 'technicians'
                    ? '/register?role=technician'
                    : ['terms', 'privacy'].includes(page)
                      ? '/contact'
                      : '/register'
                }
              >
                {page === 'technicians'
                  ? 'Apply as a technician'
                  : ['terms', 'privacy'].includes(page)
                    ? 'Contact support'
                    : 'Create an account'}{' '}
                <ArrowRight size={16} />
              </Link>
            </Button>
          </section>
        )}
        {page === 'contact' && <Contact />}
      </main>
      <footer>
        <div className="wrap">
          <div>
            <Brand />
            <p>
              Reliable Repairs. Verified Professionals.
              <br />
              Complete Transparency.
            </p>
          </div>
          <div className="footlinks">
            {[...nav, ...links].map(([label, url]) => (
              <Link key={label} href={url}>
                {label}
              </Link>
            ))}
          </div>
        </div>
      </footer>
    </>
  )
}
