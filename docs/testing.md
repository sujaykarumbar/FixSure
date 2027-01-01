# Verification guide

## Safety and isolation

Use throwaway PostgreSQL databases with test data, a local file directory and disposable accounts. The API suite **drops and recreates application tables** in the database named by TEST_DATABASE_URL before every test. The name must end in _test. Never point either suite at live infrastructure. Never put real identity documents or card information in tests.

## Backend

Run from the backend folder with the virtual environment activated. If using the local Compose database, create the test database from the project root first.

```sh
docker compose exec db createdb -U fixsure fixsure_test
```

For a separately managed PostgreSQL instance create fixsure_test with an isolated owner instead. Set TEST_DATABASE_URL explicitly, or derive it from the local backend/.env when using setup.py and the database container.

```sh
python -m pip install -r requirements-dev.txt
export TEST_DATABASE_URL="$(python -c 'from dotenv import dotenv_values; print(dotenv_values(".env")["DATABASE_URL"].rsplit("/", 1)[0]+"/fixsure_test")')"
python -m pytest -q
ruff check app tests
python -m pip check
```

Run migration checks on an empty disposable application database, separate from the suite's drop-and-recreate database.

```sh
alembic upgrade head
python -m app.bootstrap
alembic check
python -m app.utils.contracts
```

## Browser checks

From frontend with a separate local API and web server connected to disposable data, run the following. Start the API with the origin that matches the browser. The frontend server can use `npm run dev` for development, or `npm start` after a production build. Install Chromium once or set CHROME_BIN to the local binary. Provision a test admin using the bootstrap command before the full role test.

```sh
npm ci
npm run typecheck
npm run lint
npm run build
npx playwright install chromium
npm start
```

In a separate Bash shell in frontend, set the admin's email and supply the password without storing it in shell history.

```sh
export FRONTEND_URL=http://localhost:3000
export E2E_ADMIN_EMAIL=admin@example.com
read -rs -p "Test administrator password " E2E_ADMIN_PASSWORD
export E2E_ADMIN_PASSWORD
npm test
unset E2E_ADMIN_PASSWORD
```

The second browser test skips when either administrator variable is missing. Test accounts and bookings remain in the disposable application database. The test uses local catalogue artwork as a non-sensitive upload fixture.

## Coverage and limits

| Check | Scope |
| --- | --- |
| Authentication | Account creation, sign-in, email verification, recovery, refresh rotation, revoked access, unauthorised registration and origin rejection |
| Marketplace | Competing technicians, invitation privacy, quotation totals, blocked duplicate and out-of-order transitions, repair records, confirmation, PDFs, reviews, disputes and account suspension |
| Appliance lifecycle | Category setup, edit, reschedule, cancellation, archival and retained passport |
| AI and abuse controls | Restricted booking and photo access, text masking, local activity thresholds, rate limits, validation and human review |
| Finance | Credential-free refusal, mocked capture and reconciliation, commission, payout references and role-specific earnings |
| Documents | Rejection, reapplication, admin document access, suspending a technician and inbox read state |
| PDF scripts | Generation and embedded fonts for Hindi and Kannada |
| Chromium | Phone-sized booking and cancellation, three separate role contexts through a report download, tablet public pages and support submission |

Controlled tests replace external provider responses inside test functions only. No live AI model quality, voice recognition accuracy, S3 connectivity, payment settlement or external message delivery is established. Testing does not substitute for a penetration test, accessibility audit, tax review, deployment rehearsal or real-device coverage.
