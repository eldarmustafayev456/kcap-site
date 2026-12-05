# KCAP communication journal and Notion synchronization

This private background service reads the existing website intake and the project mailbox's INBOX and Sent Maildir. It writes a separate SQLite journal before projecting events into the existing Companies and Requests data sources. It neither creates Notion databases nor sends Telegram notifications, creates Excel files or schedules management summaries.

## Data and identity

- One Requests card per exact Request ID; linked Company records use a separate identity key. Similar company names alone never establish an identity. A contact email may represent more than one company; matching an existing company requires its name and compatible country plus the same email or exact domain. Uncertain matches require review.
- The five canonical event types are New Request, Automatic Confirmation Sent, Outgoing Client Communication, Incoming Client Communication and Status Changed. Every canonical event has an immutable UUID, UTC date, Request ID, type, direction and unique source key.
- Events are append-only. Mutable delivery/projection bookkeeping lives in other tables.
- The four operational statuses are New, In Progress, Awaiting Response and Closed. Only creating a new request initializes New. Later status changes are observed from explicit Notion property edits and journalled; mail does not set a commercial status, owner, due date or next action.
- Message-ID plus canonical content fingerprint prevents repeat registration across mailbox locations. Reusing an ID with changed content requires review. A missing Message-ID uses a canonical content/date hash.
- Only unambiguous subject Request IDs or known In-Reply-To/References establish a request link. Incoming authors and outgoing recipients must match the request contact. Missing/unknown/multiple IDs and mismatched identities enter the independent review buffer; no guessed request card or canonical business event is created. After coordinator resolution, use the owner-only resolve command below to materialize the linked events.
- Unassigned raw mail and ordinary reply bookkeeping are retained in technical intake/outbox tables. They are not falsely represented as request events with an invented Request ID.

Original MIME and attachments are stored as SHA-256 objects outside all web roots. Notion event toggles contain metadata, readable text, an original-message text file, attachments and a login-dependent Roundcube link. Copying or moving a message does not create another business event. Large files beyond the configured Notion upload limit remain private on aHost, leave readable file metadata in the same event and mark the card Review without blocking following mail; the service does not publish a download endpoint.

## Deployment and cutover

Use Python 3.9+ and its standard library. Put these files in an owner-only directory outside web roots, with directories 0700 and files 0600. Live configuration references the existing restricted Notion token file; never copy a token into source, chat or logs. TLS certificate verification remains enabled.

1. Back up the current intake database, existing mail code, cron and native autoresponder settings.
2. Configure the two existing data source IDs, state directory, intake database and Maildir. Set the new-request sequence floor and explicitly list synthetic historical requests to import. Unrelated historical mail is skipped. Seed the three existing legacy test cards from a private seed file, retaining their Notion IDs and old status values.
3. Run the unit tests; run one ingest-only cycle, then the Notion projection. Verify identities, histories and attachment access.
4. Deploy mime-archive.php before the updated website acknowledgements.php, while holding the existing acknowledgement dispatch lock. Branded rendering and delivery routing are retained. This archives the prepared acknowledgement MIME before mail transport accepts it. Older acknowledgements retain honest transport evidence; their original MIME is not reconstructed.
5. The existing synthetic pilot also uses the Requests status property. Back up its private core.php and replace its default Новая with New so the four-status migration does not break that pilot.
6. Replace the ordinary-mail vacation responder with the journal-managed ordinary reply queue. Preserve the approved three-language text and 24-hour repeat interval. Pause the native responder first; use the native configuration file's actual modification time as ordinary_ack_from, and enable the replacement. The service backfills that cutover window. The existing website confirmation worker continues separately.
7. Add one marked once-per-minute cron line for worker.py, preserving existing jobs. Ordinary receipt dispatch precedes Notion API work. Keep the independent state and objects in account backups.

The background process uses a nonblocking lock. A failed request projection is held for review independently while other requests continue. Notion writes are bounded and rate-limited. Lost create/append responses are reconciled by exact entity IDs or Event ID markers before retry; an uncertain operation that cannot be found is held for review instead of blindly recreated. Refused mail submissions retry, while uncertain/interrupted submissions require review before any resend.

## Run and review

Run worker.py with the private config.json. The private worker-status.json contains event/pending/review counts and the last check time, with fixed error codes and no credentials or mail bodies. Failures do not erase the ledger.

For coordinator-approved mail association:

    python3 worker.py --resolve-message '<actual-message-id>' --request-id 'KCAP-R-YYYY-NNNNNNN'

This operates only on the account owner's private state; there is no public administration API. Keep an owner for reviewing unresolved mail, uncertain transport and Notion errors. The coordinator must explicitly decide ambiguous associations rather than linking by sender/company similarity.

To pause this service, set enabled=false. To pause only ordinary receipt sending, set ordinary_ack_enabled=false. Keep ingestion and projection enabled as needed. Before re-enabling the native responder, disable journal-managed ordinary replies to prevent overlap. The native responder was stopped reversibly by an explicit end date; do not leave both responders active. Restoring a journal backup requires reconciling already-projected Event IDs and already-submitted Message-IDs; do not resend from an old snapshot blindly.

The event schema is ready for future consumers using recorded_at plus event_id as a cursor. No Telegram bot, spreadsheet generator or three-day email summary is implemented here.

## Verification

Run:

    python3 -m unittest discover -s . -p 'test_*.py' -v

Tests use isolated SQLite databases, fake SMTP and a fake Notion service. Live validation must separately demonstrate a synthetic website request, actual incoming/outgoing mail, a readable attachment in the same card, explicit status edits without mail-driven changes, repeated scans without duplicates, and recovery from an acknowledged-but-lost Notion response.
