# KCAP intake v0.1 — frontend acceptance and backend handoff
Date: 2026-12-02

## Approved scope
- Existing KCAP sectors are the initial Showroom category tree; evolve only against actual demand.
- Product/service URL is mandatory; publication contact is optional and requires explicit permission when provided.
- All three intake types share one proposed HTTPS endpoint: https://forms.koreacentralasia.com/intake.php.
- Prevent duplicate registration of the same logical submission; retain independent company/project interests and later independent requests.
- Existing Contact stays intact. No uploads, account creation, prices, tariff selection, online payment or automatic Showroom publication.

## Frontend evidence
Validated code commit: 90dd22900e23a75a1a7b1eef0969e25c602aab42.
[GitHub Actions run](https://github.com/eldarmustafayev456/kcap-site/actions/runs/46440850686) completed successfully on 2026-11-30.
Build and verify: 66 language pages, eight projects, three news items, unique IDs, links and assets.
Chromium tests: EN/KO/RU at 1280 and 390 pixels; Projects, Showroom, Business Landing, legacy Contact, required-field validation, local repeat, viewport overflow.
Intercepted endpoint tests: double click, network failure, rejected legacy response, retry with same key, valid request ID and locking on acceptance.
This proves frontend behavior with synthetic data and a stub, not the live infrastructure. No live requests, production deployment, or merge to main.

## Work handoff — Projects first
Use [the intake contract](intake-contract-v0.1.md) as the integration interface. Do not alter frontend or production configuration to bypass the release gates.
1. Confirm the working PHP runtime and HTTPS, private configuration, DB, outbound access, retry scheduling and backup/restore. Reuse prior audit evidence rather than repeat completed checks. Resolve only remaining blockers.
2. Implement server-side validation and durable acceptance in restricted storage, with an atomic unique idempotency key, canonical request fingerprint and server-generated Request ID. Store the request and pending integration work in the same transaction. Return 202 only after commit; identical retry returns 200 and the same ID; changed data under the same key returns 409. Never send PII or secrets to GitHub. Reject unavailable storage with an error, not false success.
3. Configure a separate, minimal-permission Notion test integration and test data source. Synchronize the stored request, company relation and published project reference. Store the resulting record identifier and synchronization status. On timeout or outage retry without duplicates; reconcile ambiguous Notion responses before creating another record. Keep notification failures independent of acceptance. Do not write to existing production Notion records during this test.
4. Run the first Projects end-to-end test with synthetic data in an isolated preview/test endpoint or authorized staging arrangement. Never send real requests or email. Record the evidence below.
5. Keep public submission disabled, production configuration untouched, and main unmerged until explicit release authorization and approved privacy notices, transfer basis, retention and backup/restore acceptance.

## End-to-end acceptance evidence (currently pending)
| Scenario | Expected |
|---|---|
| Valid project interest | Durable record, one request ID, correct project, company and test Notion relation |
| Identical repeated POST or double-click | Same ID, one durable record and one test Notion request |
| Same key, different payload | 409; original record unchanged |
| Different companies on same project | Two distinct request IDs and company interests |
| Validation or storage failure | No false success; no accepted ID without committed data |
| Notion outage after durable acceptance | Existing request retained; pending/failed sync recorded; retries recover exactly one logical request |
| Lost/ambiguous Notion response | Reconcile using external Request ID before creating again |
| Restore test | Stored synthetic record and queue state can be restored under the agreed procedure |

Report environment, status codes, synthetic request IDs, durable record counts, Notion record counts, outstanding blockers and costs. Do not activate delivery until separately approved. No real data in evidence.

Showroom and Business Landing integration follow the same approved contract only after the Projects path is validated.