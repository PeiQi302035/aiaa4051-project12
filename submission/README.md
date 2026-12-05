# Project 12 submission

- [Final English report](COURSE_REPORT_FINAL.pdf), eight pages using the supplied AIAA4051 NeurIPS 2026 course template
- [Final English poster](POSTER_FINAL.pdf), **56 × 86 cm portrait**
- [Print submission PDF](print/poster.pdf), identical poster named as requested
- [Printing instructions](PRINTING.md) and [template provenance](TEMPLATE_PROVENANCE.json)
- [Reproduction guide](../docs/REPRODUCTION.md) and [poster speaker notes](../defense/POSTER_SPEAKER_NOTES.md)

## Recount saved evidence (no model, server or upstream download)

Requires Python 3.10+ and NumPy. Run from this directory:

```sh
python verify_evidence.py ..
python check_calendar.py .. --check
```

The first command checks the 128/299 split, four formal conditions, unchanged ordered Top 10, paired counts and intervals, annotation exposure, interaction, resource costs and AI-review counts. It also runs the calendar verifier. Its JSON output should match [VERIFIED_EVIDENCE.json](VERIFIED_EVIDENCE.json).

The calendar command reuses the archived parser, recomputes eligibility from questions/references and the saved dispute flags, checks all 429 pairs against the original QA source lines, and matches [CALENDAR_VERIFICATION.json](CALENDAR_VERIFICATION.json). That snapshot includes subset IDs and SHA-256 hashes. It does not re-adjudicate references or establish human accuracy.

## Calendar denominators

| Domain | All eligible: raw → dates | Both answers parse: raw → dates |
| --- | --- | --- |
| Formal | 23 → 45 / 94 | 23 → 36 / 63 |
| Healthcare | 9 → 22 / 51 | 9 → 16 / 31 |

The main calendar endpoint uses the original `eligibility == eligible` flag and counts unparseable answers as no explicit match. The both-parse subset is answer-dependent, so it is a diagnostic, not the full endpoint. The archived parser, reference and dispute rules are not independent human validation.

An additional reference-only sensitivity set drops the compound-question exclusion: Healthcare becomes 9 → 23 / 52. The added question is `Healthcare/multi_hop/multi_hop_39`, excluded by the original compound/time-specific rule. Formal stays at 94. The report explicitly retains both rules; none of the archived answers or grades were changed.

Each new calendar CI is a paired percentile bootstrap with 50,000 draws, NumPy PCG64 seed 299211 reset per subset. Resampling the three score differences (-1, +1, 0) is equivalent in distribution to paired question resampling. These intervals condition on the saved outputs; they do not measure model-run variance or adjust for shared conversation dependence.

## Rebuild PDFs

Requires Tectonic (or a LaTeX installation) and ReportLab:

```sh
tectonic COURSE_REPORT_FINAL.tex
python render_poster.py
```

The poster reads its [frozen data](POSTER_DATA.json), the verified calendar snapshot and the saved [299-question QA and retrieval records](../results/final_eval299_20261119_210500/) for its two date cases. The default renderer also refreshes `print/poster.pdf`. The report loads the supplied, unmodified `neurips_2026_for_aiaa4051.sty` with `[empty,final]`, as in the course template. The older `nips15submit_e.sty` is retained only for historical builds and is not used by the current report. With pdfLaTeX, run twice from this directory. The report's pinned online evidence links and poster QR require private-repository access; all evidence cited by relative path is included in this archive.

[Poster preview](POSTER_PREVIEW.png)

## Poster design

The 560 × 860 mm portrait poster keeps each method beside its own results. RQ1 uses the left column for dev128 metadata reranking and the speaker recovery. RQ2 uses the right column for held-out date annotation, paired counts, calendar matches and costs. The three headline cards give the overall, temporal and abstention results. Temporal and abstention changes are descriptive subgroup comparisons. The renderer checks that the six archived category counts sum to the held-out totals.

The two date cases at the bottom show a supported Procurement deadline (`Msg_17526`) and an unsupported exact timestamp (`Msg_23136`). Case questions are shortened for display. The excerpts, inserted dates, ranks and complete saved answers can be traced to the frozen QA and retrieval records. The [AI evidence review](../reports/defense_20261120/reliability/AI_REVIEW_TABLE.md) agrees with the automated verdicts for these two pairs.

## Poster session

Use the [ten-minute, three-person walkthrough](../defense/POSTER_SPEAKER_NOTES.md). The timed script includes pointing and handoffs. The same file has a separate Q&A section for rehearsal. The [change record](IMPROVEMENT_NOTES.md) lists the material added in this revision.
