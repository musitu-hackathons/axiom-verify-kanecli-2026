# Separate release review (self-review, not independent third-party)

Disposition: DO NOT DEPLOY V2.0.0 yet. This is a candidate. Existing private v1.0.0 remains unchanged.

Resolved in current session: legacy malformed gate crash; new evidence-based qualification path instead of bare PASS assertions; complete reviewed receipt records instead of ID-only payment proof; omitted refunds and payment records; durable cross-project opt-out/duplicate suppression; stale evidence/deadline controls; decimal format/precision; reservation replay after confirmed send; cancellation project/channel mismatch; late opt-out; out-of-order reservation; quote expiry; uncertain submission transitions; invalid replay after paid no longer returns paid as current stage. Red logs and final green suite retained.

Release blockers:
1. Reviewed registry, offer inputs and event registry are caller-supplied trust boundaries. They are not cryptographically authenticated by code; a model could fabricate inputs. Plugin instruction compliance and actual execution availability have not been tested end-to-end. Legacy oracle remains for backwards compatibility and must be isolated from live qualification.
2. Authorization guard is advisory. No atomic owner grant consumption tied to actual provider dispatch or durable action receipt; do not use it as a standalone execution permission. Local SQLite reservation is limited to one shared DB and cannot guarantee cross-device or external delivery uniqueness.
3. Independent external reviewer and actual agent-level model evaluation unavailable; no independent release approval.
4. Fifty sources screened/attempted, not fully audited at exact revision with complete license/test/maintenance/dependency evidence. No upstream code vendored, no third-party services provisioned.
5. 200 procedural workflow specifications, not 200 independently tested model capabilities. Offline test coverage does not establish sales effectiveness. Live source assessment exposed inaccessible or inconsistent original records, zero verified paying buyers.
6. Dedicated target GitHub repository unavailable; isolated branch checkpoint in existing public hackathon repo. Source and synthetic fixtures only, never credentials or customer data. No production release, VM, paid API, automated outreach, or financial expenditure.

Mandatory before release: independent reviewer; actual model/skill runtime tests on loaded references and execution boundaries; genuine authenticated evidence collection/registry handling; trusted grant consumption and provider readback for any side effect; current full buyer evidence evaluation; exact-version licensing audit for any vendored code; verify artifact and current plugin release before guarded update, then provider readback. The user did not authorize bypass of these gates.

## 2026-12-04 continuation review (self-review)
Partial mitigation: read-only signature verifier now prevents mutation or forgery by parties without the pinned signer key, within the stated local threat model. Production key ownership, authentic original source collection, externally protected monotonic state, trusted clock/executable, connector grant consumption, and actual installed skill invocation remain unverified. No external independent reviewer or model evaluation was run. 578 local tests pass. Release remains WITHHELD.

## State-hardening and behavioral protocol review (self-review)
594 local tests pass. Four reproduced trust-boundary defects fixed; no automatic state creation, explicit pinned key fingerprint and Ed25519 verification, independent sequence floor and clock regression check. Eight additional state tests and eight evaluation intake tests. All 200 workflow IDs now have unique fictional normal/adversarial fixtures (400 variants), but no authenticated model runs or independent reviewers: 0/400 executed and graded. Repository sample audit is deeper than README screening but partial in places. Remaining: separately controlled reviewer and anchored recovery state, real plugin candidate runtime, provider-bound authorization if dispatch is enabled, independent review, actual commercial trials yielding fully qualified buyers. No deployment.

## Local process runtime review (self-review)
Seven operation routes execute in isolated local subprocesses; 17 process tests green, 611 full regression tests passed. Signed reviewer contact snapshot is not an authenticated live ledger; authorization preview never emits dispatch authority. None of the eight live source trials passed all gates, and no proposals, contracts, deposits or payments resulted. Actual installed candidate execution and 400 independent model evaluation variants remain untested. Withhold release.


## Local MCP and reviewed-history continuation (self-review)
Local authenticated HTTP transport and transactional history continuity now tested with synthetic evidence. Known omissions, rewrites, alias/receipt reassignment and cross-tool opt-out bypass fail closed. No remote OAuth, SDK conformance, independently anchored recovery, migration qualification, installed ChatGPT client execution, real source authentication, independent model evaluation, live dispatch or independent security certification. Production remains WITHHELD.
