'use client'
import { catalogueOnly, Unavailable } from '@/components/availability'
import { useState } from 'react'
import { z } from 'zod'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { ArrowRight, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Brand } from '@/components/brand'
import { api, setToken, selectSession } from '@/services/api'
const titles: Record<string, string> = {
  login: 'Welcome back',
  register: 'Create your account',
  forgot: 'Reset your password',
  reset: 'Choose a new password',
  verify: 'Verify your email',
}
export function Auth({ page }: { page: string }) {
  const query = useSearchParams(),
    reg = page === 'register',
    login = page === 'login'
  const [role, setRole] = useState(query.get('role') === 'technician' ? 'technician' : 'customer')
  const [message, setMessage] = useState('')
  const schema = z.object({
    name: reg ? z.string().trim().min(2) : z.string().optional(),
    email: reg || login || page === 'forgot' ? z.email() : z.string().optional(),
    phone: reg
      ? z.string().regex(/^\+?\d{10,15}$/, 'Enter a valid phone number')
      : z.string().optional(),
    password:
      reg || login || page === 'reset'
        ? z
            .string()
            .min(login ? 1 : 10)
            .max(128)
        : z.string().optional(),
  })
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema) })
  if (catalogueOnly) return <Unavailable />
  const requested = query.get('next') || ''
  const dest = requested.startsWith('/desk') ? requested : '/desk'
  const alternate = (login ? '/register' : '/login') + '?next=' + encodeURIComponent(dest)
  return (
    <main className="auth">
      <div className="auth-photo">
        <div>
          <ShieldCheck size={38} />
          <h2>
            Reliable repairs.
            <br />
            Complete transparency.
          </h2>
        </div>
      </div>
      <div className="auth-box">
        <Brand />
        <h1>{titles[page]}</h1>
        {reg && (
          <div className="segments">
            {['customer', 'technician'].map((r) => (
              <button key={r} className={role === r ? 'selected' : ''} onClick={() => setRole(r)}>
                {r === 'customer' ? 'Customer' : 'Technician'}
              </button>
            ))}
          </div>
        )}
        {reg && role === 'technician' && (
          <p>Next, add your service areas and identity documents for review.</p>
        )}
        <form
          onSubmit={handleSubmit(async (values) => {
            setMessage('')
            try {
              const payload = {
                ...values,
                ...(reg ? { role } : {}),
                ...(['verify', 'reset'].includes(page)
                  ? { token: new URLSearchParams(location.hash.slice(1)).get('token') || '' }
                  : {}),
              }
              const r = await api<{
                access_token: string
                session_scope?: string
                role: string
                message: string
              }>('/auth/' + page, 'POST', payload, false)
              if (r.access_token) {
                selectSession(r.session_scope)
                setToken(r.access_token)
                location.assign(
                  r.role === 'technician' && reg
                    ? '/desk/application'
                    : r.role === 'customer'
                      ? dest
                      : '/desk',
                )
              } else setMessage(r.message || 'Success. You can now log in.')
            } catch (e) {
              setMessage((e as Error).message)
            }
          })}
        >
          {reg && (
            <label>
              Full name
              <input {...register('name')} autoComplete="name" />
            </label>
          )}
          {(reg || login || page === 'forgot') && (
            <label>
              Email address
              <input type="email" {...register('email')} autoComplete="email" />
            </label>
          )}
          {reg && (
            <label>
              Phone number
              <input type="tel" {...register('phone')} autoComplete="tel" />
            </label>
          )}
          {(reg || login || page === 'reset') && (
            <label>
              Password
              <input
                type="password"
                {...register('password')}
                autoComplete={login ? 'current-password' : 'new-password'}
                placeholder={login ? '' : 'At least 10 characters'}
              />
            </label>
          )}
          {login && (
            <Link className="link" href="/forgot">
              Forgot password?
            </Link>
          )}
          {Object.entries(errors).map(([k, v]) => (
            <small className="error" key={k}>
              {k} · {v.message}
            </small>
          ))}
          {message && <p role="status">{message}</p>}
          <Button disabled={isSubmitting}>
            {isSubmitting
              ? 'Please wait…'
              : reg
                ? 'Create account'
                : login
                  ? 'Log in'
                  : page === 'forgot'
                    ? 'Request reset link'
                    : page === 'reset'
                      ? 'Save password'
                      : 'Verify email'}{' '}
            <ArrowRight size={17} />
          </Button>
        </form>
        <p>
          {login ? 'New to FixSure? ' : reg ? 'Already registered? ' : ''}
          <Link href={alternate} className="link">
            {login ? 'Sign up' : 'Log in'}
          </Link>
        </p>
      </div>
    </main>
  )
}
