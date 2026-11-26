# Event and version retrieval closeout

This is a local replay of the method committed as `74f1aef` on the 128 Finance and Technology development questions. The teammate’s original per-question run was unavailable when the replay was prepared. This archive preserves its own raw answers, grades and retrieval traces. It does not include the formal or Healthcare questions.

## Paired automatic results

| Condition | Overall | Knowledge update | Paired change vs. A, pp | 95% paired interval, pp | Gains / losses vs. A |
| --- | ---: | ---: | ---: | --- | ---: |
| A · dense_inline | 48/128 | 7/21 | — | — | — |
| B · event_pool | 47/128 | 6/21 | -0.78 | [-2.34, +0.00] | 0 / 1 |
| V · event_version | 50/128 | 8/21 | +1.56 | [-2.34, +5.47] | 4 / 2 |

V versus B on the same expanded candidate pool had four gains and one loss (+2.34 points, 95% paired interval [-0.78, +6.25]). The intervals are descriptive resampling estimates on development questions.

The teammate's [original archive](reconciliation_20261126/original/summary.json) verifies 48/128, 49/128 and 49/128 overall and 7/21, 8/21 and 7/21 on knowledge updates. The replay agrees on the archived A baseline. B is two answers lower and V one higher overall. The two runs used byte-identical retrieval inputs and all 384 answer requests matched. Three grades changed after the model generated different answer text. [Paired run reconciliation](reconciliation_20261126/RECONCILIATION.md)

On 26 November, we checked the teammate-supplied `event_memory_v1.json.zip`. Its configuration is byte-identical to [`configs/event_memory_v1.json`](../../configs/event_memory_v1.json) and matches the source hash in the replay manifest (`37e2196a46b735de66344883fc363385c52c60c3ceb3975f00c8b0383af401ff`). The subsequently supplied full run archive allowed the request-level reconciliation above.

The default decoder, answer prompt, judge and date annotator were fixed. The preflight reconstructed all 128 baseline answer/judge pairs exactly. 46 new answers and 45 new judge calls were required.

## AI evidence review

Codex AI reviewed all 6 questions with differing automatic labels, plus 2 prespecified evidence probes with uniform labels. The probes come from the earlier development evidence-rank audit. The selection is targeted. No human verdict was collected and no automatic label was changed.

A = E5 plus dates. B = shared expanded pool and content fusion. V = the same pool with version weight. A lists E5 rank. B/V pool position is an insertion position in the shared 100-message pool. Top 10 entries give positions in the actual model input. A dash means the listed message was absent from that stage. These are checks of known support, and other evidence can exist.

Of V's four automatic gains over A, one fully answers the question under evidence review (the pressure-test team list), two are partial (template structure and convention tagging), and one is incorrect (the named v1 UI states). Of the two automatic losses, one is a supported-to-incorrect regression (holdings metadata); the other exchanges a partial, automatically accepted answer for an incorrect one (release freeze). The probes isolate two retrieval outcomes: an update moved from the original pool to the final inputs in the triage case, and expansion found the conditional merge message but left it outside both new Top 10 lists. The reviewed errors span candidate recall, selection, answer synthesis and automatic grading. We keep the event method as a development diagnostic and retain E5 plus dates for the formal results. A prompt-only follow-up would need a larger fixed set where complete version evidence is present in the context.

