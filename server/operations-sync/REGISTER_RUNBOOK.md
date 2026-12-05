# KCAP Operations Register v0.2 / Digest v0.1

The existing intake database and append-only operations ledger remain primary records. Current operational fields are read from the two existing Notion databases on each generation. See MAPPING.md for all 34 columns and CONTRACT.md for the private bot interface.

## Deployment

Back up private config and a consistent SQLite snapshot. Preserve existing mail paths, Notion credential path, client permissions/key paths, Telegram consumers, delivery receipts and cron entries. Never replace the whole config with a sample. Deploy reporting.py, xlsx_writer.py, generator.py, service.py, digest.py and register-template.xlsx beside the existing store.py/notion_sync.py/worker.py; the worker change adds a production-enabled schedule check after ordinary processing. The existing original logo and shared branded PHP template remain the branding source. No public web root changes are required.

The generator's tables are added to the same operations.sqlite. No new Notion database is used; the existing Requests database adds only the manually maintained rich-text property «Результат закрытия». Canonical company keys come from the existing Companies property «Ключ компании», not a guessed merge of raw form keys.

Register config: register_template, register_output_directory and reports_check_worker_health. Default health age is 180 seconds; maximum snapshot collection window is 120 seconds. Test overrides must not weaken the working configuration. Protect output directories (0700) and files (0600). Output retention/rotation and periodic restore drills remain explicit maintenance decisions; Excel is not a backup.

## Verification

Run `python3 -m unittest test_operations test_register test_digest -q` from this directory. Fixtures use synthetic values and injected transport/Notion responses; they do not send email. Live validation must additionally check a fresh Notion snapshot, real private file generation, test exclusion, same-key replay and blocked source failure. Delivery tests use only an explicitly approved test recipient and a stable period to prevent accidental resending.

The Artifact-authored template is produced with build-template.mjs, @oai/artifact-tool and headers.json. aHost fills that existing template using only the Python standard library. Preserve native Excel tables, filters, freeze panes, dates, numeric counts, literal untrusted strings and hyperlinks. Inspect all three worksheets after a template change.

## Activation and recovery

Production Digest requires `digest.production_enabled`, an approved first_report_date (YYYY-MM-DD), and explicit recipient records with email, can_receive_client_register and approved_at. test_only addresses cannot be used in production. Keep disabled until the test mail and attachment are confirmed. No recipient list is inferred from historical test mail.

On an unavailable or inconsistent source, fix the source and request a fresh generation. Do not return an old artifact as current. For interrupted generation, inspect register_runs and create a new generation key only after review. For a dispatch in review, inspect private MIME/transport and consumer receipts before any manual resend. Preserve original run IDs and hashes. On database restore, reconcile mail, Notion projections and consumer receipts, rotate the service instance ID and deliberately reset/reconcile cursors. Do not erase delivery history to force a retry.

Test classifications are explicit owner decisions. Historical synthetic intake rows may remain retained outside the current operations ledger, but must be listed as reviewed exclusions; unknown intake records block working reports. Company and request flags must agree with Notion. Mail processing never automatically changes New/In Progress/Awaiting Response/Closed, responsible person, due date or next action.
