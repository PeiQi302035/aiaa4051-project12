# Project 12 Presentation and Evidence Review

- [Offline HTML](demo/index.html) · [Backup PDF](demo/DEFENSE_BACKUP.pdf) · [Presentation running order](DEFENSE_ROUTE.md)
- [Paired statistics](reliability/paired_stats.json) · [Review conclusions (Chinese)](reliability/CONCLUSION.md) · [Per-answer AI review (Chinese)](reliability/AI_REVIEW_TABLE.md) · [Blind-review packet](reliability/BLIND_REVIEW_PACKET.zip)
- [Deterministic date verification](../../results/date_verification_20261121/REPORT.md) · [Healthcare validation archive](../../results/healthcare_date_validation_20261121/)
- [Original and replayed development results](../../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)
- [Raw paired automated verdicts](reliability/pairs_299.jsonl) · [Sampling manifest](reliability/sample_lock.json) · [Reviewer instructions](reliability/REVIEWER_HANDOFF.md) · [Unblinding key](reliability/unblind_key.jsonl)

## Rebuild the offline demo

Run these commands from the repository root. They read the frozen predictions and audits. Dev Replay embeds the scores and an answer pair from the reconciliation. It works with the HTML file alone.

```bash
.venv/bin/python reports/defense_20261120/build_demo.py
node reports/defense_20261120/verify_demo.cjs
```

The [offline verification script](verify_demo.cjs) checks file-only Chrome and Playwright rendering, interactive controls and results without rebuilding the archived reviews. Set `P12_PLAYWRIGHT` to an installed Playwright package and `P12_CHROME` to the Chrome executable when needed. Pass `--pdf` to regenerate the offline backup. The HTML itself needs only a browser. [Verification output](demo_verification.json) · [Archive checksums](reliability/blind_freeze_sha256.json)
