import { cp } from 'node:fs/promises'
await cp('public', '.next/standalone/public', { recursive: true })
await cp('.next/static', '.next/standalone/.next/static', { recursive: true })
process.env.HOSTNAME = process.env.WEB_HOST || '127.0.0.1'
await import('./.next/standalone/server.js')
