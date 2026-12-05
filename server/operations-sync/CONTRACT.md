# KCAP private Operations service v1

One owner-only CLI on the same aHost account. No HTTP endpoint and no public Excel links. Invoke `/usr/bin/python3 <operations-directory>/service.py --config <private-config>`; pass one JSON object on stdin, read one JSON result on stdout. Do not put secrets in arguments, URLs, chat or source control. Protect configuration, keys and output directories with account-only permissions.

## Authentication

Envelope has exactly these keys: `version`, `client_id`, `timestamp`, `nonce`, `action`, `body`, `signature`. Version: `kcap-operations-service-v1`; client: `telegram-bot`. Timestamp is integer UTC Unix seconds, valid for 60 seconds. Nonce is a new UUID for each invocation, including a transport retry. A nonce can be used once per client.

Signature: lower-case hexadecimal HMAC-SHA256 of UTF-8 canonical JSON containing the six keys other than signature. Canonical JSON recursively sorts keys, uses separators `,` and `:`, emits Unicode directly and contains no whitespace. Key material is the exact bytes of the client's private key file. The bot reads its authorized key by path; it never requests the Notion credential.

Every action checks enabled client, action allowlist and mode allowlist. A valid HMAC alone does not authorize an export or notification target.

## register.generate

Body has exactly `mode`, `idempotency_key`, `actor`. Mode: `test` or `production`; key length 8–100. Actor contains `telegram_user_id`, `chat_id` as decimal strings and `chat_type: "private"`. Chat ID must equal user ID, which must be in `export_users`. Never send the register to a group or topic.

Result: `ok`, `generation_id`, `filename`, private `path`, `sha256`, `bytes`, `snapshot_at`, `capture_started_at`, `mode`, `counts` for the three sheets, `event_watermark`, `historical_intake_pending`, `same_request_retry`. The bot validates returned file location under its approved private output directory and validates SHA-256 before Telegram upload. Do not send the private path to the user; deliver the file through the authorized private chat.

The same idempotency key and actor can retrieve the same intact result for 60 seconds, with its original snapshot timestamp. After that, `generation_retry_expired` requires a new explicit generation request/key. Changed actor or mode gives `generation_key_conflict`. A new request always reads fresh sources. Missing, stale, conflicting or incomplete sources return `ok:false`, a fixed error code and no file; never substitute an earlier workbook.

## events.read

Body: `mode`, optional `cursor`, optional integer `limit` (1–100, default 50). Result: `events`, `review_items`, `next_cursor`. Each canonical event contains event ID, monotonic sequence, Request ID, UTC event time, exact agreed type, communication direction, test flag, request type, company name/country, safe summary and Notion URL. No full mail, attachments, keys or private storage paths.

Persist the opaque cursor only after processing the returned items. It contains separate event/review sequence positions, mode and database instance ID. Do not invent a cursor from timestamps or UUID ordering. Empty pages may advance past records in the other mode. After an actual backup restore, rotate the service instance ID and reconcile consumer delivery receipts before resuming; a cursor from another instance is rejected.

Unmatched/ambiguous messages are returned separately in `review_items` with a review ID, reason, recorded date and optional authenticated Roundcube reference. Request ID remains null until manual resolution. Do not invent a client request or change its commercial status from an email.

## delivery.claim and delivery.finish

Before sending a notification, call `delivery.claim` with `mode`, allowlisted `target` (`chat_id:topic_id`) and `item_id` (`event:<UUID>` or `review:<UUID>`). Only send when `claim:true`; preserve the returned `claim_token`, including null for the initial legacy-compatible claim.

After the result, call `delivery.finish` with the same mode/target/item, exact claim token, `state` and `external_id` (Telegram message ID on success). States: `delivered`, `review`, `refused`. Use review for a timeout or ambiguous result; never blindly resend. Only an explicit refusal without delivery may use refused and integer `retry_after` seconds. A subsequent claim after the pause has a new token. A claimed item left for more than five minutes becomes review. Consumer/target/item uniqueness prevents duplicate notifications.

## Digest integration

Digest uses `SnapshotSource`, `metrics` and the same `Generator`; it does not create a second register. Periods are half-open [start,end), normalized to UTC for deduplication. English branded mail includes the one current workbook. Three-calendar-day periods end at 09:00 Asia/Tashkent / 13:00 Asia/Seoul, anchored to an explicitly configured first report date. The existing operations worker checks the schedule; production remains disabled until recipients and first date are approved.

Test and working modes are separate. A test recipient is not permission to receive the working client register. A missing source is an error, never zero activity. Source failures before dispatch may be retried; uncertain or partially refused dispatch requires manual review. Logs preserve the generated-file hash and send state. Local transport acceptance alone does not prove inbox delivery.
