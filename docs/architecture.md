# System design

Next.js serves a public catalogue, authentication pages and one workspace with role-specific navigation. TanStack Query caches reads in browser memory and invalidates after successful changes. A hard navigation at login or logout clears that cache. The browser uses the same origin for /api and pages. A Next rewrite forwards the request to FastAPI. The API is the only business-data writer.

## Data ownership and lifecycle

- A customer owns appliances and service requests. Deletion archives an appliance after all active jobs are closed. A service request snapshots its category, brand and model. A passport uses actual completed repair records for that appliance.
- A technician applies with an identity document, photo, categories and PIN coverage. Administrators can ask for more evidence, reject, approve or suspend. Changing a technician's name or phone resets verification for review. Approval is manual. It does not independently authenticate government documents.
- Matching considers approved, active technicians with the correct category and six-digit PIN. The default invitation group contains up to ten. Customers can select specific providers or request more invitations. An unmatched request stays open. There is no real-time location tracking or guarantee of availability.
- An invitee can examine the appliance snapshot, request attachments, symptoms, appointment and PIN. Only after the customer chooses a quote is the exact address disclosed to the assigned technician. Other technicians cannot inspect competing quotations. Booking messages belong to the customer, selected technician and investigating administrators.
- A booking row is locked for transitions. Status history, costs, outbox entries and audit events commit in the same database transaction. Blob uploads and remote checkout calls have separate failure boundaries and require operational reconciliation.

## Booking workflow

| Stage | Actor and outcome |
| --- | --- |
| Pending, request received | A customer submits a future appointment. A request is editable before responses. |
| Technician assigned | The platform creates invitations. Each recipient can accept or decline with a reason. |
| Accepted, quotation submitted, awaiting customer approval | The server sums inspection, labour, item quantities and additional costs. A technician can submit one quote per request. |
| Confirmed | Customer approval also confirms the booking. The server closes competing invitations. A customer can reschedule or cancel until departure. No advance inspection fee is collected. |
| On the way, in progress | Only the approved technician can advance the job in sequence. |
| Completed | A technician supplies the diagnosis, work, approved parts, two photo references and warranty terms. The system timestamps the repair, creates an invoice and marks the payment due. Customer confirmation is recorded separately. |
| Disputed | A complaint pauses progress. An administrator records a resolution and restores the previous state. Refunds and cancellation are separate decisions. |
| Cancelled | Closed. Administrators can cancel an active, undisputed job with an audit reason. |

## Integrations and trust boundaries

Argon2id hashes protect passwords. The access JWT lasts ten minutes, uses a fixed signing algorithm and is checked against the server session and current account. A random, rotating refresh token is held in an HttpOnly SameSite Strict cookie scoped to /api/auth. Production adds Secure. The database retains digests and a 14-day absolute session lifetime. Reset and verification challenges expire after 30 minutes. A successful password reset or suspension revokes sessions. Multiple tabs refreshing simultaneously may require a new login.

The storage service assigns UUID object names, enforces purpose and ownership and serves private downloads through the API. Photos are decoded and re-encoded. PDFs and MP4s have basic file signature checks. There is no antivirus or document authenticity service. Apply scanning and retention controls before real document intake.

The AI adapter sends bounded text, masks common email and number patterns and includes only the selected booking's status and submitted diagnosis/work when relevant. A classification may include one request photo. Review all text, media and voice data for personal information. The assistant has no database write tools. Suggestions remain drafts. The user submits a regular request separately. A report summary never modifies the signed-in technician's record or invoice.

The notifications table doubles as a transactional outbox. A worker uses row locks and SKIP LOCKED. Provider acceptance is recorded separately from inbox visibility. Unconfigured channels stay unconfigured. A failed delivery needs operator investigation. Delivery receipts, automatic retries and dead-letter routing remain operational work.

The payment adapter issues a Razorpay hosted payment link only after completion. Customer or administrator refresh triggers server reconciliation of link identity, INR amount and capture. Captured amounts less refunds determine commission and net earnings. Merchant-initiated refunds are read on refresh. A recorded payout is an operator-entered reference for a transfer already made externally. No action transfers money to a technician.