| UID | Auto A / B / V | Codex AI A / B / V | Where the error occurs |
| --- | --- | --- | --- |
| `Finance/knowledge_update/knowledge_update_9` | Right / Right / Wrong | Supported / Supported / Incorrect · mixes policies | Synthesis regression. Msg_7010 remains #1 in all three inputs. V drops the legal rationale and exception status and adds a separate centralized stamping policy from Msg_17711 and related messages. |
| `Finance/user_implicit/user_implicit_1` | Wrong / Wrong / Right | Incorrect · omits Analytics / Incorrect · includes extra teams / Supported | Genuine gain in answer use. Msg_20416 is #4 throughout. A omits Analytics, B adds Sustainability and Portfolio, and V returns exactly the four teams. |
| `Technology/knowledge_update/knowledge_update_10` | Wrong / Wrong / Right | Incorrect / Incorrect / Partial · judge over-accepts | Candidate recall gap and judge over-acceptance. Msg_4334 is outside all three pools. The accepted V answer omits the locked fixed fields and stable shapes, the late content allowance and the binding/fetch fix. |
| `Technology/knowledge_update/knowledge_update_27` | Right / Wrong / Wrong | Partial · judge over-accepts / Incorrect · omits copy-only scope / Incorrect · omits copy-only scope | B and V displace A's anti-freeze passage Msg_3829 at #9. The complete update Msg_4703 is outside all three pools. A retains the hold but misses the UX-copy exception, so its accepted grade is too generous. |
| `Technology/knowledge_update/knowledge_update_3` | Wrong / Wrong / Right | Incorrect · old rule / Partial · conflicting rules / Partial · judge over-accepts | All contexts retain the new decision at #3. V adds a confirmation at #8 and gives the scoped update and deferral condition, yet also tells QA to hold convention tags until the old engineering split. This is a partial improvement with a material contradiction. |
| `Technology/knowledge_update/knowledge_update_5` | Wrong / Wrong / Right | Incorrect · internally inconsistent / Incorrect · named UI badges / Incorrect · judge over-accepts | All three retain Msg_5030 at #3. V asserts named UI handling despite the logs-only rule and misses the generic badge and v1.1 deferral. The original archive confirms that B was accepted then. In the replay, only V was accepted. |
| `Finance/knowledge_update/knowledge_update_22` | Right / Right / Right | Partial / Partial · richer scope / Partial | Known evidence moved from E5 rank 18 to B #9 and V #6, while a shorter confirmation was already present in all inputs. All three automated labels agree. Missing or paraphrased conditions still distinguish the answers. |
| `Finance/knowledge_update/knowledge_update_30` | Wrong / Wrong / Wrong | Incorrect / Incorrect / Incorrect | Expansion finds Msg_3163 at shared-pool position #86 but neither reranker selects it for Top 10. All answers miss the conditional merge before Finance approval of the rerun. |

### Finance/knowledge_update/knowledge_update_9

What is the current approach for stamping compliance metadata on holdings?

Reference: Instead, stamp those three fields only on holdings that affect disclosures, labels, or controls, and add decision log entries with legal rationale and exception status for anything borderline or unresolved.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_7010 (direct revision) | “on holdings affecting disclosures, labels, or controls” | #1 | #1 | #1 / #1 / #1 |
| Msg_17711 (competing policy in the context) | “Legal stamps owner, expiry, and clause citation in one record” | #2 | #2 | #2 / #2 / #2 |

- **A · Supported.** The current approach for stamping compliance metadata on holdings involves stamping interpretation date, source version, and decision owner only on holdings affecting disclosures, labels, or controls, with decision log entries for borderline or unresolved cases including legal rationale and exception status.
- **B · Supported.** The current approach for stamping compliance metadata on holdings involves stamping interpretation date, source version, and decision owner only on holdings affecting disclosures, labels, or controls. For borderline or unresolved cases, a decision log entry with legal rationale and exception status is added.
- **V · Incorrect · mixes policies.** The current approach for stamping compliance metadata on holdings involves stamping interpretation date, source version, and decision owner only on holdings affecting disclosures, labels, or controls, with decision log entries for borderline or unresolved cases. Legal stamps owner, expiry, and clause citation in one record, and Compliance holds the exception log. Metadata is stamped in a centralized record, with a sweep to ensure consistency and defensibility.

### Finance/user_implicit/user_implicit_1

Which teams am I asking to pressure-test the current assumptions for the decision criteria in the Risk: Misalignment with Sustainability Targets phase?

Reference: Finance, ESG, Ops, and Analytics are being asked to pressure-test the current assumptions against the spec.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_20416 (direct request) | “I’m asking Finance, ESG, Ops, and Analytics to pressure-test the current assumptions” | #4 | #4 | #4 / #4 / #4 |

- **A · Incorrect · omits Analytics.** Finance, ESG, and Operations.
- **B · Incorrect · includes extra teams.** Finance, ESG, Ops, Analytics, Sustainability, Portfolio
- **V · Supported.** Finance, ESG, Operations, and Analytics

### Technology/knowledge_update/knowledge_update_10

