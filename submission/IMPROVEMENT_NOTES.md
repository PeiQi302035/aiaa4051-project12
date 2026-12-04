# Submission improvements — 2 December 2026

This revision improves reporting and saved-output verification. It does not add model runs, human labels or modified experimental grades.

| Area | Change | Review location |
| --- | --- | --- |
| Experimental reporting | Explicit calendar endpoint table, separate both-parse diagnostic, strict Healthcare 51-question rule and 52-question sensitivity set | Report Section 7.1 / Table 8 |
| Reproducibility | Reparse references and answers, recompute eligibility, verify all 429 pairs against source QA lines and ordered retrieval, reproduce paired CIs, publish subset IDs and SHA-256 hashes | check_calendar.py / CALENDAR_VERIFICATION.json |
| Statistical traceability | Add the development reranker CI to the existing saved-results verifier and run the calendar verification from it | verify_evidence.py / VERIFIED_EVIDENCE.json |
| Poster clarity | Explicit task, weekday-rule uniqueness and assumptions, verified 299/299 fixed-context invariant, larger speaker case, and both calendar denominators in one table | POSTER_FINAL.pdf |
| Presentation | Three-person 7.5-minute walkthrough, transitions, denominator explanations and nine Q&A answers | ../defense/POSTER_SPEAKER_NOTES.md |
| Build instructions | Replace stale double-spaced-report instructions with local NeurIPS-style build and no-inference verification commands | README.md / ../docs/REPRODUCTION.md |

## Primary counts preserved

- Formal automated conditions: 84, 111, 81 and 107 / 299.
- Paired E5 outcome: 44 gains, 17 losses; +9.03 pp, 95% CI [4.01, 14.05].
- Development BM25/E5/fusion/full reranker: 41, 44, 41 and 41 / 128.
- Logical E5 input-token increase: 2.55%; no additional logical model calls.
- Formal calendar primary: 23 to 45 / 94; both-parse diagnostic: 23 to 36 / 63.
- Healthcare calendar primary: 9 to 22 / 51; both-parse diagnostic: 9 to 16 / 31.
- Healthcare expanded reference-only sensitivity: 9 to 23 / 52. The additional question is multi_hop_39; the original compound-question exclusion and saved grades remain intact.

## Checks

The current report is eight pages and the poster is one 56 × 86 cm portrait page. Both were rendered and visually inspected. The poster renderer checks string widths and font glyph support. The saved-results verifier checks the main comparisons, resource counts and calendar snapshot without model calls.

The original evidence files under results/, data/ and reports/ are preserved byte-for-byte. The archive change manifest is maintained beside the backup when the final files are installed.

## Remaining evidence limits

Independent blinded human adjudication, untouched evaluation of the full metadata reranker and repeated generation runs still require new work. The archived AI review is partially blinded and is not human validation. The calendar analysis reuses the saved parser and dispute flags, with question-level bootstrap conditional on the saved answers. Shared conversation dependence remains a limitation. The private-repository QR requires access, so the archive includes the cited evidence.

These changes address assessable reporting, analysis, theory explanation and presentation gaps; the evaluator and live presentation determine the actual grade.

## Portrait redesign — 4 December 2026

Reorganized the poster into a navy-and-white portrait layout with two columns, separate research questions, matched three-stage method diagrams, a zero-based comparison chart, compact baseline and cost tables, and a source-linked speaker case. All experimental scores and the report are unchanged. Poster speaker notes and rebuild instructions follow the new layout.

## Print dimensions and course report template — 4 December 2026

Adapted the portrait design to the TA's required **56 cm width × 86 cm height**. Adjusted column widths and title typography to fit the actual page geometry. The default renderer creates a byte-identical `print/poster.pdf` using the requested filename. See `PRINTING.md` for actual-size printing instructions.

Migrated the report from the earlier NeurIPS 2015 style to the exact `neurips_2026_for_aiaa4051.sty` in the supplied `AIAA_4051_report.zip`, with its `empty,final` options. The style file is unchanged; `TEMPLATE_PROVENANCE.json` records its SHA-256. The report remains eight pages. All eight pages and the poster were rendered and visually inspected, and the saved-evidence and calendar checks passed again. No experimental answers, grades or model runs were added or altered.

## More visual explanation — 4 December 2026

Replaced text-heavy panels with a speaker-sensitive chat diagram, shared-candidate retrieval diagram and three-day calendar. Development baselines now use bars, the paired results use a 2×2 count matrix, and the lower panels add a six-category before/after plot and a Healthcare confidence interval. The speaker case appears in the opening panel; the speaker notes follow this layout. All illustrations are vector content, and all chart values come from the existing frozen snapshots. The page remains 56 × 86 cm, and the print file remains `poster.pdf`. The report and experimental evidence are unchanged.

## Diagram proportions — 4 December 2026

Increased method-panel height from 404 to 509 points. Replaced flattened candidate tiles with squares, rearranged one-row message strips into two-row grids, and made document and calendar icons taller. Research questions now sit in taller side-by-side cards; the paired-outcome cells stack their count and label. Reflowed the surrounding content without scaling the page or stretching the text. The 560 × 860 mm print size and all experimental scores remain unchanged.
