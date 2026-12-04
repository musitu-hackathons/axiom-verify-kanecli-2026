# 20-research-quality

Load only the relevant workflow. Every entry is a procedural specification, not an independently validated commercial capability.

## 20-01 — Source authority classification
- Inputs: Retrieved record and URL
- Procedure: Classify original, independent authority, aggregator, seller or unknown; note access limitations
- Output: Source metadata
- Hold: Authority unknown
- Acceptance: No search snippet treated as authenticated record

## 20-02 — Evidence excerpt capture
- Inputs: Accessible original source
- Procedure: Record minimal exact excerpt, retrieval time, relevant field and source URL
- Output: Evidence row
- Hold: Original cannot be read
- Acceptance: No fabricated quotation

## 20-03 — Temporal evidence check
- Inputs: Source retrieval time and current clock
- Procedure: Normalize time zone and enforce freshness window by gate
- Output: Freshness result
- Hold: Naive or future timestamp
- Acceptance: Stale evidence cannot pass

## 20-04 — Subject binding check
- Inputs: Candidate ID and evidence registry
- Procedure: Match buyer, project, gate and independent reviewer; reject foreign evidence
- Output: Bound record
- Hold: Mismatched identifiers
- Acceptance: Evidence cannot transfer across unrelated projects

## 20-05 — Complete registry review
- Inputs: Candidate evidence refs and reviewed registry
- Procedure: Check unselected adverse current observations and durable company opt-outs
- Output: Conflict/suppression result
- Hold: Incomplete or inconsistent registry
- Acceptance: No favorable cherry-picking

## 20-06 — Source disagreement handling
- Inputs: Multiple original and secondary records
- Procedure: Preserve contradictory observations, rank authority and hold until resolved
- Output: Conflict ledger
- Hold: Cannot reconcile source disagreement
- Acceptance: No silently substituted deadline or funding

## 20-07 — Upstream license triage
- Inputs: Public source repository and license files
- Procedure: Record exact license, files, dependency and redistribution obligations before use
- Output: Attribution decision
- Hold: License unknown or incompatible
- Acceptance: No copied code without verified rights

## 20-08 — Capability inventory validation
- Inputs: Workflow specs and implementation/tests
- Procedure: Check distinct names, required inputs/outputs/failures/acceptance; label code-backed versus procedural
- Output: Capability register
- Hold: Duplicate or incomplete entry
- Acceptance: No test count substituted for capability count

## 20-09 — Model evaluation design
- Inputs: Representative tasks and adversarial inputs
- Procedure: Define expected outcomes and grading rubrics; execute only where model runner available
- Output: Evaluation dataset
- Hold: No available runner
- Acceptance: Unrun tests explicitly marked not evaluated

## 20-10 — Engineering recovery checkpoint
- Inputs: Source, test logs, hash and GitHub branch
- Procedure: Create artifact, compute hash, commit and verify byte-equivalent readback
- Output: Durable checkpoint
- Hold: Commit or readback fails
- Acceptance: No claim of persistence without remote verification
