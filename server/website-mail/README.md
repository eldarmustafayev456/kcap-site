# KCAP public website mail intake v1

This service receives the four published website form types and stores them before a mail worker notifies `project@koreacentralasia.com`. It is separate from the synthetic Notion pilot. There are no visitor auto-replies or arbitrary recipients.

## Deployment

- PHP 8.4 with PDO SQLite and local `mail()` / Exim.
- Put `core.php`, `http.php`, `worker.php` and `config.json` in an owner-only directory outside every web root. Directory mode 0700; files 0600. Generate a random private `rate_key` of at least 32 characters on the server. Never commit the live configuration or database.
- The public `website-enquiry.php` wrapper only requires the private `http.php`. Scope PHP 8.4 to that file without changing the other sites or handlers.
- Begin with `enabled=true`, `test_only=true` and explicit test IPs. Use `config.example.json` as a template, with project IDs and translated titles matching the released pages.
- Schedule `worker.php` once per minute with the PHP 8.4 CLI. Preserve all existing cron entries. The worker uses a nonblocking lock and writes `worker-status.json` in the private directory.
- After tests, set `test_only=false` and publish the static `website/` source through the existing GitHub Pages workflow. Only the HTTPS production origins are allowed by CORS. CORS is not authentication; validation, fixed recipients, honeypot and server-side limits also apply.

## Contract and recovery

The frontend sends JSON schema `0.1`, a UUIDv4 `idempotency_key`, the explicit consent version, language and fields for `project_interest`, `showroom_offer`, `business_landing` or `contact`. The backend rejects unknown fields. HTTP 202 means the request is durably stored; a replay with the same key and data returns 200 with the same reference. A changed payload with an existing key returns 409.

The browser retains only a payload hash and retry key for up to 24 hours in session storage; it does not store the enquiry text. An accepted form is disabled, and an error retains the inputs. Five new requests per IP per ten minutes, thirty per day and five hundred globally per day are accepted. Idempotent retries do not use those allowances.

`submitted` records mean the local mail transport accepted the message. This is not proof of mailbox delivery. Transport refusal is retried after five minutes, up to five attempts. Interrupted or uncertain sends become `review` and require a coordinator to inspect the mailbox before any resend. Do not reset them blindly; a lost transport acknowledgement cannot guarantee exactly-once email delivery.

Check the private worker heartbeat and counts of `pending` / `review` records. Keep the private SQLite database in account backups. Back up a live SQLite database with its backup API, rather than copying an open file. Recovery and data-retention policy need an operational owner.

## Tests and rollback

Run `test.php` with PHP 8.4 from the private directory. It uses a temporary database and fake mail transport, so it sends no mail. The static release is checked by the repository's `verify.py`.

End-to-end testing uses clearly labelled synthetic data, a reserved example.com contact address and only the KCAP work mailbox. Verify both the browser reference and the actual Roundcube message, not only a successful HTTP response.

To pause intake set `enabled=false` in the private configuration. Stored requests remain intact. Restore the previous static release through GitHub if necessary. Remove only this worker's marked cron entry when retiring it; do not replace the entire crontab. Keep intake disabled while restoring a database and reconcile already-sent references before restarting the worker.
