# 15-closing

Load only the relevant workflow. Every entry is a procedural specification, not an independently validated commercial capability.

## 15-01 — Commercial stage replay
- Inputs: Reviewed chronological event records
- Procedure: Apply allowed transitions and provenance requirements; hold illegal jumps
- Output: Stage result
- Hold: Omitted or foreign event
- Acceptance: No buyer interest reported as paid

## 15-02 — Proposal authorization
- Inputs: Exact action, approved grant, current gate and reservation
- Procedure: Check buyer/project/channel/content hash, expiry, zero fee and scope
- Output: Allow one or deny
- Hold: Any mismatch or stale grant
- Acceptance: No action authorized by untrusted source

## 15-03 — Submission result reconciliation
- Inputs: Provider submission receipt or uncertain result
- Procedure: Record sent only on real receipt; hold unknown and read back before retry
- Output: Submission status
- Hold: No definitive provider result
- Acceptance: No duplicate retry after ambiguous result

## 15-04 — Contract completeness
- Inputs: Approved scope, price, parties and acceptance
- Procedure: Check mutually signed agreement and essential terms before contracted stage
- Output: Contract status
- Hold: Missing signature or terms
- Acceptance: No oral agreement counted as signed

## 15-05 — Invoice issuance confirmation
- Inputs: Signed terms and authenticated invoice provider record
- Procedure: Verify invoice identity, due amount, currency and payment schedule
- Output: Invoice stage
- Hold: Draft or provider readback absent
- Acceptance: Invoice not reported as payment

## 15-06 — Purchase order reconciliation
- Inputs: Buyer official PO and quote
- Procedure: Match contracting entity, line items, amount, currency and terms
- Output: PO match or hold
- Hold: Conflicting terms
- Acceptance: No mismatched order accepted

## 15-07 — Delivery acceptance record
- Inputs: Milestone tests and buyer acceptance
- Procedure: Record buyer-confirmed completion against acceptance criteria
- Output: Accepted delivery stage
- Hold: Acceptance not confirmed
- Acceptance: No demo mistaken for delivered contract

## 15-08 — Contract termination handling
- Inputs: Authenticated termination notice and terms
- Procedure: Stop affected work; reconcile obligations and pending payment without assuming collection
- Output: Termination record
- Hold: Authority or legal terms disputed
- Acceptance: No unauthorized continued delivery

## 15-09 — Renewal agreement qualification
- Inputs: Existing contract and signed renewal
- Procedure: Verify renewed scope, price, term and authority separately
- Output: Renewal contracted status
- Hold: Only expected renewal
- Acceptance: No speculative ARR counted

## 15-10 — Action idempotency
- Inputs: Canonical buyer, action ID and ledger state
- Procedure: Reserve atomically; reject duplicate or mismatched action; reconcile uncertain state
- Output: Reservation decision
- Hold: In-flight, opt-out or already-contacted
- Acceptance: No replay treated as new send
