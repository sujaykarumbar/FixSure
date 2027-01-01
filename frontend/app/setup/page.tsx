'use client'

import { useState } from 'react'
import { Brand } from '@/components/brand'
import { Button } from '@/components/ui/button'
import { api, selectSession } from '@/services/api'
import { catalogueOnly, Unavailable } from '@/components/availability'
import Link from 'next/link'

export default function Setup() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  if (catalogueOnly) return <Unavailable />
  return (
    <main className="auth">
      <div className="auth-photo">
        <div>
          <h2>Manage technician verification.</h2>
        </div>
      </div>
      <div className="auth-box">
        <Brand />
        <h1>Set up the first administrator</h1>
        <p>
          For the deployment owner only. Copy FIRST_ADMIN_TOKEN from your Render service’s Environment
          page. Use a separate email so your customer and technician accounts stay unchanged.
        </p>
        <form
          onSubmit={async (event) => {
            event.preventDefault()
            const form = new FormData(event.currentTarget)
            if (form.get('password') !== form.get('confirmation')) {
              setError('Passwords do not match.')
              return
            }
            setBusy(true)
            setError('')
            try {
              const result = await api<{ session_scope: string }>(
                '/auth/first-admin',
                'POST',
                {
                  email: form.get('email'),
                  password: form.get('password'),
                  token: form.get('token'),
                },
                false,
              )
              selectSession(result.session_scope)
              location.replace('/desk/users')
            } catch (e) {
              setError((e as Error).message)
              setBusy(false)
            }
          }}
        >
          <label>
            Setup code
            <input type="password" name="token" required autoComplete="off" />
          </label>
          <label>
            Administrator email
            <input type="email" name="email" required autoComplete="username" />
          </label>
          <label>
            Password
            <input
              type="password"
              name="password"
              minLength={14}
              required
              autoComplete="new-password"
              placeholder="At least 14 characters"
            />
          </label>
          <label>
            Confirm password
            <input
              type="password"
              name="confirmation"
              minLength={14}
              required
              autoComplete="new-password"
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <Button disabled={busy}>{busy ? 'Please wait…' : 'Create administrator'}</Button>
        </form>
        <Link className="link" href="/login">
          Already set up? Log in
        </Link>
      </div>
    </main>
  )
}
