# Frozen source and build dependency audit — 2026-12-06

Original audit run [47669628534](https://github.com/musitu-hackathons/axiom-verify-kanecli-2026/actions/runs/47669628534), source audit workflow commit e22c0629ff37a2735f968034406bd73fca1830d9, job 146145474636 completed. Artifact 15995849115 downloaded and ZIP integrity verified, 46,982 bytes, SHA-256 0d0f7a201a73b13a59918ea3f1c8b3d228b077ecb76d97a7eed2f484b5b1fda5. 140 source files verified, manifest SHA-256 e9f9a82dd819bf5784b819c40947a72f762116d74e6de98acc80b7a301ca5c1f. 50 research dispositions; only external/platform Python imports js, pyodide, workers. Source candidate unchanged. Fresh build toolchain resolution, not proof of historic deployed bytes.

11 Python resolved entries, 91 npm entries, all 91 npm entries have integrity and license metadata (not full license review). OSV query completed 102/102. Three npm packages affected, 21 advisory IDs:
- sharp 0.35.2: GHSA-rgj7-g3m4-5g8c, GHSA-wq5f-xc86-pv6w.
- undici 7.29.0: GHSA-2gqq-gqf2-x968, GHSA-2jfj-6hjv-fm6j, GHSA-2m5v-pch6-74hx, GHSA-3wwx-pv8p-q78v, GHSA-3xpg-4rpp-hhhm, GHSA-4qv8-2p9j-2685, GHSA-4w7w-5xrc-9h26, GHSA-55wc-3pg8-jfw6, GHSA-8436-99hf-9mmv, GHSA-9fm3-97px-rjf6, GHSA-f72v-6w45-q472, GHSA-pmjh-fq2x-6v4x, GHSA-qrxm-fqhp-jwvm, GHSA-r53p-7pc4-xj5r, GHSA-rfgv-xxqx-mfg5, GHSA-rx4f-c7p8-82vq, GHSA-w293-vg96-wgc3, GHSA-xjj6-f33q-929c.
- ws 8.21.0: GHSA-37g9-w4hg-h9qr.

Lock SHA256 package-lock.json 1c929f0afeef51e749707e35c099d26a7ebd754251ed1ae792d788681e3100ba; uv.lock 093e45b9afde580c2d189e7bebbff0a98fff0467d5c0428dfdfeda1bc73087c2. Original audit success means inventory completed, not vulnerability clearance. No assertion of exploitability in deployed Worker, no actual release.

Remediation qualification workflow uses exact overrides sharp 0.35.6, undici 7.30.5, ws 8.23.0; published upstream GitHub release tags confirmed. Require fresh complete OSV scan with zero flagged packages and same local two-tenant workerd test. No provider credentials or deployment. Full license closure, independent review and exact future release bundle attestation still outstanding.