# KCAP public website mail intake v1

This service receives the four published website form types and stores them before a mail worker notifies `project@koreacentralasia.com`. The same minute worker sends the visitor a receipt confirmation in the form's language. It is separate from the synthetic Notion pilot. Confirmations contain the reference number and a fixed acknowledgement; they do not repeat the submitted enquiry or include attachments.

## Deployment

- PHP 8.4 with PDO SQLite and local `mail()` / Exim.
- Put `core.php`, `http.php`, `worker.php` and `config.json` in an owner-only directory outside every web root. Directory mode 0700; files 0600. Generate a random private `rate_key` of at least 32 characters on the server. Never commit the live configuration or database.
- The public `website-enquiry.php` wrapper only requires the private `http.php`. Scope PHP 8.4 to that file without changing the other sites or handlers.
- Begin with `enabled=true`, `test_only=true` and explicit test IPs. Use `config.example.json` as a template, with project IDs and translated titles matching the released pages.
- Schedule `worker.php` once per minute with the PHP 8.4 CLI. Preserve all existing cron entries. The worker uses a nonblocking lock and writes `worker-status.json` in the private directory.
- After tests, set `test_only=false` and publish the static `website/` source through the existing GitHub Pages workflow. Only the HTTPS production origins are allowed by CORS. CORS is not authentication; validation, fixed notification recipients, honeypot and server-side limits also apply.

## Receipt confirmations

Deploy `acknowledgements.php` before the updated worker. The configuration defaults to disabled. To enable it, set `acknowledgements.enabled=true` and explicitly set `acknowledgements.after_request_seq` to the current maximum request sequence. This cutoff prevents sending retrospective confirmations to old requests. Back up the private code, configuration and live SQLite database first.

Each accepted website request gets at most one acknowledgement record. Validated contact addresses receive a short RU/EN/KO template matching the form language. Work-domain, reserved example and no-reply addresses are suppressed. Per-recipient abuse limits allow at most three confirmations per ten minutes and ten per day. Refused transport submissions retry once per minute, up to five attempts; uncertain or interrupted submissions become `review` and are never resent blindly.

Acknowledgements use a fixed work From/Reply-To, deterministic Message-ID, `Auto-Submitted: auto-replied`, `X-Auto-Response-Suppress: All`, `Precedence: bulk` and a fixed empty envelope sender. Internal website notifications are also marked generated/bulk so the mailbox's vacation responder does not produce a second confirmation. Keep these headers when changing the mail code.

Ordinary incoming mail uses the existing cPanel mailbox's separate autoresponder, with the short combined RU/EN/KO text and a 24-hour repeat interval per sender. The first eligible message is answered immediately; the 24-hour setting is a repeat limit, not a delay. Test ordinary-message delivery and generated-message suppression after changing either mechanism. This cPanel setting is not managed by the repository.

Receipt confirmation is an acknowledgement of durable intake, not an answer from a specialist or a promise of a specialist response within five minutes. Internet mail delivery remains outside the worker's control. Monitor the private heartbeat's acknowledgement pending/review counts.

## Contract and recovery

The frontend sends JSON schema `0.1`, a UUIDv4 `idempotency_key`, the explicit consent version, language and fields for `project_interest`, `showroom_offer`, `business_landing` or `contact`. The backend rejects unknown fields. HTTP 202 means the request is durably stored; a replay with the same key and data returns 200 with the same reference. A changed payload with an existing key returns 409.

The browser retains only a payload hash and retry key for up to 24 hours in session storage; it does not store the enquiry text. An accepted form is disabled, and an error retains the inputs. Five new requests per IP per ten minutes, thirty per day and five hundred globally per day are accepted. Idempotent retries do not use those allowances.

`submitted` records mean the local mail transport accepted the message. This is not proof of mailbox delivery. Transport refusal is retried after five minutes, up to five attempts. Interrupted or uncertain sends become `review` and require a coordinator to inspect the mailbox before any resend. Do not reset them blindly; a lost transport acknowledgement cannot guarantee exactly-once email delivery.

Check the private worker heartbeat and counts of `pending` / `review` records. Keep the private SQLite database in account backups. Back up a live SQLite database with its backup API, rather than copying an open file. Recovery and data-retention policy need an operational owner.

## Tests and rollback

Run `test.php` and `test-acknowledgements.php` with PHP 8.4 from the private directory. They use temporary databases and fake mail transports, so they send no mail. The static release is checked by the repository's `verify.py`.

End-to-end testing uses clearly labelled synthetic data, a reserved example.com contact address and only the KCAP work mailbox. Verify both the browser reference and the actual Roundcube message, not only a successful HTTP response.

To pause intake set `enabled=false` in the private configuration. Stored requests remain intact. Restore the previous static release through GitHub if necessary. Remove only this worker's marked cron entry when retiring it; do not replace the entire crontab. Keep intake disabled while restoring a database and reconcile already-sent references before restarting the worker.


## Branded messages

See [BRANDED-MAIL.md](BRANDED-MAIL.md) for the shared KCAP HTML/plain-text templates and CID-embedded logo, tests and deployment sequence. Visitor acknowledgement controls, existing queues and configuration are preserved.