What is the current approach for handling the template structure in the report generation engine?

Reference: Instead of freezing the whole template, lock only the fixed fields and conditional shapes that are proven stable, while allowing late content changes in the remaining sections and targeting the identified binding/fetch hotspots directly.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_4334 (direct revision) | “freeze fixed fields + proven-stable conditional shapes” | — | — | — / — / — |

- **A · Incorrect.** The current approach for handling the template structure in the report generation engine involves a balance between structural flexibility and stability. The team is considering a guarded schema with explicit extension points to reduce downstream surprises while allowing for flexibility. They are also evaluating the need for role-specific summaries versus a broader layout. The decision is pending final alignment on these details before proceeding.
- **B · Incorrect.** The current approach for handling the template structure in the report generation engine involves a balance between maintaining a structured template schema and allowing for some flexibility, with a focus on ensuring that the report generation engine can handle the complexity of real data and edge cases. The team is leaning towards a "guarded schema with explicit extension points" to reduce downstream surprises without slowing down the development process.
- **V · Partial · judge over-accepts.** The current approach for handling the template structure in the report generation engine involves a balance between flexibility and structural constraints, with a leaning towards a guarded schema with explicit extension points to reduce downstream surprises while allowing for controlled changes.

### Technology/knowledge_update/knowledge_update_27

What is the team's current approach to freezing the release sequence?

Reference: Instead of freezing the gate order now, keep the sequence open and only freeze the UX copy until the dependency window and rollback decision point are explicitly confirmed in-thread.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_4703 (complete revision) | “hold the sequence open and only lock the UX copy until the rollback point and dependency window are confirmed” | — | — | — / — / — |
| Msg_3829 (partly corroborating anti-freeze passage) | “We should not freeze the sequence yet” | #9 | #9 | #9 / — / — |

- **A · Partial · judge over-accepts.** The team's current approach to freezing the release sequence involves confirming the exact version and rollback ownership from @Platform and @QA, along with validation from @Infra and @ReleaseEngineering on environment constraints and fallback behavior. The sequence is held open until these confirmations are in-thread and the gate order is explicit.
- **B · Incorrect · omits copy-only scope.** The team's current approach to freezing the release sequence involves confirming QA's test window and hard blockers, Infra's environment constraints, and explicit confirmations from Platform and QA on deployment sequence and rollback ownership, along with SRE and CI/CD confirmations on rollback timing and promotion behavior, before locking the sequence.
- **V · Incorrect · omits copy-only scope.** The team's current approach to freezing the release sequence involves confirming QA's test window and hard blockers by Friday (2025-07-18), Infra's environment constraints, and explicit confirmation from Platform and QA on deployment sequence and rollback ownership. The release sequence is to be frozen once these confirmations are received, with specific deadlines for each task.

### Technology/knowledge_update/knowledge_update_3

What is the current plan for handling convention tagging in the QA process?

Reference: Move convention tagging into the primary QA checklist for the flagged rule family only, while keeping broader channel-wide convention tagging deferred until recall stabilizes.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_4055 (direct update) | “keep broader channel-wide convention tagging deferred until recall stabilizes” | #3 | #3 | #3 / #3 / #3 |
| Msg_5251 (later confirmation) | “Convention becomes a primary signal for that flagged family only” | #38 | #38 | — / — / #8 |

- **A · Incorrect · old rule.** The current plan is to hold convention tags until the matcher versus parser-path split lands, with QA keeping file-level examples and severity as metadata and engineering returning the split by rule family and failure mode first.
- **B · Partial · conflicting rules.** The current plan is to hold convention tags until the matcher versus parser-path split lands, with QA focusing on file-level examples and severity as metadata. Once the split lands, QA will reattach convention and severity metadata. Additionally, convention tagging is being moved into the primary QA checklist for the affected rule family.
- **V · Partial · judge over-accepts.** The current plan is to hold convention tags until the matcher versus parser-path split lands, with QA focusing on file-level examples and severity as metadata. Once the split lands, QA can reattach convention and severity metadata. Convention tagging is also being moved into the primary QA checklist for the affected rule family, while broader channel-wide convention tagging is deferred until recall stabilizes.

### Technology/knowledge_update/knowledge_update_5

