# Suppression and recovery checkpoint — 2026-12-04

Disposition: WITHHOLD V2.0.0. Original private plugin metadata read back: version 1.0.0, USER/PRIVATE, release pluginrel_6b115305ef18819187aa564bafd729c8. No production mutation, hosting provisioning, paid API invocation, or commercial dispatch.

## Verified source and execution

Implementation commit a56aa60cc1072e5914bbcaa1081d85b239f1c3df; suppression commit 017ac1a34e242deda34125c884fa059f4d6453e5. Full local regression 657 tests in 54.275s, OK. GitHub CI run 47338678228 job 145060539776 success: 657 tests in 6.400s, OK. 121 manifest entries verified and exact file set. Candidate ZIP 122 files, 287071 bytes, SHA-256 1253eb5b9a6fbda253c06989784df2abcf1633d392669de29a1abab12981cf70. Artifact 15843510473 (one-day retention), outer ZIP 287231 bytes SHA-256 b845b3b4676e1925f80ec8df45f5e211a9e05d69f2df79843b51c1ed4be38349. Authenticated download and local verification of both digests, exact file set and all 121 hashes succeeded. Source durable in GitHub; artifact temporary.

## Adversarial findings

Three actual signed loopback test cases reproduced bypasses: known alias opt-out, previously reviewed qualification opt-out omitted in a later snapshot, prior contact omitted from later authorization. All three failed before remediation, each returned (0, None) instead of (2, PERSISTED_CONTACT_SUPPRESSION). After repair all three passed (3.353s). Full local 649 tests in 54.456s, OK; CI run 47338011855 job 145058256234 649 tests in 8.675s, OK. Suppression is sticky across accepted signed qualification and authorization reviews and known exact aliases. Unknown aliases and incomplete external histories remain outside this guarantee.

A destructive local experiment then copied an earlier DB after sequence 1 VERIFIED_OPPORTUNITY, accepted sequence 2 REJECTED with opt-out, restored the earlier DB, and accepted sequence 3 as VERIFIED_OPPORTUNITY. This demonstrated whole-file rollback remained possible. Implemented operator-pinned offline logical state fingerprint and optional prototype gateway startup verification. Eight focused recovery tests passed in 2.195s: exact copy, prior-file restore denial, current-pin startup, same-head history deletion, wrong stream/signer, missing state without creation, schema modification, invalid pin. These tests used synthetic DBs and local processes; the observed rollback exploit was reproduced before implementation; focused recovery tests were run after implementation, not claimed as full red-green TDD for all cases.

Recovery startup guard is optional in legacy local mode, not an externally anchored production control. All writers must stop when computing/checking pin. Simultaneous rollback of state and pin, stale external anchor, changes after startup and operator compromise remain unresolved. No independent monotonic authority or production recovery deployment. See source/docs/RECOVERY-ANCHOR.md.

## Remaining release gates

Hosted authenticated MCP with supported transport and mobile/desktop execution; independently controlled source acquisition/signing and protected state with monotonic external anchor; safe qualified migration and commercial provider/transaction integration; complete upstream audit; 400 actual independent behavioral evaluations; genuine qualified buyers and verified commercial outcomes; independent adversarial certification and deployment/rollback. Prior 16 public-source observations unchanged; zero new commercial trials or proposals in this continuation. 0/400 behavioral evaluations. No new workflows claimed.
