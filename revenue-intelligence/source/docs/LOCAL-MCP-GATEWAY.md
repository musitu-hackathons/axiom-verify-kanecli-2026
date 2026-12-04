# Local MCP transport milestone — unreleased

This loopback-only JSON-RPC/HTTP prototype routes seven tools to the existing TrustBoundary. It uses a fixed operator-selected stream, pinned reviewer key, SQLite state and a high-entropy bearer token whose SHA-256 is configured at startup. No request can select those settings. The server binds 127.0.0.1 only, rejects browser Origin and unexpected Host, requires authentication for discovery and calls, bounds input and socket wait, rejects duplicate JSON keys, and exposes no sending, contract execution, signing or payment action. It supports the tested 2025 handshake-era MCP subset; not a complete protocol conformance claim.

All seven routes return read-only signed-review results. A successful signature check does not prove the underlying source claim or give commercial execution authority. Deduplication is a reviewed snapshot, settlement is not provider authentication, and an authorization preview is not an authorization grant.

Test: `PYTHONPATH=verification python -m unittest test_mcp_gateway -v`. Tests start actual separate HTTP processes and use ephemeral synthetic reviewer keys. The existing regression command includes these tests. Do not deploy this HTTP prototype publicly, embed its bearer secret in a plugin manifest, or use it for customer data. It is deliberately single-stream, not multi-tenant; the local operator must separately protect the key, executable, clock and state. Production requires a supported MCP SDK/transport, OAuth and HTTPS or a supported private tunnel, independently controlled source acquisition/signing, durable protected state with externally anchored recovery, ingress limits, revocation, and actual installed plugin tests.

Official references: https://developers.openai.com/plugins/build/plugins (root mcp.json, streamable HTTP), https://developers.openai.com/plugins/build/auth (OAuth resource metadata and token enforcement), https://developers.openai.com/plugins/deploy/connect-chatgpt (test server before packaging). No MCP manifest or production plugin change was made.


State schema v2 adds reviewed-history continuity; see REVIEW-CONTINUITY.md. Do not reuse or silently migrate a legacy reviewer database.
