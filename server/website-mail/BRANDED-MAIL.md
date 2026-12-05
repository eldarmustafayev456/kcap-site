# Branded enquiry emails

The existing team notification and visitor acknowledgement now use multipart email: text/plain, text/html and a CID-embedded PNG of the original KCAP logo. No remote tracking image, remote fonts or external image download is required. Files remain outside all web roots in production. The HTML renderer escapes visitor input and uses the module colours from the website.

`core.php` and `acknowledgements.php` pass their existing message arguments through `brandMessage()`. Recipients, subjects, references, reply addresses, envelope sender, auto-response suppression and dispatch/idempotency controls are preserved. Visitor acknowledgements include the reference and existing confirmation copy, without reflecting submitted private content. Team notifications retain the full original enquiry text and fields.

Deploy `branded-mail.php` and `kcap-email-logo.png` before atomically replacing the two mail constructors. Back up current source, hold both dispatch locks while replacing it, and retain configuration, database, queue and cron entries. Do not restart delivery or resend historical requests for a styling update.

Run with PHP 8.4 and PDO SQLite:

```
php test-branded-mail.php
php test.php
php test-acknowledgements.php
```

All tests use synthetic records and fake transports; no mail is sent. The branding test covers 24 locale/module/recipient combinations, including MIME parts, embedded PNG, references, HTML escaping and unchanged routing. Browser-rendered samples verify HTML appearance; this does not prove rendering or delivery in every mail client.

The production branding update on 5 December 2026 preserved server configuration, existing acknowledgement cutoff, queues and worker. Source backups are stored outside web roots under `before-brand-v1`.
