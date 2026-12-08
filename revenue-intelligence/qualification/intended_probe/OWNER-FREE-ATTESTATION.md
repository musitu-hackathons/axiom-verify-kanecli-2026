# Intended-account Workers Free — owner-attested evidence proposal

Status: proposed for independent review. Authority: NONE. Not a deployment approval.

The owner confirmed in the December 8, 2026 ChatGPT continuation that the billing plan is Free, then explicitly stated that a screenshot is unnecessary because the owner already verified the plan. This is recorded as an owner attestation, not an independently inspected dashboard or an API-derived plan. No screenshot is required by this proposed alternative. Do not claim that the reviewer personally inspected the dashboard unless separately documented.

## Exact scope and corroboration

Intended Workers account: the existing account selected by the protected engineering repository's Cloudflare account secret, verified through the exact dedicated D1 identity and intended workers.dev subdomain in run 48036717076. Do not use this attestation for the original edge account, any other account, paid features or other products.

- Repository ID 1464287806; exact merged PR26 commit c363aaad1d2a64f3bb95f116d811a25344857388.
- Actual run 48036717076, live-readonly job 147375369126, artifact 16154869567.
- Artifact ZIP 380 bytes SHA256 4206498475b5728d21566b33fe5c1fbcea70df0e3effafb8f9f439fe9e99b216.
- Exact origin-capacity.json SHA256 50725d2fbc7101a9b7d96c4283071f8171570a195e86228ba6846a4337590ba5; archive downloaded, CRC and hashes independently recomputed in the engineering session.
- Actual provider subscription GET HTTP200, row_count=0, result_type=list, no explicit plan record; machine classification UNKNOWN. Keep the original receipt unmodified. Cloudflare documents Free as the default; absence of subscriptions alone does not establish a plan.
- Three existing Workers, two namespaces, all three proposed names absent, exact D1/replay schema, no active admission or nonces. Witness inputs absent.
- Owner confirms Free; no authority for upgrades, paid features or incremental charges.

## Proposed alternative evidence protocol

A reviewer may independently accept the owner attestation plus authenticated exact live receipt as a *manual billing decision* for the single intended-account create-only deny-all probe. Reviewer must explicitly accept this evidence basis and scope in a review on the exact proposal head; a generic source approval is not evidence of dashboard inspection. If the reviewer rejects it or requests stronger evidence, hold. Never substitute a fabricated reviewer statement.

Keep the existing machine FREE receipt verifier unchanged; it must continue to reject UNKNOWN. Do not rewrite the original receipt. Any implementation consuming this alternative must be separately reviewed, distinguish OWNER_ATTESTED_FREE from provider UNKNOWN, authenticate exact owner/reviewer identity and head, and bind the authorization to the same intended account and exact receipt. Before a provider write, perform a fresh read under the same account, reconfirm inventory, zero admission, name absence, and no contradictory billing data. If the evidence is stale (over 24 hours), the account differs, a paid or contradictory subscription appears, the read is incomplete, or the independent review is absent, stop. The attestation is not a perpetual approval.

Permitted future operation only after separately reviewed executable workflow and owner-controlled one-shot authorization: create a uniquely named isolated deny-all Worker using create-only conditional semantics; verify an attempted collision is rejected and original binding preserved, keep ingress closed, no automatic retries, no existing resource overwrite, no customer admission. The probe result does not authorize the permanent deployment. No provider mutation in this PR.

Independent pin-inspection attestation, recovery witness and permanent origin deployment/live MCP acceptance remain separate gates. No production release authority.
