# 2026-12-04 — signed workerd, restart, and deployment qualification

Release authority: NONE. Local synthetic qualification is not live production or independent review. Existing plugin provider metadata read back: plugins_6b115302f0a08191b327a0312d9677a9, PRIVATE, USER, 1.0.0, release pluginrel_6b115305ef18819187aa564bafd729c8. No plugin creation, upgrade, publish, or rollback.

## Source and verified results

- Source commit 9e6ac1f6351978c4b6f6f7a223ce940f1dec8b81. Fixed workerd connection loss after rejected Origin by returning empty HTTP 403 rather than the prior JSON error response. The 403 security boundary remains intact. Initial failures 47352469310, 47352797738, 47353086452, 47353611607 are retained; missing test-bundle verify.py dependency also corrected.
- Local host 690 tests passed (62.696s); CI run 47353941728 job 145113344028: 690 tests passed (8.777s), 132 manifest hashes verified, 133 files. Source ZIP 305380 bytes, SHA256 0d8244b14b5f42d5ba87507d9ebbf755315f3f1e11c1694dacd2bc089550e198. Artifact 15851065801 outer SHA256 c7a3ff72f5e1e2dcbe4e0ff2ce51ae785e2ddaaaca5adad70e819448d93dfe80. Downloaded and independently recomputed both hashes and verified exact 133-file set and all 132 entries.
- CI run 47353941605 job 145113342921: focused authorization/discovery test and all 23 signed HTTPS cases passed. Seven commercial validator tools exercised through actual local gateway, actual Ed25519/Web Crypto, production review code and real Durable Object SQL. Local test-only witness transport bridges fetch to separate witness DO; not an independently administered authority. Local TLS uses synthetic certificate. Test seeding is excluded from production source.
- Restart test commit 072e1814e406a2de5013d0d4b59c912b85bc3948; run 47355858170 job 145120057905 completed success, all 23 tests passed again (3.803s). Log readback: SIGNED_WORKERD_GATEWAY_CASES_PASS, PRE_RESTART_SUPPRESSION_COMMITTED, POST_RESTART_SUPPRESSION_REPLAY_AND_FRESH_REQUEST_PASS, WORKERD_PROCESS_RESTART_CONTINUITY_PASS. Actual process group terminated, listening port closed, new process PID checked, same persistent storage reused, no seed on read phase. Suppression, older sequence rejection, fresh sequence success verified.

## Cloudflare staging attempts via configured GitHub Actions secrets only

| Run | Result |
|---|---|
| 47353355528 | Account workers.dev subdomain GET HTTP 404 code 10007; no upload |
| 47353611814 | Route-disabled raw source upload HTTP 400 code 10021 |
| 47354068456 | Sanitized diagnostic confirmed Python import failure: missing workers SDK module |
| 47354404625 | Both Wrangler dry runs succeeded; artifact guard rejected test-named files in host dependency tree |
| 47354653181 | Diagnostic build completed success; artifact downloaded and inspected |
| 47355295209 | Exact SDK filter verified; provider upload HTTP 403 code 10063; no successful staging deployment established |

Dry run: workers-py 1.17.5, development SDK pin 1.9.2, uv 0.12.3, Wrangler 4.127.1, compatibility date 2026-09-04. Actual vendored runtime SDK resolved to 1.9.7. Pylock wheel SHA256 2bda7f2d640aef09cb7c3d2f3c07ad87e649340b313b80b08a06a85b2202bd1e. SDK MIT license verified in diagnostic artifact. Development pin does not guarantee runtime pin. Diagnostic artifact 15852416081 (4379434 bytes, outer SHA256 5ee763b5ad8c058362817700ce1582bfaa0822a87d9218040e625dbe0ad7fcbd) verified all 1430 manifest hashes. It includes host virtual environments and is NOT a deployment package. Exact filtered package 79 files, 364435 bytes, manifest SHA256 f029aece6974607a2f58c96d39411be7be4623ae70f27bdf70a7bda404a87b7c, excludes host tools, test modules, test seeding and unrelated dependencies. Workflow verifies the exact build bytes before secrets enter a separate upload step. No third-party code runs with Cloudflare credentials. SDK import fix is not confirmed by successful remote deployment.

Final upload name musitu-revenue-v2-review-47355295209-1. Provider refused it; witness upload not reached. Exact reason for code 10063 unconfirmed; do not infer entitlement or permission cause. No account-wide subdomain enablement, route setup, plan change or restriction bypass attempted. No confirmed live Worker, deployment ID, remote ingress or independent witness. Any subsequent live deployment must resolve provider rejection using authorized configuration and preserve secret isolation. Do not retry the historical artifact-dependent workflows blindly (artifacts expire).

## Scope and outstanding gates

Two legacy runtime qualification workflows were automatically triggered by the initial gateway test file changes under qualification/runtime; their existing subscription read-only job reran inadvertently. This was not intended under the owner's no-repeat-billing direction. Gateway harness relocated to qualification/gateway to prevent future incidental triggers. No new billing investigation commissioned, no purchase, upgrade or payment initiated; no browser or Railway used.

Behavioral protocol fresh readback: expected 400, structurally valid submissions 0, reported pass 0, missing 400, independence UNVERIFIED, release authority NONE. Deterministic tests are not model behavioral evaluations. Existing upstream audit register preserved; new SDK provenance inspection is not a full completed 50-source audit. No new real buyer qualification, proposal, contract, invoice or payment outcome verified. No independent third-party review or live ChatGPT mobile/desktop installed-plugin execution established. OAuth/customer tenancy, provider-confirmed commercial transactions, independent witness custody, deployment/rollback, and production resource measurements remain unqualified. No unrelated infrastructure changes. V2 release remains WITHHELD.
