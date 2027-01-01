# Release verification

This is a local integration build prepared for staging. It has no hosted deployment, real provider credentials, default administrator, real service records or preloaded accounts. The database has 34 application tables. The OpenAPI document describes 63 operations across 57 paths.

| Check | Observed result |
| --- | --- |
| Database | Alembic upgrade and catalogue bootstrap passed on PostgreSQL 16.2. Schema comparison found no pending operations. |
| API integration | 10 pytest tests passed. They cover positive and denied workflows, rejection and redispatch, report generation, storage contracts and the notification worker. |
| Web journeys | 3 Playwright tests passed in Chromium with the production server, FastAPI and PostgreSQL. They cover a mobile-sized customer flow, the complete three-role repair through a PDF download, and tablet-sized public pages and contact submission. |
| Source checks | TypeScript, ESLint, Ruff and Python dependency checks passed. |
| Production compilation | A fresh extraction, local setup, npm ci from the lockfile, Next.js production build and npm start succeeded. The build generated 19 static pages and the dynamic workspace. |
| Packaging | The distribution excludes real environment files, private uploads, database contents, browser traces, dependencies and build caches. |
| External systems | Live Razorpay, AI, speech, SMTP, SMS, WhatsApp and cloud storage were not exercised. Tests used controlled responses for selected provider paths. |
| Containers and hosting | The Compose file was parsed and the services were run directly. Docker and cloud deployments were not tested. |

Tests ran with Python 3.12, Node 24 and Chromium 158. The Python test client emitted a deprecation warning for its HTTP transport. npm reported the installed ESLint 9 line as deprecated. Plan tooling upgrades before long-term maintenance. The browser tests use non-sensitive local artwork, artificial accounts and ordinary browser viewport emulation.

## First-market decisions

Prices are integer paise and shown in INR. PIN codes determine matching. The default commission is configurable and starts at 10%. The customer can cancel or reschedule before departure. Later disputes go to administrators. Customer confirmation is separate from technician completion. Payouts are records of external transfers. Deleting an appliance preserves its history in the archive. Confirm these policies with the operator before launch.
