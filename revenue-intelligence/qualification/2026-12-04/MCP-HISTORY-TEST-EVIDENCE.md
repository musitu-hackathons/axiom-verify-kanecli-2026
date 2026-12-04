# Local gateway and reviewed-history adversarial test evidence — 2026-12-04

No production traffic, real signing keys, commercial sends, paid APIs or new plugins. Local process and deterministic CI are not independent model evaluation or independent security certification.

Gateway red test: test-only minimal unsupported-method server returned HTTP 200 instead of 401 for unauthorized inventory, and 200 instead of 403 for untrusted Origin. Command: PYTHONPATH=verification python -m unittest test_mcp_gateway.GatewayTests.test_unauthorized_inventory_and_call test_mcp_gateway.GatewayTests.test_origin_and_host_denied -v. Ran 2 tests in 1.940s; FAILED (failures=2), exit 1. Same command green: Ran 2 tests in 2.141s; OK. Full gateway suite: 25 tests in 20.891s, OK. Full regression: 638 tests in 41.774s, OK. GitHub run 47331597789 job 145036347526 reported 638 tests in 5.166s, OK. Exact code blobs matched local bytes.

History red tests (actual loopback HTTP, signed synthetic fixtures): test_new_signed_optout_omission_denied_after_restart, test_new_signed_refund_omission_denied, test_deal_history_rewrite_denied, test_alias_reassignment_denied all returned (0, None) instead of (2, HISTORY_CONTINUITY_CONFLICT). test_legacy_state_requires_operator_migration returned (0, None) instead of (2, STATE_SCHEMA_UNQUALIFIED). Ran 5 tests in 6.277s; FAILED (failures=5), exit 1. After history guard: the same five and positive append test all passed; Ran 6 tests in 6.148s, OK, exit 0.

Cross-tool suppression red: test_persisted_optout_blocks_qualification_and_preview returned (0, None) instead of (2, PERSISTED_CONTACT_SUPPRESSION). Ran 1 test in 1.104s; FAILED (failures=1), exit 1. After guard correction, that test and receipt reassignment coverage passed: Ran 2 tests in 1.826s, OK, exit 0.

Full regression after first history repair passed 646 with an unclosed SQLite test connection warning. Test cleanup fixed with explicit closing. Focused legacy-state test passed, no warning. Final full command: python -m unittest discover -s verification -p 'test_*.py' -q. Ran 646 tests in 49.165s; OK, exit 0; no warning in final log. Exact SHA-256 manifest 118 entries matched local files before commit. These are observed decisive log excerpts, not unaltered full transcripts.

Local state schema v2: no implicit migration; preserve prior evidence and independently anchor recovery. Known history continuity does not prove a source claim or guarantee previously unseen records were not omitted. Gateway is not a hosted OAuth MCP deployment.
