# Project 12 Release Acceptance

## Deliverables

- [Final English report, eight pages with double-spaced body text](COURSE_REPORT_FINAL.pdf) · [LaTeX source](COURSE_REPORT_FINAL.tex) · [Earlier double-spaced draft](archive/COURSE_REPORT_LAYOUT_DRAFT.pdf)
- [English A1 landscape poster](POSTER_FINAL.pdf) · [Poster source](render_poster.py)
- [Offline HTML](../defense_20261120/demo/index.html) · [Nine-page backup](../defense_20261120/demo/DEFENSE_BACKUP.pdf) · [Current browser verification](../defense_20261120/demo_verification.json)
- [Reproduction and source records](RESULTS_AND_REPRODUCTION.md) · [Course checklist](HANDOFF_CHECKLIST.md)

## Final handoff, 29 November 2026

The final report uses the group-selected merged report's content, figure, tables and evidence links. Its eight-page layout uses 10.25 pt body type with 20.5 pt baseline spacing. The original compact handoff is in [Git history](https://github.com/PeiQi302035/aiaa4051-project12/blob/0597bd79f5bea3337be093d25afa88fbf0ceb0f3/reports/submission_20261120/COURSE_REPORT_FINAL.pdf). The report's evidence links point to commit `2296714`.

## Literature and format edition, 27 November 2026

The 27 November edition had eight pages including references, with double-spaced prose, tables and reference entries. Ten primary-source references support the positioning and method. The report names Peidong Wang (50025488), Shing Yuet ZHANG (50030108) and Qibo Cai (50026717), includes the team-confirmed contribution allocation, and acknowledges AI assistance. The A1 poster uses the same author order and reference numbering. [Source and claim ledger](../../docs/literature_sources.json)

This edition changes writing and rendering, not frozen experiments or raw grades. The earlier release-acceptance paragraph below describes its historical snapshot.

## Acceptance commands

Run from the root of a clean checkout. Fetch the pinned GroupMemBench commit `461f00c3e8a1a4a3a2ed5814b729014502c4702f` and use the documented Python dependencies. The replay uses archived outputs and needs neither model weights nor a running inference service.

```bash
bash scripts/fetch_upstream.sh
PYTHONPATH=src python -B -m unittest discover -s tests -q
python -B reports/submission_20261120/verify_saved_results.py
release_audit=$(mktemp -d)
python -B scripts/verify_date_answers.py --output-dir "$release_audit/formal"
python -B scripts/verify_date_answers.py \
  --run-dir results/healthcare_date_validation_20261121 --output-dir "$release_audit/healthcare"
python -B reports/submission_20261120/render_report.py --check
python -B reports/defense_20261120/build_demo.py
node reports/defense_20261120/verify_demo.cjs
```

ReportLab is required for the PDF renderers. Chrome and Playwright are required for the automated browser check. The browser check opens a copy of `index.html` in an offline context. [Browser and backup instructions](../defense_20261120/README.md)

## Acceptance results

The initial staged tree was exported to a clean directory, and the pinned upstream was fetched there. The replay used the existing Python 3.12 dependencies and imported project code from the clean checkout. All 32 tests passed. The original counts, both regenerated date summaries, and both per-question audits matched the archived files. The regenerated report PDF, poster PDF, workflow SVG and HTML matched byte for byte. The regenerated backup PDF had identical extracted page text. All three PDF layouts were inspected. Offline Chrome passed the initial six-chapter navigation, filtering and evidence checks with zero remote requests. No model weights or inference were used for this acceptance pass.

The current demonstration adds a seventh chapter and a ninth backup page for the development replay. Its scores and answer pair are checked against the reconciled archive by the offline browser test.

- Formal automated E5 comparison, 84/299 to 111/299. Forty-four gains, 17 losses. Paired difference +9.03 percentage points, 95% CI [+4.01, +14.05]. The calendar-only check was 23/63 to 36/63.
- Frozen Healthcare comparison, 40/130 to 50/130 under the same automated judge. Paired difference +7.69 points, 95% CI [-0.77, +16.15]. Temporal scores improved from 8/37 to 16/37 and abstention fell from 12/19 to 10/19. Calendar-only matching moved from 9/31 to 16/31.
- C remains a development diagnostic. The primary 88 questions scored 34/88 and 35/88. Codex evidence review of the formal set covered 69 questions and 138 answers, with nine unresolved questions. Independent human review is optional and has no recorded verdicts.

## Course and correspondence status

The overall assessment sheet specifies a group poster, a group report and an individual code interview. The course checklist records a maximum of eight pages and double spacing. The author names, student IDs and contribution allocation have been confirmed. Poster or presentation specifications, whether HTML can substitute for slides, the submission portal and deadline, and interview arrangements still need course-level confirmation. Projection on the classroom device needs an in-person check.

The course submission is pending confirmation of the course requirements. The previously prepared email to project manager Jindong Li is an unsent draft from an earlier report edition.
