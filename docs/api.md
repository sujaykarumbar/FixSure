# API guide

Open /docs on the API server and use /openapi.json or the bundled openapi.json for operation names, inputs, enums and parameters. The frontend proxies only /api. The backend URL defaults to http://127.0.0.1:8000.

Access tokens are sent in the Authorization header using the Bearer scheme. Registration and login return an access_token and set the refresh cookie. Keep the cookie in the same browser context and POST /api/auth/refresh to rotate it. Password and verification links carry their token in the fragment. The frontend sends it in a POST body.

| Area | Routes relative to /api |
| --- | --- |
| Public | GET /health, GET /categories, POST /contact |
| Owner setup | POST /auth/first-admin with the dedicated setup token, new email and password. Disabled without FIRST_ADMIN_TOKEN or after administrator setup |
| Accounts | POST /auth/register, /login, /logout, /forgot, /reset, /verify, /resend, /refresh under /auth. GET and PUT /me |
| Catalogue | GET /technicians?pin=&category=, PUT /technicians/application |
| Appliances | GET and POST /appliances, PUT and DELETE /appliances/{id}, GET /appliances/{id}/passport |
| Uploads | POST /files/{purpose} with multipart field file. GET /files/{id} |
| Requests | POST /requests. GET, PUT and DELETE /requests/{bookingId}. Use the returned booking id throughout |
| Work | GET /bookings, GET /bookings/{id}. Append /match, /accept, /decline, /reschedule, /cancel or /messages to POST an action |
| Approval | POST /bookings/{id}/quotes. POST /bookings/{id}/quotes/{quoteId}/approve or /reject |
| Completion | POST /bookings/{id}/progress/on_the_way, /progress/in_progress, /complete and /confirm under the same booking |
| Records | GET /bookings/{id}/pdf/report or /pdf/invoice. POST /review, /report-review and /complaints under that booking |
| Finance | GET /payments. POST /bookings/{id}/checkout or /sync-payment. POST /admin/payouts/{paymentId} to record a completed transfer |
| Activity | GET /dashboard and /notifications. POST /notifications/read |
| Administration | GET /admin/users, PUT /admin/users/{id}, PUT /admin/verify/{userId}, GET /admin/list/{section}, GET /admin/activity/{userId}, POST or PUT categories, resolve complaints and moderate reviews |
| Assistance | POST /ai/ask for classify, draft, summary or support. POST /ai/transcribe for WebM audio. POST /ai/activity/{userId} for an administrator review of aggregate counts |

List endpoints with pagination accept limit and offset. Filter bookings by status and users by role, status or search. Use ISO 8601 with a time zone for appointment, YYYY-MM-DD for warranty dates, and integer paise for all monetary JSON fields. Browser forms accept rupees. Mutations return 200 or 201. Expected errors use a detail field. Handle 401 by refreshing once, 403 for forbidden actions, 409 for stale state, 413/415 for rejected uploads, 422 for invalid fields, 429 for rate limits, and 502/503 for provider or configuration errors.

## Example quotation body

```json
{
  "inspection": 15000,
  "labour": 35000,
  "additional": 0,
  "explanation": "",
  "minutes": 60,
  "items": [{ "name": "Inlet filter", "quantity": 1, "price": 12500 }]
}
```

The server computes 62500 paise. Completion must reference every approved item by its item_id and supply brand and identifier where available. No quotation total or payment-success boolean is accepted from the client.

The web client requests a separate session with the X-FixSure-Session header set to new at signup, login or owner setup. It stores the returned session_scope selector in sessionStorage and sends it in that header on refresh and logout. The selector cannot authenticate by itself. The rotating secret stays in the corresponding HttpOnly cookie. Clients that omit this header keep the original single-session API.

## Alerts and support

A signed-in client calls GET /api/notifications/live, then repeats with the returned cursor in the after parameter. The service waits for that account's next committed update or a 15 second heartbeat. Each response includes latest, unread and cursor. The full history remains in GET /api/notifications. POST /api/notifications/read marks the inbox read.

GET /api/notifications/device returns the current session's subscription status and the VAPID public key. PUT registers an opt-in browser endpoint, public_key and auth_secret. DELETE disables it for this session. Refresh credentials remain in HttpOnly cookies. The notification worker suppresses deliveries for revoked sessions and removes stale subscriptions.

Use GET and POST /api/support for a private support history and new questions. Admins use GET /api/admin/list/contact and POST /api/admin/contact/{id}/reply. Both message bodies use the body field. Anonymous contact requests are kept separate from signed-in tickets.