What is the current plan for handling `missing_location` and `needs_triage` in v1?

Reference: Freeze v1 with `missing_location` and `needs_triage` in logs only, keep the reviewer UI to a single generic low-confidence badge, and defer explicit UI surfacing until v1.1 after the audit-field and reviewer-behavior questions are validated.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_5030 (direct v1 revision) | “reviewer UI gets one generic low-confidence badge” | #3 | #3 | #3 / #3 / #3 |
| Msg_4434 (earlier design question, not a final decision) | “For audit and eval, logs are mandatory” | #29 | #29 | — / #7 / — |

- **A · Incorrect · internally inconsistent.** The current plan for handling `missing_location` and `needs_triage` in v1 is to treat them as UI badges only, with no explicit UI surfacing. They will be present in logs but not in the reviewer UI, and the v1 scope is frozen with the final copy locked for the July 28 handoff.
- **B · Incorrect · named UI badges.** The current plan for handling `missing_location` and `needs_triage` in v1 is to treat them as UI badges only and include them in logs, with no extra workflow polish.
- **V · Incorrect · judge over-accepts.** The current plan for handling `missing_location` and `needs_triage` in v1 is to treat them as UI badges only and in logs, with no extra workflow polish. The UI contract is frozen as minimal, and these states are part of the v1 contract with explicit handling in UI and logs.

### Finance/knowledge_update/knowledge_update_22

What is the current approach for first-pass triage in the pilot process?

Reference: Move to a joint Ops/Support first-pass triage for anything touching handoffs, training effort, or coverage, with Product still only pulled in for scope changes or unresolved tradeoffs.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_5454 (complete update) | “for anything touching handoffs, training effort, or coverage” | #18 | #18 | — / #9 / #6 |
| Msg_5476 (partial confirmation) | “Ops + Support first-pass triage” | #6 | #6 | #6 / #6 / #7 |

- **A · Partial.** The current approach for first-pass triage in the pilot process involves Ops and Support owning the initial triage, with only scope changes or pilot-signal risks routed to Product for sign-off. This ensures that the team can focus on critical issues while maintaining a clear lane for the July 18 deadline.
- **B · Partial · richer scope.** The current approach for first-pass triage in the pilot process involves Ops and Support owning the initial triage, with Product only stepping in for scope changes or exceptions that could affect the pilot signal. This ensures efficient decision-making and keeps the workflow moving, with specific emphasis on catching issues related to training readiness, handoff timing, and support coverage before the July 18 deadline.
- **V · Partial.** Ops and Support take the lead in first-pass triage, with Product only stepping in for scope changes or unresolved tradeoffs

### Finance/knowledge_update/knowledge_update_30

What is the current approach for handling merges when Finance signoff is pending?

Reference: Instead of blocking the merge until live Finance signoff, proceed with a conditional merge into the branch using the frozen contract and archived lineage snapshot, then require Finance to approve the rerun results before release.

| Known message | Excerpt | A pool | B/V pool | A/B/V Top 10 |
| --- | --- | ---: | ---: | --- |
| Msg_3163 (direct update) | “conditional merge into the branch, validate the diff against the frozen snapshot” | — | #86 | — / — / — |

- **A · Incorrect.** The current approach for handling merges when Finance signoff is pending involves freezing the current mappings and handling exceptions through a controlled process, such as a delta log or bounded exception list, to avoid carrying known defects into operations. This approach is supported by multiple team members' discussions in the retrieved passages.
- **B · Incorrect.** The current approach for handling merges when Finance signoff is pending involves freezing the current mappings and handling exceptions through a controlled process, with Finance sign-off being considered as part of this process.
- **V · Incorrect.** The current approach for handling merges when Finance signoff is pending involves freezing the current mappings and handling exceptions through a controlled process, with Finance sign-off being considered as part of this process.

## Run records

[Manifest](manifest.json) · [Summary](summary.json) · [QA A](qa_dense_inline.jsonl) · [QA B](qa_event_pool.jsonl) · [QA V](qa_event_version.jsonl) · [Selection traces](selection_traces.jsonl) · [AI review JSON](ai_evidence_review.json) · [Known support](known_support_ai.json) · [Coverage metrics](evidence_metrics.json)
