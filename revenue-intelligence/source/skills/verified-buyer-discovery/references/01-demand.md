# 01-demand

Load only the relevant workflow. Every entry is a procedural specification, not an independently validated commercial capability.

## 01-01 — Explicit RFP extraction
- Inputs: Original buyer notice
- Procedure: Extract requested deliverable and invitation to bid; quote minimal evidence with URL
- Output: Demand record
- Hold: Only seller ad or vacancy
- Acceptance: Original notice explicitly requests paid service

## 01-02 — RFQ extraction
- Inputs: Original RFQ and item schedule
- Procedure: Extract item quantities, required vendor action and deadline
- Output: RFQ brief
- Hold: No purchase invitation
- Acceptance: Every line item has original source

## 01-03 — Marketplace project screening
- Inputs: Official project page
- Procedure: Read active status, buyer identity availability, proposal terms and fees
- Output: Candidate or hold
- Hold: Only search snippet available
- Acceptance: No verified label until all gates pass

## 01-04 — Direct buyer reply triage
- Inputs: Authenticated buyer reply
- Procedure: Distinguish request for price, paid scope, referral, rejection and courtesy reply
- Output: Intent category and proof ref
- Hold: Ambiguous language
- Acceptance: No courtesy reply counted as purchasing intent

## 01-05 — Job advertisement separation
- Inputs: Vacancy or opportunity notice
- Procedure: Classify employee recruitment versus independent service procurement
- Output: Reject or route to career context
- Hold: Employment relationship unclear
- Acceptance: Reception vacancy rejected as service request

## 01-06 — Buyer versus vendor classification
- Inputs: Page author and offer text
- Procedure: Identify which party is seeking purchase versus advertising its own product
- Output: Buyer role classification
- Hold: No identifiable buyer
- Acceptance: Vendor advertisements excluded

## 01-07 — Source waterfall
- Inputs: Search results and official domains
- Procedure: Try original notice, procurement portal, buyer site and authoritative amendment in order; log unsuccessful reads
- Output: Retrieval trail
- Hold: Original source unavailable
- Acceptance: Aggregator never substitutes for buyer notice

## 01-08 — Geographic query expansion
- Inputs: Seller service catalog and eligible territories
- Procedure: Generate local terminology and procurement category queries for eligible regions
- Output: Targeted query matrix
- Hold: No confirmed eligibility for jurisdiction
- Acceptance: Every query maps to deliverable and territory

## 01-09 — Service taxonomy matching
- Inputs: Notice scope and catalog
- Procedure: Map requested outcome to exact service and exclusions rather than keyword similarity
- Output: Scope-match matrix
- Hold: Mandatory service unproven
- Acceptance: All mandatory requirements classified

## 01-10 — Opportunity refresh
- Inputs: Previously discovered records and current clock
- Procedure: Reopen active sources and compare status, amendments and deadlines before ranking
- Output: Updated source trail
- Hold: Cannot recheck
- Acceptance: Stale opportunities cannot be verified
