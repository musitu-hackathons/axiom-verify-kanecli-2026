# Reservation replay remediation — 2026-12-04
Candidate only; release remains withheld. Recovered source from CI artifact 15836884511 (113 files, verified SHA-256 eb30ad3eaa1f85b346e9793d7ab61e9248ca9c876d537944451810731cd67212).
Local baseline: Ran 611 tests in 21.030s, OK.
Red command: PYTHONPATH=verification python3 -m unittest discover -s verification -p test_ledger_reservation_replay.py -v
Observed exit 1, two failures:
- cancelled old action retry returned CLEAR_LOCAL_ONLY instead of RESERVATION_SUPERSEDED.
- old retry during a different active reservation returned IDEMPOTENT instead of RESERVATION_SUPERSEDED.
Ran 2 tests in 0.031s; FAILED (failures=2).
Fix: bind idempotent retry to exact latest active action; preserve terminal suppression.
Green: same command, Ran 2 tests in 0.032s, OK.
Full command: python3 -m unittest discover -s verification -p 'test_*.py' -q
Ran 613 tests in 23.637s, OK.
These are exact decisive output excerpts, not full raw logs; raw red/green log Git blob transfer did not match the local hashes and was not committed. Code and test blob hashes matched local bytes before commit.
Not independent behavioral/security review or live dispatch proof. No production mutation, proposals, contracts, receipts, or spend.
