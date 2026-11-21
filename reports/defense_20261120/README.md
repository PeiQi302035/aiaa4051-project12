# Project 12 Presentation and Evidence Review

- [Offline HTML](demo/index.html) · [Backup PDF](demo/DEFENSE_BACKUP.pdf) · [Presentation running order](DEFENSE_ROUTE.md)
- [Paired statistics](reliability/paired_stats.json) · [Review conclusions (Chinese)](reliability/CONCLUSION.md) · [Per-answer AI review (Chinese)](reliability/AI_REVIEW_TABLE.md) · [Blind-review packet](reliability/BLIND_REVIEW_PACKET.zip)
- [Raw paired automated verdicts](reliability/pairs_299.jsonl) · [Sampling manifest](reliability/sample_lock.json) · [Reviewer instructions](reliability/REVIEWER_HANDOFF.md) · [Unblinding key](reliability/unblind_key.jsonl)

## Rebuild the offline demo

Run these commands from the repository root. They read the frozen saved predictions and audits.

```bash
.venv/bin/python reports/defense_20261120/prepare.py
.venv/bin/python reports/defense_20261120/finalize_review.py
.venv/bin/python reports/defense_20261120/build_demo.py
```

The [offline verification script](verify_demo.cjs) checks file-only Chrome and Playwright rendering, interactive controls and results. Set P12_PLAYWRIGHT to an existing Playwright installation and P12_CHROME to Chrome when needed. Pass --pdf to regenerate the offline backup. The HTML itself needs only a browser. [Verification output](demo_verification.json) · [Archive checksums](reliability/blind_freeze_sha256.json)
