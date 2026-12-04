# 18-optimization

Load only the relevant workflow. Every entry is a procedural specification, not an independently validated commercial capability.

## 18-01 — Actual conversion denominator
- Inputs: Cohort of unique verified submissions and paid outcomes
- Procedure: Compute stage conversion with fixed cohort and dates
- Output: Conversion table
- Hold: Duplicates or uncertain submissions
- Acceptance: No denominator based on drafts

## 18-02 — Gross versus net revenue
- Inputs: Verified payment, fees and delivery costs
- Procedure: Reconcile actual net contribution separately from gross cash
- Output: Profit report
- Hold: Missing actual costs
- Acceptance: No forecast presented as profit

## 18-03 — Acquisition cost accounting
- Inputs: Recorded research, bid and communication costs
- Procedure: Compute direct cost per qualified/paid buyer with consistent denominator
- Output: CAC report
- Hold: Unknown costs or zero denominator
- Acceptance: No invented acquisition cost

## 18-04 — Time-to-payment analysis
- Inputs: Verified submission and settlement timestamps
- Procedure: Calculate elapsed duration by cohort, distinguish censored unpaid cases
- Output: Payment latency report
- Hold: Missing timestamps
- Acceptance: No excluding unpaid cases silently

## 18-05 — Pipeline stage inventory
- Inputs: Replayed deal states
- Procedure: Count distinct projects by actual stage, separate hold and rejected
- Output: Pipeline report
- Hold: Incomplete event history
- Acceptance: No draft counted as signed contract

## 18-06 — Forecast scenario design
- Inputs: Verified opportunities and documented assumptions
- Procedure: Build downside/base/upside with transparent assumptions, no claimed expected probability absent calibration
- Output: Scenario forecast
- Hold: Unverified pipeline inputs
- Acceptance: Clearly labeled scenario not revenue

## 18-07 — Cashflow scheduling
- Inputs: Signed payment terms, costs and due dates
- Procedure: Model expected inflows/outflows and delayed-payment scenario
- Output: Cashflow plan
- Hold: Unsupported terms or costs
- Acceptance: Separate expected and settled cash

## 18-08 — Service profitability comparison
- Inputs: Actual net revenue and delivery hours by service
- Procedure: Compare contribution and operational burden within currency
- Output: Service margin report
- Hold: Missing delivery hours
- Acceptance: No ranking based solely on invoice total

## 18-09 — Experiment cohort design
- Inputs: Authorized outreach protocol and test hypothesis
- Procedure: Define comparison groups, metrics, eligibility and stop rules before test
- Output: Experiment plan
- Hold: No ethical or authorized route
- Acceptance: No fabricated result from plan

## 18-10 — Opportunity cost review
- Inputs: Current capacity and validated alternatives
- Procedure: Compare time invested with other feasible opportunities; identify no-bid threshold
- Output: Allocation decision
- Hold: No comparable evidence
- Acceptance: No inflated expected returns
