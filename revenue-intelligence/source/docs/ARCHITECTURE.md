# V2 release candidate architecture

Same eight skill identities. Each skill loads only the applicable domain reference in its own `references` folder. No added MCP server, paid dependency, or remote database. The local Python reference implementation uses stdlib only. It does not authenticate external records, perform outreach, consume provider grants, or enforce policy at a connector boundary. A reviewed registry must come from authenticated sources independently of candidate assertions. If a runner is unavailable, return HOLD for unverifiable gates and label manual reasoning explicitly. Never claim execution from a suggested command.

Offline components: evidence.py (ten derived gate states and settlement reconciliation); procurement.py (compiled OCDS discovery-only adapter); ledger.py (single shared SQLite buyer alias and contact reservation ledger); commercial.py (offer validation and within-currency rank); pipeline.py (event replay and scope guard). Legacy verify.py is an offline label oracle only, retained for compatibility. Its bare labels and payment booleans must not establish live verification.

Runtime must maintain complete, authenticated registry and transaction history. Keep populated ledgers private, outside source control. Public GitHub checkpoint contains code and synthetic fixtures only. External sends require provider authorization, actual execution receipt, and readback after uncertain completion. ALLOW_ONE is an advisory offline result, not a durable grant consumption or dispatch. Do not automate retries based only on ledger state.

No live autonomous execution, payment rail, persistent VM, or agent-level integration has been qualified. Maritime remains optional, not provisioned or required. No charge authorized.

Continuation adds optional OpenSSL 3-compatible Ed25519 signed read-only CLI. It requires an operator-protected key fingerprint, enrolled SQLite state and sequence floor; see TRUST-BOUNDARY.md. Seven process-tested operation routes have no external action authority.
