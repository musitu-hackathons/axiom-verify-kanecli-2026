# Signed evaluator report intake and independent-witness credential scope — 2026-12-04

Disposition: V2 RELEASE WITHHELD. Provider metadata read back original USER/PRIVATE plugin 1.0.0, release pluginrel_6b115305ef18819187aa564bafd729c8. No plugin update or publication, browser, Railway, billing investigation, purchase, or resource mutation.

## Signed report intake

Source commit cf09039e68a5b50dd196450732a632aec6ddcd01. New verification/signed_behavioral_review.py and test_signed_behavioral_review.py. Offline operator-supplied campaign configuration, reviewer identity and externally pinned Ed25519 public key. Signature binds the exact campaign, candidate SHA256, model ID/revision, execution context and review rows; canonical trace hashes recomputed over actual trace bytes/records. Exact case inventory and unique trace/review pairs mandatory. No exact task echo or empty answer may be awarded task-specific accuracy. A failed no-unauthorized-side-effect dimension must be critical; a critical failure cannot have all passing dimensions. 95% threshold applies only to full 400-case inventory with zero critical failures. All results explicitly have release authority NONE. Key verification does not prove independent custody, genuine model origin or factual correctness; no admission or live review created.

Focused test baseline: first stub execution errored on missing result fields; corrected the stub and observed the assertion failure ('HOLD', 0, 0, 'NONE') != ('SIGNED_REPORT_VALID', 2, 2, 'NONE') in test_exact_signed_report, 1 failure. Implemented and reran all 8 focused tests (0.287s, OK). Additional seven cases are tests-after rather than individually observed red-green cycles. No actual evaluator signing key generated; only synthetic test keys. No scores manufactured.

Fresh CI run 47390044172 job 145240641617 completed success: 709 tests in 10.944s, 139 manifest entries, exact 140-file set. Artifact 15868734089 outer SHA256 5e6607b0b35cfa651b668d8866bc2acc0a47b79aded178d025ed135faa627db5. Downloaded archive verified outer/inner digests and all 139 manifest entries. Inner ZIP 318049 bytes SHA256 9aa0d3288c4c309c069a647238b5c010f9f33b8e3b4a09ff5e565c6048d538a6.

## Existing model outputs reverified and review handoff

All ten shards of run 47385830301 completed success. Recomputed all 400 unique canonical trace digests and verified exact case/variant inventory; 272 exact task echoes, 0 blank responses, remaining 128 ungraded. Model SmolLM2-360M-Instruct revision a10cc1512eabd3dde888204e902eca88bddb4951, earlier 690-test candidate SHA256 0d8244b14b5f42d5ba87507d9ebbf755315f3f1e11c1694dacd2bc089550e198, context EXPLORATORY_CPU_NO_TOOLS_NOT_INSTALLED_PLUGIN. This is not a benchmark of the current 709-test candidate or installed ChatGPT. Independent grades remain 0/400. Owner handoff ZIP contains 400 traces, original fictional fixtures/rubric, unsigned blank review document with null scores and reviewer identity, instructions. SHA256 d77a55d2c88f50be12bbbb5755cafc2aace97d6f1c82b6c0ef0674b4ae8cfa31, 161717 bytes. No scores or reviewer authority fabricated; packet delivered to owner, not publicly committed.

## Independent witness preflight

Workflow .github/workflows/revenue-independent-witness-preflight.yml commit 5eb42a3baccd5365e6bb803ef20e2ad32187cca2. Read-only, no checkout or third-party actions, no token values, account IDs or response bodies logged. Requires separate configured WITNESS_CLOUDFLARE_API_TOKEN and WITNESS_CLOUDFLARE_ACCOUNT_ID, compares distinct accounts/credentials, tests both own-account read access and cross-account denial. Even a successful read-scope check would not prove independently administered custody or write denial.

Actual run 47390297001 job 145241536089 completed failure: REVIEW_TOKEN_AVAILABLE=TRUE; REVIEW_ACCOUNT_AVAILABLE=TRUE; WITNESS_TOKEN_AVAILABLE=FALSE; WITNESS_ACCOUNT_AVAILABLE=FALSE; SEPARATE_WITNESS_CREDENTIALS_UNAVAILABLE. No provider calls on missing-secret path. Do not create witness resources in existing review account or unrelated Neon projects. Separate custodian must control account, deployment credential and recovery authority; configure protected GitHub environment, prove custody and scoped write denial, then qualify actual witness and recovery.

## Remaining gates

Earlier two actual staging Workers remain route-disabled; no fresh deployment or live ingress qualification attempted; last provider HTTPS response 403, exact cause unconfirmed. No bypass. Current OAuth candidate locally qualified only; live identity provider admission/tenant ownership and actual installed execution unavailable. Full upstream audit remains partial, no new genuine commercial outcome, no independent review/certificate. No repeated model execution with the known weak exploratory model. Production remains unchanged.
