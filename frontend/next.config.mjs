const backend = process.env.BACKEND_URL || 'http://127.0.0.1:8000'
export default {
  poweredByHeader: false,
  devIndicators: false,
  output: 'standalone',
  httpAgentOptions: { keepAlive: false },
  experimental: { cpus: 2 },
  async rewrites() {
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
