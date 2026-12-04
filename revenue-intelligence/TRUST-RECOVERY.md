# V2 trust-boundary continuation (2026-12-04)

Release WITHHELD. Original private plugin remains v1.0.0 pending independent and runtime qualification.

Base: `checkpoints/full-v2-candidate.tar.gz.b64` at adf365da94476a070c03dc03fffee28137f1a9e3. Decoded SHA-256 `dc8e87b15a3e5a058a8bece973440ce8fcb19ccfd2f7d96c73844ea03005a68a`.

Delta: `checkpoints/trust-v2-delta-20261204.tar.gz.b64` at commit 22dd32a59f0994fee22c00f2b9f050e4f9104293. Encoded blob `b83811fbbef223ddf1a90264cab506bd0944eebc` (43,534 bytes); remote exact match verified. Decoded archive SHA-256 `baad4a488458f940e53e70d05d689752fd27d68f1597a5ca1874076f859f15ef` (32,224 bytes).

Recover into isolated directory: decode both archives, verify both SHA-256 values, extract base first and overlay delta second. Delta contains 24 changed/new files; no deletions. Recovered tree has 100 source files. Run `python -m unittest discover -s verification -v` from source root; 578 passed in local environment. `SOURCE-SHA256.json` covers source excluding itself. Original test-only baseline register preserved. Read docs/TRUST-BOUNDARY.md, docs/RELEASE-REVIEW.md, evaluations/live-trial-2026-12-04.md and research/zoominfo-addendum.md. Do not treat read-only local verification as installed plugin enforcement or independent review. No new buyer, contract, payment, VM or spend. No change to main.
