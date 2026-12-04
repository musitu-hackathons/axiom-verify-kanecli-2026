# 16-payment

Load only the relevant workflow. Every entry is a procedural specification, not an independently validated commercial capability.

## 16-01 — Provider settlement readback
- Inputs: Authenticated transaction records and invoice
- Procedure: Match transaction IDs, merchant, invoice, currency, amount and final status
- Output: Reconciled net payment
- Hold: Any mismatch or untrusted source
- Acceptance: No payment from screenshot or promise

## 16-02 — Partial payment accounting
- Inputs: Invoice total and settled parts
- Procedure: Sum final matched transactions and compare with amount due
- Output: Partial balance
- Hold: Incomplete transaction history
- Acceptance: Partial not counted as fully paid

## 16-03 — Refund linkage
- Inputs: Refund and original settlement IDs
- Procedure: Validate refund links and cumulative amount; subtract from net
- Output: Net after refund
- Hold: Unlinked or excessive refund
- Acceptance: No refund omitted

## 16-04 — Chargeback reconciliation
- Inputs: Provider reversal and original payment
- Procedure: Identify matched reversal, update payment-review stage and net cash
- Output: Reversal record
- Hold: No authoritative reversal proof
- Acceptance: Previously paid state reopened when reversed

## 16-05 — Duplicate transaction prevention
- Inputs: Invoice and unique receipt IDs
- Procedure: Reject duplicate, reused or foreign receipt identifiers
- Output: Dedup result
- Hold: Receipt ownership unresolved
- Acceptance: No double-counted transaction

## 16-06 — Merchant identity check
- Inputs: Invoice merchant and transaction recipient
- Procedure: Compare exact merchant/account identifiers
- Output: Merchant match
- Hold: Recipient differs
- Acceptance: No third-party payment counted

## 16-07 — Payment rail eligibility
- Inputs: Buyer terms and seller payout account eligibility
- Procedure: Verify legal withdrawal access, currency, country and fees
- Output: Payment gate
- Hold: Unavailable or unverified payout
- Acceptance: No assumed payment accessibility

## 16-08 — Net settled revenue report
- Inputs: Verified receipts and reversals by currency
- Procedure: Aggregate only reconciled net settlement per currency
- Output: Revenue report
- Hold: Incomplete ledger or unsupported conversion
- Acceptance: No invoices or promises counted as cash

## 16-09 — Outstanding invoice aging
- Inputs: Issued invoices and due dates
- Procedure: Compute overdue balance using verified payments and due dates
- Output: Aging table
- Hold: Invoice/receipt mismatch
- Acceptance: No fictional overdue amount

## 16-10 — Deposit confirmation before work
- Inputs: Contract deposit requirement and settlement evidence
- Procedure: Confirm actual deposit paid before starting spend-dependent delivery
- Output: Start-work gate
- Hold: Deposit absent or unverified
- Acceptance: No pre-delivery expenditure based on promise
