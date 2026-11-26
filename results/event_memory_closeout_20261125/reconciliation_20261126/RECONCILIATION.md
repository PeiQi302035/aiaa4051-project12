# Reconciliation of the original and replayed development runs

The original 23 November archive and 25 November replay cover the same 128 development questions. The ten prepared input files, including all three retrieval outputs, all three conditions' prompt inputs, and the selection trace, match byte for byte. Both manifests' source hashes match the working source. The model revision, server configuration, recorded package versions, and request plan match. All **384 answer request pairs** and all recorded seed values were reconstructed and checked. The formal and Healthcare sets were outside this run.

| Condition | Original automatic | Replay automatic | Knowledge update, original / replay | Changed answers | Changed grades |
| --- | ---: | ---: | --- | ---: | ---: |
| A · E5 plus dates | 48/128 | 48/128 | 7/21 → 7/21 | 0 | 0 |
| B · Expanded pool and content fusion | 49/128 | 47/128 | 8/21 → 6/21 | 17 | 2 |
| V · Same pool with version cues | 49/128 | 50/128 | 7/21 → 8/21 | 14 | 1 |

The archived baseline reuses exact observations. Of 31 changed agent answers across B and V, 30 changed the text passed to the judge after the frozen bracket-removal rule. All three grade changes followed changes in generated answer text. The 354 identical judge requests had identical binary verdicts. This comparison locates the variation at answer generation. The low-level cause of the different answers is undetermined.

## The three score changes

| Development question | Condition | Original → replay | What changed |
| --- | --- | --- | --- |
| Technology knowledge_update_3 · convention tagging | B | Correct → Incorrect | The replay omitted the original answer's clause deferring wider convention tagging until recall stabilizes. Both retain the old hold-until-parser-split instruction alongside the updated flagged-family rule in Msg_4055. |
| Technology knowledge_update_5 · v1 UI states | B | Correct → Incorrect | The replay dropped a redundant sentence about named badges and logs. Both versions put the named states in the UI, contrary to the logs-only and generic-badge rule in Msg_5030. |
| Technology knowledge_update_5 · v1 UI states | V | Incorrect → Correct | The replay changed the discussion of sign-off and again asserted explicit UI handling. The named states still belong in logs only. The original and replay AI reviews identify the missing v1.1 deferral and generic badge. |

The set of six questions with differing automatic labels across conditions matches between runs. The original and replay evidence audits also include two prespecified probes each, drawn from separately selected cases. Keep original and replay grades as recorded. The same-pool V-versus-B comparison ties in the original run and rises by 2.34 points in the replay (paired 95% interval [-0.78, +6.25]). Together with the evidence findings, this supports retaining the version variants as development diagnostics.

## Audit inputs

[Machine-readable comparison and answer excerpts](comparison.json) · [Original summary](original/summary.json) · [Original manifest](original/manifest.json) · [Original AI review](original/ai_output_audit.json) · [Replay AI review](../EVIDENCE_REVIEW.md) · [Replay inputs and hashes](../manifest.json)

The original ZIP was checked at SHA-256 `dab196439f9422abe3faddec0d5b2c3474574e9937e3b538cf8384ab7ca51ba7`. Selected original records under `original/` are byte-for-byte copies. Retrieval and selection files remain in the replay directory, where the manifests confirm that their hashes match. Scores and paired intervals were recomputed from the archived predictions. No inference or human adjudication was performed for this reconciliation.
