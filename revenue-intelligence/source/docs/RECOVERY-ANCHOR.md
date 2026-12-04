# Operator-pinned recovery checkpoint (local qualification only)

Stop the gateway and all other writers before computing or checking the checkpoint. The read-only fingerprint tool checks the SQLite database, qualified schema, single stream and signer identity, then commits to the ordered logical contents of the review head, review history, and review bindings, including schema objects. It neither creates nor repairs the database. It returns a fingerprint, not commercial authority.

```sh
python verification/recovery_anchor.py fingerprint --state /protected/review.db --stream YOUR_STREAM --expected-key-sha256 YOUR_REVIEWER_PIN
python verification/recovery_anchor.py verify --state /protected/restored.db --stream YOUR_STREAM --expected-key-sha256 YOUR_REVIEWER_PIN --expected CURRENT_INDEPENDENT_PIN
```

Store the current fingerprint separately under independently controlled authority, together with the state identity, sequence and recovery evidence. Do not derive the expected fingerprint from a restored database. Do not publish populated state, credentials or production fingerprints in a public repository. Compare the restored snapshot to the trusted latest checkpoint before restart; a mismatch must halt recovery. The prototype gateway optionally accepts `--recovery-anchor-sha256 CURRENT_INDEPENDENT_PIN` and refuses to listen when verification fails.

This is an offline, startup-only guard, not a deployed external anchor. The legacy unanchored loopback mode remains for existing test fixtures and is not qualified for production. A stale pin, simultaneous replacement of state and pin, writable runtime files, and changes after startup are outside this guard's protection. A separately administered monotonic anchor, atomic publication/recovery protocol, durable protected storage and real destructive-recovery acceptance remain mandatory. A valid fingerprint does not establish external evidence truth or dispatch authority.

Suppression is now sticky across accepted signed qualification/authorization reviews and known exact aliases. Later omission cannot clear observed suppression; unseen aliases, incomplete external histories and false original-source claims remain unresolved.
