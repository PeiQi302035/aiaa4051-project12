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

The poster reads its original [frozen data](POSTER_DATA.json) and the verified calendar snapshot. The default renderer also refreshes `print/poster.pdf`. The report loads the supplied, unmodified `neurips_2026_for_aiaa4051.sty` with `[empty,final]`, as in the course template. The older `nips15submit_e.sty` is retained only for historical builds and is not used by the current report. With pdfLaTeX, run twice from this directory. The report's pinned online evidence links and poster QR require private-repository access; all evidence cited by relative path is included in this archive.

[Poster preview](POSTER_PREVIEW.png)

## Poster design

The portrait poster uses a navy header and two columns on the required 560 × 860 mm page. Vector illustrations show the speaker-sensitive group-chat case, shared-candidate retrieval, and a three-day calendar. Charts show four held-out conditions, development baselines, paired outcomes, all six question types, and the Healthcare confidence interval. All plots use saved project scores; the case diagram shortens the question for display. Other groups' posters supplied visual references only. The report uses the course-specific template from `AIAA_4051_report.zip`; example-paper text and figures are not part of this report.

The question-type plot shows descriptive percentages and changes in percentage points; it does not display subgroup confidence intervals. The paired outcome matrix is categorical, with counts printed in each cell. Its cell areas do not represent counts. The renderer checks that the six type counts sum to the held-out totals.

The current layout gives the method diagrams more vertical space. Message tiles are square; documents and calendar pages use portrait proportions. Research questions use taller side-by-side cards, and selected messages are shown in two rows. The page and text are not stretched to achieve these proportions.

## Poster session

Use the [7.5-minute, three-person walkthrough](../defense/POSTER_SPEAKER_NOTES.md). Leave about 2.5 minutes within the ten-minute session for questions. The [change record](IMPROVEMENT_NOTES.md) lists the material added in this revision.
