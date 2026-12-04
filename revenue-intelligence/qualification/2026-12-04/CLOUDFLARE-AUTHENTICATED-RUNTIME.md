# GitHub-only authenticated Cloudflare and local workerd qualification — 2026-12-04

Disposition: V2 RELEASE WITHHELD. Railway prohibited; no browser access used. Owner configured GitHub secrets after unavailable-secret preflight. Source candidate unchanged at 898390aa6e430464076891380838235c93b87fbe, 690 host-side deterministic regression tests. No production plugin changes or new provider resources, no plan or payment changes.

## Actual provider authentication

Preflight rerun 47346346061, latest job 145099547055, completed success:
CLOUDFLARE_ACTIVE_TOKEN=VERIFIED
CLOUDFLARE_WORKERS_READ=VERIFIED
CLOUDFLARE_WRITE_PERMISSION=NOT_TESTED
CLOUDFLARE_ZERO_COST_ENTITLEMENT=NOT_VERIFIED
CLOUDFLARE_PREFLIGHT_READ_ONLY_PASS

No credential values or account identifiers output. User-created secrets supplied through GitHub Actions environment only.

## Subscription read and actual local runtime

Workflow .github/workflows/revenue-cloudflare-runtime.yml and probe revenue-intelligence/qualification/runtime/runtime_probe.py, final implementation 3fe8e1346710d371ba5db08dea0dd74bc53e8686. The secret-bound subscription job uses no checkout, no dependency installation and no third-party actions; read-only fixed Cloudflare API GET, no redirects, no response-body output. Runtime job never receives provider credentials; local synthetic data only, no remote deployment. Probe excluded from deployable source archive.

Actual run 47351015923 jobs 145103148511 and 145103147952 both completed success. Subscription result: SUBSCRIPTION_READ=VERIFIED, WORKERS_PAID_PRESENT=FALSE, WORKERS_BASIC_PRESENT=FALSE, ZERO_COST_ENTITLEMENT=NOT_VERIFIED. Absence of two checked plan identifiers does not prove a free plan or hard cap. No account modification.

Previous runtime failures and targeted repairs:
- 47350472249: uv 0.9.17 rejected; required 0.12.3, pinned.
- 47350602064: Wrangler 1.0.0 rejected; required 4.127.1, pinned.
- 47350811070: requested compatibility date 2026-09-29 unsupported by binary (max 2026-09-04); changed probe only to 2026-09-04.
- 47351015923: workerd local server ready, HTTP 200, actual runtime returned {"status":"PASS","checks":["webcrypto","tamper","sqlite_state","durable_rpc","witness_cas","stale_cas","readback"]}; LOCAL_WORKERD_RUNTIME_PROBE_PASS.

Direct versions: workers-py 1.17.5, workers-runtime-sdk 1.9.2, uv 0.12.3, Wrangler 4.127.1; host lock resolved per run, not yet durably committed. Probe date differs from the production staging templates. Probe uses actual Cloudflare Web Crypto implementation (generated synthetic Ed25519 key, valid signature, changed message rejected); portable SQLite import/load/export in isolate; actual Durable Object RPC and SQL witness CAS, stale CAS denial and readback. This is a seven-check local workerd integration probe, not 690/690 on Cloudflare or a public deployed service. It does not exercise the complete gateway/authentication protocol, full review flow, restart recovery, distinct-account authority, free-tier limits or actual installed plugin. Local request wall time 2711ms, not a CPU-time or live-plan benchmark. Bundling included test modules for the isolated probe; production bundle must exclude those and qualify compressed size/CPU limits.

## Remaining gates

Confirm zero-cost deployment entitlement and scoped write credentials, restrict privileged deployment secrets through a protected GitHub environment, lock SDK/toolchain and align actual deployed compatibility date, qualify full signed route cases through workerd gateway, genuine hosted MCP/OAuth and live durable state/recovery under separate independent authority, mobile/desktop installed-plugin use. Existing upstream, behavioral (0/400), real commercial and independent review gates remain unchanged. No production deployment or release authorized.
