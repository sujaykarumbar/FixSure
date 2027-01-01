# FixSure

> Reliable Repairs. Verified Professionals. Complete Transparency.

FixSure connects appliance owners, technicians and administrators. The first market uses Indian PIN codes, INR and local appointment times. The UI uses Next.js App Router, TypeScript, Tailwind, shadcn-style source components, Lucide, React Hook Form, Zod, TanStack Query and Recharts. A FastAPI service owns the PostgreSQL ledger and all authorisation decisions.

## Deploy with Render and Vercel

The Render Blueprint provisions the Docker API and a private PostgreSQL database in Singapore. It generates a signing secret, runs Alembic and seeds the catalogue. The free database expires after 30 days. Back up data and move to a durable plan before using the app for real customer records.

[Open the Render Blueprint](https://render.com/deploy?repo=https://github.com/sujaykarumbar/FixSure)

Set FRONTEND_URL on Render to your exact Vercel origin. Set BACKEND_URL on Vercel to the assigned HTTPS API origin and rebuild the frontend. Without that variable, Vercel shows a read-only catalogue. The Blueprint sets POSTGRES_FILES=true so uploads survive web service restarts. It does not provision external email, SMS, payment or AI credentials. See docs/deployment.md for release checks and operating limits.

## First administrator and booking delivery

On Render, the service owner can copy FIRST_ADMIN_TOKEN from the API service's Environment page into the frontend's /setup page over HTTPS. Use a separate unused administrator email and a strong password of at least 14 characters. Keep the code private. Only the first administrator can be set up this way. Existing accounts are never promoted.

In Users & verification, review the technician's documents, identity, appliance categories and service PIN codes before approving. A customer and a technician can sign in with different emails in separate tabs. Each tab keeps its own session selector. Opening a new tab directly may require signing in again.

A technician receives a job when active, approved and covering both the appliance category and the six-digit PIN. A future request with no invitation history is automatically checked again when a technician is approved. Check My jobs and Notifications. If the appointment has passed, the customer can reschedule. If an earlier invitation was declined, the customer can choose Find more technicians. Invitations stay private to the relevant accounts.

## Notifications and support

The bell displays the unread count and opens the notification history. A live alert links to the latest update. Select Enable browser notifications and grant permission on each device to receive background alerts when available. The same account can also review past notices after reconnecting.

Technicians can contact the administrators from Verification. Signed-in customers can use Contact support. Administrators can reply in Support inbox and review pending applications in Users & verification. During a confirmed, active visit the participants can call each other or use booking messages.

## Run locally

From the extracted FixSure folder, use Python 3.12 and Docker Compose v2. The setup command creates random local secrets once. It refuses to overwrite configuration.

```sh
python setup.py
docker compose up -d --build
docker compose ps
docker compose exec backend python -m app.bootstrap --admin admin@example.com
```

Replace the admin email with your address. Enter a new password twice at the interactive prompt. No default passwords or sample accounts ship with the code.

Open [FixSure](http://localhost:3000) using the exact host shown. The [health endpoint](http://localhost:8000/api/health) reports database reachability and provider configuration. [Interactive API reference](http://localhost:8000/docs) is on the backend. Shut down with `docker compose down`. Retain the volumes to keep the database and development uploads.

## Try a full repair

1. Register a technician. In Verification, enter service PIN codes and categories, then attach a profile photo and identity document. Use non-sensitive test files while evaluating locally.
2. In a separate browser profile, log in as the administrator. Open Users & verification, review the documents and approve with a reason.
3. Use a third profile to register a customer. Add an appliance in the same category and book an appointment in the same PIN code. Select the technician or allow automatic invitations.
4. Open My jobs as the technician. Accept the invitation and submit a quote. Approve it and confirm the booking as the customer.
5. The technician chooses On my way, then Start repair, then records work, parts, photos and warranty. The approved charges are fixed. The customer can confirm, review, dispute and download PDFs from the booking. The appliance passport includes completed repairs.
6. Without provider keys, the invoice remains due. Use the notification inbox for local updates. Public support messages go to the admin support inbox.

## Project map

| Path | Purpose |
| --- | --- |
| frontend/app, components, features | Public pages, authentication, account workspace, forms and reporting |
| frontend/services, hooks, lib, types | HTTP client, query hooks, formatting, typed data |
| frontend/public, tests | Local WebP images and Playwright journeys |
| backend/app/api, core, schemas | Routes, authentication, configuration, database sessions, input validation |
| backend/app/models, migrations | SQLAlchemy mappings and Alembic revisions |
| backend/app/services, ai | Matching, private file storage, PDF generation, notification worker, optional AI |
| backend/tests | Integration suite using a separate PostgreSQL database |
| docs | Setup, architecture, schema, API contract, deployment, verification and limitations |

## Guides

- [Installation and environment](docs/installation.md)
- [Architecture and workflow](docs/architecture.md)
- [Database catalogue](docs/schema.md)
- [API usage](docs/api.md) and [OpenAPI contract](docs/openapi.json)
- [Testing](docs/testing.md)
- [Release verification](docs/results.md)
- [Deployment and release checklist](docs/deployment.md)

## Release status

This repository includes deployment configuration. Credentials and uploaded records stay outside Git. Read the testing and deployment guides before processing real identities, money or service records.
