const backend = process.env.BACKEND_URL || (process.env.VERCEL ? '' : 'http://127.0.0.1:8000')
if (backend && process.env.VERCEL && !backend.startsWith('https://'))
  throw Error('Set an HTTPS BACKEND_URL')
export default {
  env: { NEXT_PUBLIC_CATALOGUE_ONLY: String(!backend) },
  poweredByHeader: false,
  devIndicators: false,
  output: 'standalone',
  httpAgentOptions: { keepAlive: false },
  experimental: { cpus: 2 },
  async rewrites() {
    if (!backend) return []
    return [{ source: '/api/:path*', destination: backend + '/api/:path*' }]
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          {
            key: 'Content-Security-Policy',
            value:
              "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'" +
              (process.env.NODE_ENV === 'development' ? " 'unsafe-eval'" : '') +
              "; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'",
          },
        ],
      },
    ]
  },
}
