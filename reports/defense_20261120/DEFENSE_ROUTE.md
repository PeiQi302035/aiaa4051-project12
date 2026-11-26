# Project 12 Presentation Running Order

Download and open [index.html](demo/index.html) locally. Use **Presentation mode** or press P, then use the arrow keys to navigate. The [nine-page backup PDF](demo/DEFENSE_BACKUP.pdf) follows the same order. Page 4 shows the date check and Healthcare comparison, pages 5 to 7 show the three backfill cases, and page 8 shows the development replay.

[Full English defense script with timings and handoffs](OFFLINE_DEFENSE_SCRIPT.md)

| Speaker | Open or show | Explain |
| --- | --- | --- |
| 1 · About 70 s | Problem and Method. Show the original Procurement message, switch to annotation and expand both recorded answers. | Both E5 conditions retrieve the same messages. Msg_17526 was posted on July 27 and asks for the vendor pack by Tuesday EOD. Annotation resolves July 29 and the answer moves from the posting date to the deadline. |
| 2 · About 80 s | Results and Checks. Present Overall, then open the Procurement date check and show the separate Healthcare table. | The formal automated score rises from 84/299 to 111/299 (+9.03 points, paired 95% interval [4.01, 14.05]). AI review covered 61 disagreements and eight sampled agreements. The date check keeps 63 questions with two parsed dates. Healthcare uses 130 other questions. The same judge scores 40/130 and 50/130, with an interval spanning zero. |
| 3 · About 120 s | Cases, Dev Replay and Conclusion. | Removing Msg_1926 lost the order. Adding Msg_19653 brought in the feedback schema, but the answer still chose pilot flow. On Dev Replay, point out that three grades changed after the model gave different answers to identical requests. Version cues tied the shared-pool control originally, and the replay paired interval includes zero. The formal date comparison supports keeping E5 plus dates. |

If asked why the two development runs disagree, open the v1 UI case. The original and replayed version answers both put log-only states into the UI, but the automatic judge accepted only the replay. Across the archive, 354 identical judge requests had the same labels. [Development replay reconciliation](../../results/event_memory_closeout_20261125/reconciliation_20261126/RECONCILIATION.md)

If asked about the 299-question score, distinguish the original automated numbers from the selected evidence review. The audit confirmed 24 substantive gains and eight regressions, with nine reviewed questions containing an unresolved answer.

Rehearse on the classroom display and check the group byline and print settings before submission. [Poster](../submission_20261120/POSTER_FINAL.pdf) · [Report](../submission_20261120/COURSE_REPORT_FINAL.pdf) · [Poster script](../submission_20261120/DEFENSE_SCRIPT.md)
