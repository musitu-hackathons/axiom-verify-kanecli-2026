# 03-procurement

Load only the relevant workflow. Every entry is a procedural specification, not an independently validated commercial capability.

## 03-01 — OCDS compiled record ingestion
- Inputs: Compiled release and retrieval URL
- Procedure: Parse OCID, buyer, tender, dates and source documents without guessing missing fields
- Output: Discovery record
- Hold: Only raw release or malformed fields
- Acceptance: No procurement record treated as qualified by parser alone

## 03-02 — Tender status screening
- Inputs: Official status and closing timestamp
- Procedure: Reject closed, cancelled, awarded, withdrawn or not-yet-open tender
- Output: Open-status evidence
- Hold: Missing time zone or current source
- Acceptance: Exact deadline enforced

## 03-03 — Amendment comparison
- Inputs: Original notice and amendments
- Procedure: Compare deadline, scope, eligibility and submission method versions
- Output: Amendment diff
- Hold: Unresolved amendment
- Acceptance: Latest authoritative conditions used

## 03-04 — Bid document completeness
- Inputs: Notice and linked documents
- Procedure: Inventory all mandatory forms and annexes; mark missing or inaccessible
- Output: Document checklist
- Hold: Mandatory attachment absent
- Acceptance: Checklist traces each item to original instructions

## 03-05 — Supplier registration feasibility
- Inputs: Portal registration rules and seller records
- Procedure: Check category, legal entity, registrations, certificates and processing time
- Output: Eligibility assessment
- Hold: Mandatory registration unproven
- Acceptance: No bid when registration cannot be completed

## 03-06 — Mandatory fee and bond screening
- Inputs: Tender rules and payment schedules
- Procedure: Separate bid fees, guarantees, bonds and refundable deposits; test upfront cash constraint
- Output: Cost gate
- Hold: Any required upfront expenditure or unknown fee
- Acceptance: Zero upfront requirement documented

## 03-07 — Pre-bid event requirement
- Inputs: Tender invitation and attendance rules
- Procedure: Determine mandatory attendance, schedule, registration and evidence of participation
- Output: Attendance decision
- Hold: Mandatory meeting missed
- Acceptance: Eligibility accurately reflects attendance

## 03-08 — Procurement scoring rubric
- Inputs: Published evaluation criteria
- Procedure: Map technical, commercial and compliance requirements to points; distinguish pass/fail conditions
- Output: Compliance scorecard
- Hold: Weights missing or criteria inaccessible
- Acceptance: No invented scores or guarantees

## 03-09 — Award notice check
- Inputs: Tender record and award notices
- Procedure: Search current award, cancellation or procurement closure using reference number
- Output: Award status record
- Hold: Conflicting notice versions
- Acceptance: Awarded tender not marked active

## 03-10 — Tender submission packaging
- Inputs: Official instructions and approved files
- Procedure: Match file types, naming, signatures, portal fields and deadline before drafting submission
- Output: Submission checklist
- Hold: Required item missing
- Acceptance: Every required item traced; no unauthorized submit
