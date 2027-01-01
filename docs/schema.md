# PostgreSQL catalogue

All tables have a UUID primary key and timezone-aware created_at and updated_at columns. The application sets timestamps in UTC. Financial amounts use integer paise. See the Alembic revision for named indexes, foreign keys, check constraints and compound uniqueness.

## contact_requests

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| name | VARCHAR | no |  |
| email | VARCHAR | no |  |
| body | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## service_categories

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| name | VARCHAR | no |  |
| description | VARCHAR | no |  |
| active | BOOLEAN | no |  |
| position | INTEGER | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## users

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| email | VARCHAR | no |  |
| name | VARCHAR | no |  |
| phone | VARCHAR | no |  |
| password_hash | VARCHAR | no |  |
| role | VARCHAR | no |  |
| active | BOOLEAN | no |  |
| verified | BOOLEAN | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## audit_logs

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| actor_id | CHAR(32) | yes | users.id |
| action | VARCHAR | no |  |
| record | VARCHAR | no |  |
| details | JSON | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## challenges

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| digest | VARCHAR | yes |  |
| purpose | VARCHAR | no |  |
| expires | DATETIME | yes |  |
| used | BOOLEAN | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## customer_profiles

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| address | VARCHAR | no |  |
| pin | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## files

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| owner_id | CHAR(32) | no | users.id |
| mime | VARCHAR | no |  |
| purpose | VARCHAR | no |  |
| size | INTEGER | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## sessions

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| digest | VARCHAR | no |  |
| expires | DATETIME | yes |  |
| revoked | BOOLEAN | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## technician_areas

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| pin | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## technician_categories

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| category_id | CHAR(32) | no | service_categories.id |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## appliances

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| customer_id | CHAR(32) | no | users.id |
| category_id | CHAR(32) | no | service_categories.id |
| brand | VARCHAR | no |  |
| model | VARCHAR | no |  |
| serial | VARCHAR | no |  |
| purchased | DATE | yes |  |
| warranty | DATE | yes |  |
| photo_id | CHAR(32) | yes | files.id |
| archived | BOOLEAN | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## file_payloads

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| id | CHAR(32) | no | files.id |
| payload | BLOB | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## technician_documents

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| file_id | CHAR(32) | no | files.id |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## technician_profiles

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| address | VARCHAR | no |  |
| skills | VARCHAR | no |  |
| experience | INTEGER | no |  |
| business | VARCHAR | no |  |
| photo_id | CHAR(32) | yes | files.id |
| status | VARCHAR | no |  |
| reason | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## service_requests

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| appliance_id | CHAR(32) | no | appliances.id |
| customer_id | CHAR(32) | no | users.id |
| problem | VARCHAR | no |  |
| address | VARCHAR | no |  |
| pin | VARCHAR | no |  |
| appointment | DATETIME | yes |  |
| urgency | VARCHAR | no |  |
| snapshot | JSON | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## bookings

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| request_id | CHAR(32) | no | service_requests.id |
| technician_id | CHAR(32) | yes | users.id |
| status | VARCHAR | no |  |
| customer_confirmed | DATETIME | yes |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## request_media

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| request_id | CHAR(32) | no | service_requests.id |
| file_id | CHAR(32) | no | files.id |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## booking_status_history

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| actor_id | CHAR(32) | no | users.id |
| status | VARCHAR | no |  |
| note | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## complaints

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| user_id | CHAR(32) | no | users.id |
| body | VARCHAR | no |  |
| evidence_id | CHAR(32) | yes | files.id |
| resolution | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## job_invitations

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| technician_id | CHAR(32) | no | users.id |
| status | VARCHAR | no |  |
| reason | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## messages

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| sender_id | CHAR(32) | no | users.id |
| body | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## notifications

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| user_id | CHAR(32) | no | users.id |
| booking_id | CHAR(32) | yes | bookings.id |
| body | VARCHAR | no |  |
| seen | BOOLEAN | no |  |
| email_state | VARCHAR | no |  |
| mobile_state | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## payments

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| amount | INTEGER | no |  |
| reference | VARCHAR | yes |  |
| transaction | VARCHAR | yes |  |
| checkout | VARCHAR | no |  |
| status | VARCHAR | no |  |
| refunded | INTEGER | no |  |
| paid_at | DATETIME | yes |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## quotations

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| technician_id | CHAR(32) | no | users.id |
| inspection | INTEGER | no |  |
| labour | INTEGER | no |  |
| additional | INTEGER | no |  |
| explanation | VARCHAR | no |  |
| total | INTEGER | no |  |
| minutes | INTEGER | no |  |
| status | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## repair_records

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| technician_id | CHAR(32) | no | users.id |
| diagnosis | VARCHAR | no |  |
| work | VARCHAR | no |  |
| labour | INTEGER | no |  |
| additional | INTEGER | no |  |
| finished | DATETIME | yes |  |
| technician_name | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## reviews

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| technician_id | CHAR(32) | no | users.id |
| rating | INTEGER | no |  |
| body | VARCHAR | no |  |
| evidence_id | CHAR(32) | yes | files.id |
| reported | VARCHAR | no |  |
| removed | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## disputes

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| complaint_id | CHAR(32) | no | complaints.id |
| prior_status | VARCHAR | no |  |
| resolved_by | CHAR(32) | yes | users.id |
| resolved_at | DATETIME | yes |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## invoices

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| booking_id | CHAR(32) | no | bookings.id |
| quote_id | CHAR(32) | no | quotations.id |
| amount | INTEGER | no |  |
| currency | VARCHAR | no |  |
| file_id | CHAR(32) | yes | files.id |
| report_id | CHAR(32) | yes | files.id |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## platform_commissions

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| payment_id | CHAR(32) | no | payments.id |
| amount | INTEGER | no |  |
| bps | INTEGER | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## quotation_items

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| quote_id | CHAR(32) | no | quotations.id |
| name | VARCHAR | no |  |
| quantity | INTEGER | no |  |
| price | INTEGER | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## refunds

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| payment_id | CHAR(32) | no | payments.id |
| reference | VARCHAR | no |  |
| amount | INTEGER | no |  |
| status | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## repair_parts

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| repair_id | CHAR(32) | no | repair_records.id |
| name | VARCHAR | no |  |
| quantity | INTEGER | no |  |
| brand | VARCHAR | no |  |
| identifier | VARCHAR | no |  |
| price | INTEGER | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## repair_photos

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| repair_id | CHAR(32) | no | repair_records.id |
| file_id | CHAR(32) | no | files.id |
| stage | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## repair_warranties

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| repair_id | CHAR(32) | no | repair_records.id |
| terms | VARCHAR | no |  |
| until | DATE | yes |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |

## technician_payouts

| Column | Type | Nullable | References |
| --- | --- | --- | --- |
| payment_id | CHAR(32) | no | payments.id |
| technician_id | CHAR(32) | no | users.id |
| amount | INTEGER | no |  |
| reference | VARCHAR | no |  |
| id | CHAR(32) | no |  |
| created_at | DATETIME | no |  |
| updated_at | DATETIME | no |  |
