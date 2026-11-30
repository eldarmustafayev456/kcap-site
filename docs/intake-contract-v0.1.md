# KCAP intake API — draft v0.1 (frontend → Work)
Status: proposed, not deployed. First integration test: project_interest. No live endpoint/consent is approved.
## Transport
POST https://forms.koreacentralasia.com/intake.php, application/json; exact approved site origin, no browser credentials or API secrets. Max body proposed 32 KiB UTF-8. No file uploads. No client data in GitHub or logs. Enable new transport only after legal texts, backend and end-to-end acceptance: intake_delivery_connected=true, legal_texts_provided=true, intake_endpoint set to above, intake_privacy_version set to approved text identifier. Legacy Contact flags and endpoint independent.
## Common fields
| JSON field | Required | Format / max |
|---|---|---|
| schema_version | yes | literal "0.1" |
| request_type | yes | project_interest / showroom_offer / business_landing |
| language | yes | en / ko / ru |
| company_name | yes | trimmed string, 200 UTF-16 code units |
| company_country | yes | trimmed string, 80 |
| contact_name | yes | trimmed string, 120 |
| contact_email | yes | valid email, 254 |
| company_website | no | empty string or HTTP(S) URL, 500; no embedded credentials |
| website | must be empty | honeypot, not a company website |
| consent | yes | { "accepted": true, "version": "<approved version>" } |
| idempotency_key | yes | UUID v4, unique per logical submission |
All mandatory text must be nonblank; trim on both ends. Server validates independently of browser. Reject unknown types, invalid lengths, incompatible/unknown fields, unexpected consent versions and unsafe URLs; never fetch visitor URLs automatically. Normalize company matching separately from idempotency; do not merge companies from an unverified name alone.
## Projects: project_interest
project_id required (published project allowlist, exact ID); project_title required (localized snapshot, maximum proposed 300; server derives/verifies canonical title from ID and language; reject mismatch); message required, 2000. The same company may submit multiple independent enquiries; different companies on the same project always get distinct request records. NDA is a downstream action, not an automatic disclosure.
## Showroom: showroom_offer
offer_type required: product / technology / service. category required: health, institutional, agri_food, industry, hospitality, energy, environment, transport_logistics, digital, other (v0.1 reuses site sectors; Work to confirm taxonomy). offer_name required max 200; offer_description required max 2000; offer_url required HTTP(S) max 500; buyer_email optional valid email max 254; buyer_contact_publication_consent boolean, true only when buyer_email supplied, mandatory true if supplied. This consent applies only to approved public supplier contact, never internal contact by default. Accept creates pending moderation record; no publication or upload. No buyer-facing catalogue in this change.
## Business Landing: business_landing
service_mode required: membership / one_off. message required max 2000. No price, package or payment.
## Response and reliability
202 on first durable acceptance; 200 on replay of the exact same accepted payload:
```json
{"ok":true,"schema_version":"0.1","status":"accepted","request_id":"KCAP-R-2026-0001","idempotency_key":"550e8400-e29b-41d4-a716-446655440000"}
```
Example only, no real record. ID regex ^KCAP-R-[0-9]{4}-[0-9]{4,12}$; allocate on server, unique, stable. Return success ONLY after durable acceptance in restricted store or transactionally persisted queue, not merely SMTP acceptance, Notion API call initiation, or receipt in memory. Notion and email delivery may be retried independently with the same request ID; track their actual status. Server atomic uniqueness on key, canonical payload comparison and stored response: identical replay returns same ID, key reused with different payload returns 409, never a second record. Define retention with legal/operations; keep deduplication metadata through retry window. No storage in browser across reload in v0.1; same key reused for unchanged payload during page session; reload or editing after uncertain receipt may create a new key, warn user to contact KCAP before submitting altered data if unsure. Client disables submit while in flight and locks fields after confirmed acceptance.
Error JSON: {"ok":false,"schema_version":"0.1","code":"validation_error"}; 400 malformed, 403 origin/consent rejection, 409 conflict, 413 size, 422 validation, 429 rate limited, 503 unavailable. No PII in response. No confirmation on timeout, invalid JSON, missing ID, wrong key, or legacy queued response. Retain inputs on failure. Client timeout 15 seconds. Use appropriate server-side rate limits, CORS preflight and access controls; do not treat CORS as authentication.
## Work acceptance gates
Confirm endpoint, approved privacy notices and transfer basis, durable storage, ID/atomic retries, Notion synchronization, email, data retention and tests using synthetic data only. Preview mode performs field validation locally and states nothing sent. Existing Contact continues mailto while legacy delivery flag is off.
