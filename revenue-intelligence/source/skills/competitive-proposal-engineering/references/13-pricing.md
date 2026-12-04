# 13-pricing

Load only the relevant workflow. Every entry is a procedural specification, not an independently validated commercial capability.

## 13-01 — Labor costing
- Inputs: Estimated hours and verified rates
- Procedure: Calculate labor cost by role and task, with documented assumptions
- Output: Labor cost subtotal
- Hold: Rate or hours unknown
- Acceptance: No omitted delivery labor

## 13-02 — Hosting cost estimation
- Inputs: Required environment and provider pricing
- Procedure: Account for deployment and recurring hosting with current source
- Output: Hosting cost subtotal
- Hold: Price or entitlement unverified
- Acceptance: No assumption of free resources

## 13-03 — Platform fee calculation
- Inputs: Marketplace/provider terms
- Procedure: Include commissions, transaction and withdrawal fees in cost model
- Output: Fee subtotal
- Hold: Fee schedule missing
- Acceptance: No hidden mandatory fee

## 13-04 — Support cost calculation
- Inputs: Support obligations and expected workload
- Procedure: Estimate support hours, duration and handling cost
- Output: Support subtotal
- Hold: Support scope unknown
- Acceptance: Recurring obligations reflected

## 13-05 — Tax allowance
- Inputs: Applicable verified jurisdiction and transaction terms
- Procedure: Estimate applicable tax or hold for professional confirmation; do not assume exemption
- Output: Tax allowance
- Hold: Tax treatment unclear
- Acceptance: No fabricated tax clearance

## 13-06 — Margin floor check
- Inputs: Complete cost model and quote
- Procedure: Subtract costs from quote in same currency; require positive net contribution
- Output: Margin decision
- Hold: Zero/negative contribution
- Acceptance: Unprofitable quote rejected

## 13-07 — Budget ceiling check
- Inputs: Verified buyer funding and quote
- Procedure: Ensure proposed total within supported approved funds
- Output: Ceiling decision
- Hold: Quote above budget
- Acceptance: No invented funding extension

## 13-08 — Discount feasibility
- Inputs: Proposed discount and cost floor
- Procedure: Recompute margin and cash requirement before any concession
- Output: Discount limit
- Hold: Margin or deposit floor violated
- Acceptance: No unprofitable discount

## 13-09 — Exact monetary arithmetic
- Inputs: Amounts encoded as decimal strings and currency
- Procedure: Reject ambiguous representations, negative, nonfinite or overprecise values
- Output: Validated amounts
- Hold: Malformed money or mixed currency
- Acceptance: Exact decimal totals reconcile

## 13-10 — Sensitivity and break-even
- Inputs: Baseline cost and plausible documented changes
- Procedure: Compute break-even and worst-case margin, label assumptions
- Output: Scenario worksheet
- Hold: Unsupported input values
- Acceptance: No speculative conversion or ROI claims
