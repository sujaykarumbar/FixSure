# Installation and environment

## Local application processes

Use Node 24, npm, Python 3.12 and PostgreSQL 16. The commands below assume a POSIX shell with the project root as the starting folder. On Windows, activate Python with `.venv\Scripts\Activate.ps1`. Use `py -3.12` where appropriate.

```sh
python3.12 setup.py
docker compose up -d db
python3.12 -m venv .venv
. .venv/bin/activate
cd backend
python -m pip install -r requirements-dev.txt
alembic upgrade head
python -m app.bootstrap
python -m app.bootstrap --admin admin@example.com
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --timeout-keep-alive 75
```

If PostgreSQL already runs locally, skip the database container. As a PostgreSQL administrator run `createuser --pwprompt fixsure` and `createdb --owner=fixsure fixsure`. Set the matching SQLAlchemy DSN in the backend environment. Percent-encode special characters in the password. Bootstrap only adds missing catalogue positions. Creating an administrator is an interactive operator action and cannot promote an existing address.

In another terminal from the project root, run the notification worker when external messaging is enabled.

```sh
. .venv/bin/activate
cd backend
python -m app.services.notifications
```

In a third terminal start the web app.

```sh
cd frontend
npm ci
npm run dev
```

Visit http://localhost:3000. Changing the web host or port requires a matching FRONTEND_URL. The API proxy reads BACKEND_URL at build time. Rebuild after changing it. Do not mix localhost and 127.0.0.1 for browser URLs.

## Environment reference

For manual setup, copy the example files into root .env, backend/.env and frontend/.env.local. Never commit those private files. Generate separate secrets with `python -c "import secrets; print(secrets.token_hex(48))"`. In Compose, the root POSTGRES_PASSWORD is interpolated into a URL, so use a hex password. Compose overrides the application's database host to db.

| Location | Keys | Purpose |
| --- | --- | --- |
| Root | POSTGRES_PASSWORD | Local Compose PostgreSQL password |
| Frontend | BACKEND_URL | FastAPI origin without trailing slash, no /api suffix |
| Backend | DATABASE_URL, JWT_SECRET | postgresql+psycopg://user:password@host:5432/database and a random secret of at least 32 characters |
| Backend | ENVIRONMENT, FRONTEND_URL | development locally. Use production and the exact HTTPS origin for deployment |
| Backend | POSTGRES_FILES | Set true to store private attachments transactionally in PostgreSQL. Monitor database capacity. |
| Backend | FILE_ROOT | Development private directory, relative to the backend process or absolute |
| Backend | S3_BUCKET, S3_REGION, S3_ENDPOINT | Private bucket, region and optional compatible HTTPS endpoint. Supply AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY as process variables or use a workload role |
| Backend | SMTP_HOST, SMTP_PORT, SMTP_FROM, SMTP_USER, SMTP_PASSWORD | STARTTLS email, default port 587. Required for verification and reset links |
| Backend | TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM | SMS sender or whatsapp:+... for WhatsApp. Configure approved messaging and recipient consent before enabling |
| Backend | AI_BASE, AI_KEY, AI_MODEL, SPEECH_MODEL | Compatible API root including version suffix, secret, chat model supporting images, transcription model. Use a trusted HTTPS provider |
| Backend | RAZORPAY_KEY, RAZORPAY_SECRET | Server-side payment link credentials. Start with a test merchant |
| Backend | COMMISSION_BPS | Local default 1000 basis points, 10% of captured value after refunds. Set the agreed rate before use |

A missing optional service leaves its actions unavailable. The health flags indicate configuration only. Sending verification and reset email happens in the request. Booking updates use the database outbox and the separate worker. The S3 client obtains credentials from the process or AWS credential chain, not Python settings. For local Compose with cloud storage, explicitly pass AWS variables into the container through backend/.env. Keep the bucket private.
