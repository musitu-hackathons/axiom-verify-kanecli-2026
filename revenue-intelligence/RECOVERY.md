# V2.0.0 engineering candidate — verified recovery

Status: NOT DEPLOYED. Original private plugin v1.0.0 preserved. Do not modify unrelated main.

Complete checkpoint: `checkpoints/full-v2-candidate.tar.gz.b64` at commit bb2d4e27a949f9c88cbd49d6658e2b2fdd2719dd. Git blob SHA `16e9bc0cbf01492f83506712b467fea3bcf55b47`; readback matched the local encoded file exactly (168440 bytes). Decoded tar.gz SHA-256 `dc8e87b15a3e5a058a8bece973440ce8fcb19ccfd2f7d96c73844ea03005a68a` (124687 bytes).

```sh
mkdir -p candidate
base64 -d checkpoints/full-v2-candidate.tar.gz.b64 > candidate.tar.gz
sha256sum candidate.tar.gz
# Compare SHA-256 above before extraction.
tar -xzf candidate.tar.gz -C candidate
cd candidate
python -m unittest discover -s verification -v
python verification/compare.py
```

Read `PROGRESS.md`, `HANDOFF.md`, `CAPABILITIES.md`, `docs/RELEASE-REVIEW.md` in the extracted candidate. 543 passing offline tests including 41 original and 180 cross-gate scenarios; 200 procedural specifications, 50 upstream sources screened/attempted, 89 packaged files. Model evaluation not run, no independent third-party release approval, no fully verified paying buyers, no outreach or spend. No paid VM or integration. Dedicated repo creation unavailable; this isolated public branch contains source and synthetic fixtures only. Do not claim V2 is released or independently qualified.
