# Code2Everything v0.3

The [v0.3.1 challenge](harbor-v031.md) retains the eight Cut tasks from this version and adds three new jobs per device. This page describes the earlier calibration set.

Use [v0.2](harbor.md) for the 234-task baseline. The v0.3 challenge asks how well a single program can carry a device model through corrections, optimization and media production. Version 0.3 has its own task IDs, inputs, scorer and archive. The v0.2 commands and denominators stay unchanged.

## Design

Each original synthetic device has a state transition rule and produces one cue per tick. Each mechanism generates three independent prompts. See the [taxonomy](../data/v0.3/taxonomy.json), [seed records](../data/v0.3/seeds.jsonl), [queries](../data/v0.3/queries.jsonl) and [rubrics](../data/v0.3/rubrics.jsonl).

| Job | What the submitted program does | Largest test | Evidence |
| --- | --- | --- | --- |
| Replay | Reconstruct a stateful device after an ordered sequence of retroactive overwrites, including repeated edits and no-ops | 768 ticks and 40 corrections | Original and final cue streams plus first and last effect, count and signed change for every edit |
| Cut | Recover a binary panel, plan a non-overlapping edit with transition charges and solve counterfactuals | 18,000 ticks, 18,000 forced starts, 18,000 outages and 36,000 excerpts | Canonical schedule and exact optimum, multiplicity and first two airtime moments for each optimization |
| Studio | Recover a ternary panel, budget a three-voice performance, select ranked alternative schedules and render the chosen one | 192 ticks, 64 budget and rank requests, 51,200 stereo frames | Optimal starts, profile reports, decoded RGB pixels and PCM samples on a common clock |

For example, a cut window can exclude the end of a long cue. A local outage can still allow an earlier cue to play through it. Those two edits require different feasible sets. In Studio, an alternative equipment budget can change which cues are worth selecting. Video and audio must both match the first optimal schedule under the original budgets.

The panel jobs require system identification. A program observes two unordered sets of calibration points. It infers an unknown affine map over binary or ternary digits and applies it at tick addresses. A digest lets a solver confirm the map even when two markers have symmetric roles. The boundary case bypasses the panel so the downstream program can be inspected separately.

The four matched cases supply 760 binary or 1,200 ternary markers. In the long case all Cut tasks and three quarters of Studio tasks switch to a compact binary panel with only 38 markers and six erroneous readings. The remaining Studio tasks keep 1,200 ternary markers with a single replacement. Within each split, sort the seed strings and use ranks 1, 5, 9 and so on for this dense Studio condition. Replay has no panel. Always report job, panel condition and input breakdowns because both advanced jobs depend on registration.

## Splits and difficulty

| Split | Mechanisms | Programs | Input executions | Use |
| --- | ---: | ---: | ---: | --- |
| Development | 8 | 24 | 144 | Inspect, debug and calibrate |
| Private evaluation | 4 | 12 | 72 | One evaluation after locking development |

Split by device implementation before instantiating jobs. The four evaluation devices have separately authored state transitions, descriptions and seeds. They share the job contracts, panel types and scorer with development. At inference time the task describes its own device. The model must identify each non-bypassed panel from observations. The evaluation measures transfer to unseen device rules within these three job types.

The calibration target is a 30–50% task pass rate for GPT‑6.3 Astra, one response at medium reasoning effort with no tools. Supply only the task instruction and a request for raw Python source. Never send an example solution, evaluator files, hashes from the tests, or another task's conversation. Store each first answer before scoring and reuse it only for a byte-identical prompt under the same protocol. Retry only requests for which no answer was captured and disclose any transport losses. Results from an interactive Harbor agent with shell access need their own label.

Use development results to change task design. Freeze both manifests, the model settings and the scoring rule before running evaluation. A private task moves the evaluation rate by 8.33 percentage points. The three jobs on one device share rules. Treat this small holdout as a pilot, show counts and avoid treating 72 executions as 72 independent model attempts. If the evaluation falls outside the target, report that and reserve new mechanisms for the next validation.

## Build and check

Use Python 3.11+ and the dependencies pinned in `environment/requirements.txt`. The execution image uses Python 3.11. From the repository root run the following commands.

```sh
make setup
make harbor-v03
make harbor-v03-check
make harbor-v03-controls
```

The builder writes `output/harbor-v03/code2everything-v0.3.zip`, its extracted contents, a SHA-256 manifest, and the public catalog. It rebuilds expected artifacts from the reference code. `harbor-v03-check` checks regeneration, small-instance enumerations, ties, count saturation, independent pixel and sample calculations, split membership, input isolation and package structure. The controls require Docker. The oracle must pass everything. Blank source earns zero. A reference forced to use nominal settings must pass the base case and fail the full task.

With Harbor 0.28.0 and Docker, use the extracted development package directly.

```sh
harbor lint --select ALL output/harbor-v03/tasks/*
harbor run -p output/harbor-v03/tasks -a oracle -n 2
```

Keep the full archive on the evaluator side. Each agent receives its own instruction and environment, including `example.json` and `smoke.py`. Harbor transfers only `/app/main.py` to a separate verifier environment. The verifier uses fresh working directories, an unprivileged user, and a 20-second wall limit per input. The container has one CPU, 1 GiB RAM and no network. Treat reference archives as trusted evaluator inputs.

## Score a frozen batch

Place exactly one raw Python file per task in `runs/my-run/submissions/<task-id>.py`. Run the offline scorer and summarizer below. Use a new directory when the manifest or any answer changes.

```sh
.venv/bin/python -B -m benchmark.v03.grade --run runs/my-run --workers 2
.venv/bin/python -B -m benchmark.v03.report --run runs/my-run
```

The batch grader invokes each packaged test script in a separate Docker container. All six inputs use the same submitted bytes. The first four form a matched grid with nominal parameters, gain alone, gap alone and both changes. Stress and boundary use fresh inputs. Every required named check is binary. The Harbor reward averages check fractions across the six inputs. **Pass@1** counts tasks where every check on all six inputs passed. The denominator includes invalid source, wrong output, runtime failures and timeouts. A missing submission stops the summary. The summarizer checks source and manifest digests and writes `summary.json` with per-job, per-family and per-input counts.

## Run one panel condition

For a focused development run, use `python3 -B -m benchmark.v03.subset --tier sparse` after building the full archive. This writes `output/code2everything-v0.3-dev-sparse.zip` with all 14 development tasks tagged `sparse`. Each task is byte-identical to its parent. The subset manifest links to the original manifest by digest. The other choices are `dense` (2 tasks) and `bypass` (8 tasks). These diagnostic subsets overlap the full set. Report their scores separately and retain the full denominator for the primary result.

## Private evaluation

Private source modules and the resulting package stay under the Git-ignored `runs/v03-private/`. The public builder works without this directory. Only the [manifest digest](../data/v0.3/holdout.sha256) is shared. The private audit checks the digest against the locked archive manifest. On the designated evaluation machine only, build and audit with the following commands.

```sh
.venv/bin/python -B -m benchmark.v03.build --private
.venv/bin/python -B -m benchmark.v03.check --private
.venv/bin/python -B -m benchmark.v03.grade --private --run runs/my-eval
.venv/bin/python -B -m benchmark.v03.report --private --run runs/my-eval
```

Keep the private archive, submissions, run evidence and scores local. Do not combine development and private results into an estimate of generalization. The public catalog and archive contain development tasks only.
