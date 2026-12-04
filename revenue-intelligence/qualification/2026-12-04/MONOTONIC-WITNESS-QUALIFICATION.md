# Monotonic witness qualification — 2026-12-04

Disposition: V2 RELEASE WITHHELD. Production metadata readback confirms original plugin 1.0.0, USER/PRIVATE, release pluginrel_6b115305ef18819187aa564bafd729c8. No production mutation, new plugin, billable infrastructure, or commercial dispatch.

Implementation d0be92686db837b725a9898056b036bf34c81b53. Local full regression command python -m unittest discover -s verification -p 'test_*.py' -q: 664 tests in 57.303s, OK, exit 0. GitHub CI run 47340991272 job 145068488234 success: 664 tests in 7.478s; verified 124 manifest entries and exact file set. Candidate ZIP 125 files, 293273 bytes, SHA-256 83dd21f6835a8ec0c7ff3aee5bcf5208ec87b6fb155b4e0b9b3879c35e5c9062. Artifact 15844219008, outer 293433 bytes SHA-256 e66d3523a02a71062d7735c536e758f6e338c6316627dfb8f44bdc697a65e056. Authenticated artifact download and local byte verification of both digests, exact file set and all manifest hashes succeeded. Artifact one-day retention; source durable in branch.

## Test evidence

Focused red: PYTHONPATH=verification python -m unittest test_witness_guard.WitnessGuardTests.test_witness_refusal_prevents_commit -v: AssertionError: None != 'WITNESS_NOT_COMMITTED'; 1 test in 0.060s, FAILED (failures=1). Same assertion and sequence-unchanged check green: 1 test in 0.051s, OK. Removed inherited duplicate tests by reusing fixture methods. Additional process integration tests (tests-after, not individually red-green): 7 tests in 5.382s, OK. They exercise witness refusal, configured gateway-to-witness HTTP, acknowledgement loss after committed witness update, plaintext remote rejection, whole-file rollback, unauthorized/stale/descending CAS, and witness outage. Synthetic keys and state only.

## Security boundary

In optional witnessed mode a separate authenticated compare-and-swap authority advances the exact pre-state and post-state fingerprints before local SQLite commit and success response. Stale, unavailable, or unacknowledged witness causes HOLD and local rollback. Lost acknowledgement or local commit failure can freeze the state; no automatic reset. Not distributed atomic commit. Separate loopback authority process tested; not independently administered, hosted or TLS qualified. The client requires HTTPS outside explicit loopback testing. The gateway still has legacy unanchored mode; not production-qualified. Compromised runtime credentials may advance arbitrary fingerprints; both databases could be rolled back by a common administrator. External protection, operational recovery, source provenance and genuine authorization remain open. See docs/MONOTONIC-WITNESS.md.

## Zero-expenditure hosting check

Connected database provider reported a paid-tier organization; no additional zero-cost entitlement established, no project created. Relevant account credit notices inspected privately: one cloud startup application rejection and time-limited event credit offers with card verification, renewal or possible overage. No credentials, personal links or account identifiers stored here. No credit redemptions or subscriptions initiated. No independently administered persistent host established.

## Remaining gates

Hosted supported MCP SDK/OAuth/TLS and actual installed mobile/desktop execution; independent witness custody and operational recovery; authenticated original sources, safe migration and real commercial provider state; full upstream audit; 400 actual behavioral evaluations (0 qualified); real qualified buyers and independently reconciled revenue; independent security review; deployment and rollback. No new commercial observations or proposals this session. No new workflow claims.
