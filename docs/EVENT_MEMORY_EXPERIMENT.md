# Event and version retrieval experiment

This experiment extends the existing E5 plus date-annotation baseline. It uses only development questions. Its purpose is to test whether question-conditioned scope expansion and version cues recover useful updates without displacing necessary evidence.

## Completed local development run

The full run is `results/event_memory_v1_dev128_20261123`. The pinned Qwen3-4B 4-bit model ran successfully on this Mac using MLX. The weights were checked against the official SHA-256 before loading. All three conditions have 128 exported predictions, with no unclear judge parses or truncated answers. Identical requests reuse verified archived observations; there were 46 new answer calls and 45 new judge calls, taking about 616 request-seconds in total.

| Condition | Automatic correct / total | Knowledge-update correct / total | Gains / losses versus baseline |
| --- | --- | --- | --- |
| dense_inline | 48 / 128 (37.50%) | 7 / 21 | — |
| event_pool | 49 / 128 (38.28%) | 8 / 21 | 2 / 1 |
| event_version | 49 / 128 (38.28%) | 7 / 21 | 3 / 2 |

Both full interventions gain only one question (+0.78 percentage points). Their descriptive paired 95% intervals include zero; the version score itself ties the shared-pool control overall. These are design/development results from one generation seed, not a fresh test-set estimate. Keep the original baseline as the established pipeline and this version as an experimental comparison.

`ai_output_audit.json` separately reviews all six questions whose automatic labels differ across conditions, plus two previously selected evidence probes. This is an AI review, not human adjudication, and it does not overwrite raw scores. It flags the template-structure gain in C and named-UI-state gain in B as unconfirmed: those answers still omit or contradict important reference facets despite being graded correct. Other cases show a real team-list correction, a partially improved convention-tagging answer, a dropped anti-freeze passage, and a compliance answer that loses required legal details even though its supporting message remains rank 1.

The next experiment should address those observed failures before a weight sweep: distinguish action-level events from broad phase names; retain explicit old/new decisions and their conditions; and test a separately controlled evidence-first answer format that preserves action, owner, scope, conditions and source IDs. Build an independently checked development evidence sample to distinguish missing candidates from missed selection and synthesis. Any new variant needs a fresh frozen run, and automatic gains need human review where judge decisions are inconsistent.

## Conditions

| Condition | Candidate pool and selection |
| --- | --- |
| dense_inline | Original archived E5 Top 10, with the unchanged date annotator |
| event_pool | E5 candidates plus scoped lexical and reply candidates, selected using normalized content RRF |
| event_version | Exactly the same pool and content scores as event_pool, with additional question-match, revision, commitment, proposal and bounded recency scores |

All conditions retain ten messages. The first five E5 messages are protected. Candidate pools contain 100 messages; at most 20 E5 tail candidates can be replaced during expansion. Both new conditions share the same diversity penalty. Non-update queries retain the original E5 order in both conditions.

Scope expansion matches original and revision phase names, explicit topics, or events supported by at least two retrieved anchors. It interleaves scoped BM25, update-bearing messages, reply neighbors and global BM25 candidates. A version bonus requires an anchored event and object match. BM25 receives the original question and asking user only. References, benchmark categories and synthetic flags never enter the selector; categories are used outside it for sampling and reporting.

Version cues are lexical hypotheses, not an authoritative event graph. A message is not declared true or superseding another solely because it is newer. Relevant proposals and confirmations remain distinguishable in traces. This first version does not implement entailment, full action-level event clustering, or automatic conflict adjudication.

## Run locally

Use Python 3.12. From the project root:

```bash
python3 scripts/setup_event_environment.py --fetch-data
.venv-event/bin/python -B -m unittest discover -s tests -q
.venv-event/bin/python -B scripts/run_event_memory.py prepare --run-dir results/event_memory_v1_pilot36
.venv-event/bin/python -B scripts/run_event_memory.py verify --run-dir results/event_memory_v1_pilot36
.venv-event/bin/python -B scripts/run_event_memory.py summarize --run-dir results/event_memory_v1_pilot36
```

This lightweight stage reuses archived E5 Top 100 candidates; it requires no E5 weights or model server. Upstream data is pinned by commit and checked against the existing dataset manifest in the test suite. The original experiment source files and outputs remain unchanged.

