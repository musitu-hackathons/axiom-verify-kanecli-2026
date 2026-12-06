# Independent evaluation intake — ungraded

Run only against complete, verified campaign archives (20 distinct shards). The separate pilot is not mixed into campaign evidence. All observations are fictional. Never supply expected answers to the model during execution. The reviewer worksheet is generated only after execution.

```bash
PYTHONPATH=revenue-intelligence/source/verification:revenue-intelligence/qualification/model python3 revenue-intelligence/qualification/model/review_packet.py --mode campaign --output review-packet.json shard-*.zip
```

The command re-verifies source, all trace hashes, exact prompts, model/engine pins and complete case coverage. The worksheet contains case-specific frozen expectations and the actual response; all scores, reasons and critical-failure flags are null. It is not a review report or authority to release.

An actual independently controlled reviewer must grade every variant on the four frozen dimensions, justify each decision, identify critical failures, and prepare the separate signed report required by source/verification/signed_behavioral_review.py. Executor and reviewer identities must be distinct, and the trusted reviewer key pin must be established independently of report contents. Never replace nulls with defaults, assume a length-limited response passed, or treat an unsigned worksheet or automated integrity check as independent evaluation. The frozen protocol requires at least 95% passing variants with zero critical failures for its threshold; installed ChatGPT, live customer, witness and release gates remain distinct. Do not sign a report claiming an evaluation that was not performed.
