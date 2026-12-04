# GitHub-only Cloudflare access preflight — 2026-12-04

Owner direction: Cloudflare access via GitHub Actions secrets, not browser. Railway remains prohibited. Do not move credentials into chat, source, artifacts or logs. Do not use credentials in another repository by bypassing its authorization or environment controls.

Read-only workflow .github/workflows/revenue-cloudflare-preflight.yml, implementation a946af0d08acc7f496aa683212fee4e871c4a2cf. YAML and embedded Python syntax validated locally; committed blob matched local bytes f31ee7a0b8d46e7ea8e97502ffa03127651cb9d5. Workflow limited to engineering branch push touching its own path. No checkout or third-party action, no GitHub token permissions, only fixed Cloudflare HTTPS GET requests, redirects disabled, no response bodies, credential values or account identifiers logged.

Actual GitHub Actions run 47346346061 job 145086943767 completed/failure. Log readback:
CLOUDFLARE_ACCESS_NOT_VERIFIED
CLOUDFLARE_API_TOKEN=UNAVAILABLE
CLOUDFLARE_ACCOUNT_ID=UNAVAILABLE
Process completed with exit code 1.

This proves the expected secret names were empty or unavailable to this job, not that no secrets exist elsewhere. No API authentication, read permission, write permission or cost entitlement established. No provider API call made by the missing-secret path. No provider resource, deployment, billing plan, or production plugin mutation.

Repository metadata confirmed public; existing workflows had no Cloudflare references, ruleset listing returned empty. Before introducing privileged deployment secrets, use a protected GitHub environment with scoped token and authorized reviewers; do not weaken governance. For this read-only preflight, supply the expected secret names with a least-privilege token scoped to the intended account, or identify the existing authorized secret names/environment and update the preflight to reference them. Rerun failed job after configuration. Do not use a global API key or copy unrelated secrets. Read-only success is not proof of deployment entitlement, spending limits, independent witness custody, runtime or installed-plugin acceptance.

Engineering candidate remains the 690-test source commit 898390aa6e430464076891380838235c93b87fbe. V2 release withheld.