The pilot includes all 21 development knowledge-update questions and three questions from each other type, selected with seed 20261123. Its aggregate score is not a representative estimate of benchmark accuracy. `--full-dev` prepares all 128 development questions instead. Existing run directories are never overwritten.

With the fixed tokenizer downloaded, check exact baseline replay and new request counts without loading weights:

```bash
.venv-event/bin/python -B scripts/plan_event_memory.py --run-dir results/event_memory_v1_pilot36
```

## Optional answering on Apple Silicon

The original Qwen3-4B 4-bit revision, non-thinking mode, temperature, role-specific question seeds, answer budget and judge budget are retained. The model server is loopback-only. Its environment is separate from the client:

```bash
python3 scripts/setup_event_environment.py --mlx
# Download the fixed revision with the hf CLI, or use the existing pinned helper.
.venv-mlx/bin/python scripts/download_quantized.py
python3 scripts/manage_mlx_server.py start
python3 scripts/manage_mlx_server.py status
.venv-event/bin/python -B scripts/run_event_memory.py qa --run-dir results/event_memory_v1_pilot36
```

Wait until server status reports `ready: true` before QA. The notebook provides equivalent cells. It defaults to retrieval and inspection; model downloading and QA are explicit switches. Its default inference backend is the local macOS MLX server. A different model/backend requires a separately recorded protocol and a newly generated baseline.

QA resumes through a transactional SQLite cache. Baseline observations are reused only after reconstructing every answer and judge request and matching their archived hashes. Source changes after preparation invalidate a run; prepare a fresh directory rather than editing a frozen manifest. Actual new work and replay-equivalent condition costs are reported separately. A model override is rejected in this first runner to avoid silently mixing old and new backbones.

## Inspect outputs

- `manifest.json`: frozen source/input hashes, question selection, protocol and stage.
- `retrieval_*.jsonl`: the actual ten annotated messages sent to the answering model.
- `selection_traces.jsonl`: shared pools, dropped E5 tail candidates, lexical scores, cue features and final choices.
- `qa_*.jsonl`: original model answers, judge observations, exact request keys and costs after QA completes.
- `paired_review.jsonl`: paired answers, references and a blank human-review field.
- `summary.json`: retrieval changes, per-type automatic results, gains/losses, descriptive paired intervals and resources.
- `ai_output_audit.json`: separate post-hoc AI assessment of every score-discordant case and two evidence probes; raw labels are preserved.

Ten messages and the model's maximum context/output limits are fixed. Selected message lengths can differ; logical input token totals must therefore be compared, not assumed identical. The generator performs no silent context truncation.

## Evaluate known evidence separately

`scripts/evaluate_event_evidence.py` reads post-hoc annotations only; labels never enter retrieval or generation. A case contains `uid` and `support_groups`: messages within one group are alternative witnesses, while separate groups describe different known facets. Declare `reviewer_type` as `AI` or `human` and state how cases were sampled.

```bash
.venv-event/bin/python -B scripts/evaluate_event_evidence.py \
  --run-dir results/event_memory_v1_dev128_20261123 \
  --labels results/event_memory_v1_dev128_20261123/known_support_ai.json
```

The provided two-case AI file is a purposive spot-check, not human ground truth or a population recall sample. One case recovers existing E5 rank-13 evidence; another still misses a known update from all candidate pools. Candidate coverage and final-context coverage are reported separately. Missing a listed message does not prove the absence of every possible supporting passage.

## Decide whether the method helped

First verify candidate and final-context coverage on manually checked development evidence. Compare C against B to study version scoring on the same pool, and B against A to study the whole expansion/content-selection bundle. Compare C against A for the complete intervention. Avoid attributing every B-versus-A change solely to new candidates: its content fusion also differs from E5.

Inspect improvements and regressions, especially lost ordering conditions, proposal-versus-decision confusion, and abstention. Supporting-message lists may be incomplete, so a missed listed ID is not proof that no supporting evidence was retrieved. Automatic judge scores remain distinct from human evidence judgments. No original 299-question held-out or Healthcare question is used in this runner.

The 36-question pilot is for method development. Expand promising comparisons to all 128 development questions, repeat seeds where needed, and freeze the design before using a new, previously unused evaluation set. Do not claim that a changed method's result on the already-inspected 299 questions is an untouched test.
