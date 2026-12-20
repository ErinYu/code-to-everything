# Code2Everything v0.5 · Restore an audiovisual rack

A venue has lost the configuration of a programmable rack. Its engineers recorded several chains of devices together. Can a solver recover the individual boards well enough to use them alone, in another order and with different inputs?

[Harbor development bundle](../output/harbor-v05/code2everything-v0.5.zip?raw=1) · [Taxonomy](../data/v0.5/taxonomy.json) · [Synthetic seeds](../data/v0.5/seeds.jsonl) · [Queries](../data/v0.5/queries.jsonl) · [Rubrics](../data/v0.5/rubrics.jsonl) · [Panel commitment](../data/v0.5/holdout.json) · [Per-episode outcomes](../data/v0.5/outcomes.csv) · [Action diagnostics](../data/v0.5/actions.csv) · [DeepSeek budget probe](../data/v0.5/budget.csv) · [Development pilots](../data/v0.5/pilots.csv)

## What a solver sees

The solver gets one instruction, a PNG, a stereo WAV, two short JSON files and a public Python reader and simulator. A loop has eleven ticks. Each tick contains a 4 × 4 RGB tile and eight stereo sample pairs. The reader exposes the 48 visual and 16 audio channels as integer arrays. An audio signal can drive a pixel, and a color component can become sound. This tests symbolic reasoning over aligned media. It does not measure natural-image understanding or speech recognition.

The submission is a data file called `program.json`. A board has 64 output rows. Each row selects a distinct input port, reads its loop on an affine clock modulo eleven, and maps its five levels through a permutation. Each row has its own clock and table. The three or four boards are sampled independently before identifiability checks. Repeated occurrences of a letter share a board. In the chain ABC, A runs first.

For example, a screen can be correctly reconstructed by copying a recording of ABC. That recording alone cannot tell an operator what to expect after removing B. Here the operator may play any board alone. One submission has to explain every deployment. The evaluator never executes solver Python as a submission.

## Development data

Each row below groups related settings. The catalog has **38 named configurations and 152 public tasks**, with four synthetic installations per configuration. These settings share a rack model and several generators. They are not 38 independent application domains.

| Settings | Tasks | Calibration problem |
| --- | ---: | --- |
| line, loop, relay, splice, mesh, vault | 24 | Factor labelled chains. Harder cases include one incorrect symbol per measured column and missing ports. |
| duet, crowd, spill, bleed | 16 | Recover two unlabelled returns from multisets of two to five levels. The interference also follows clock and level rules. |
| prism, hall, festival, arena | 16 | Identify a fourth board common to three returns. A fourth signal may contaminate selected ports. |
| beacon, scope, monitor, blackout | 16 | Each sample shows whether the signals agree on membership in a two-level band. The direction of the vote is unknown. |
| encore, dubbing, delay, broadcast | 16 | Resolve a second patch schedule on the reference signals and an unknown common sequence on the shared bus. |
| reel, rewind, spliceout, archive | 16 | Match independently shuffled recordings and recover loop starts. |
| rushes, remix, spliceover, aircheck | 16 | Assign 198 unlabelled takes to two reference paths. Undo independent rotations and palette changes. |
| sync, duplex, palindrome, master | 16 | Even the first labelled takes have unknown clocks and palettes. Adjacent source trials use mutually inverse transforms. |
| track, drift, cutback, premiere | 16 | Reunite independently shuffled video and audio clips. Each indicator port also inverts all eleven readings in one unknown trial. |

### Construction checks

Synthetic seeds determine schedules, boards and calibration signals. Deployment inputs use separate seeds. The builder rejects ambiguous draws before a model sees a task. It records the accepted draw number. It checks recovery against the original program and round-trips the media through the public reader.

The recovery code has access to the construction history of the displayed route strings. It uses that factorization to establish uniqueness. It does not read the sampled board values. It is an author-side certificate, not a blind model baseline.

* A permutation of levels preserves which trials agree. Distinct input columns have distinct equality patterns. In the damaged-recording settings they differ in more than fourteen unordered pairs, enough to separate the allowed single-symbol corruptions.
* A multiset bounds each channel's possible sources, clocks and level tables. For the one-bit indicator, candidate rows in a true group must give the same vote on every unanimous sample. The checker packs 64 such votes into a signature for each candidate. With one bad trial, at least one of two disjoint halves is clean. It verifies the resulting rows on the complete recording.
* The matched sources form a graph. The checker requires a unique assignment of the true returns, propagates the remaining clock and level constraints across the graph and undoes reversible changes of patch order.
* A transformed take preserves level multiplicities up to renaming. A subset of unambiguous rows in the first take provides a relative clock and palette. The paired settings admit only one common reference frame consistent with all inverse pairs. Detached audio and video must agree on that frame.

## Evaluation

The primary statistic is strict pass@1 on **all 24 held-out installations**. Each model gets one episode with up to **two Python actions**. The solver sees the first action's output before writing the second script. We separately give GPT-6.3 up to **six actions** on those same 24 installations in independent sessions. The control starts from scratch even on tasks solved with two actions. Its results never replace primary scores.

The [pre-sampling commit](https://github.com/ErinYu/code-to-everything/commit/f71aeea414b6df464a5b89d3c90d002deb9cf9f3) fixes the two protocols and both split hashes. Four tasks sample line, vault, arena and aircheck once each. Eight use two instances of each inverse-pair configuration. Twelve use three of each detached-media configuration. All configurations see the same devices. The public set covers more settings and weights them evenly. The published panel intentionally emphasizes the harder ones.

An episode stops early when the submission fits the public checks. Otherwise the last file at the end is final. A missing or invalid program fails. A Python exception returns feedback and consumes that action. A transport or infrastructure interruption leaves the episode pending. A 900-second default watchdog interruption leaves the episode pending for unchanged re-execution under `benchmark.v05.resume` with no new model calls; only a saved final action that still has not terminated after a 3,600-second watchdog is finalized under the separate `timed_out` counter. A completed API response that exhausted its token budget consumes an action, including when it contains no Python.

The harness gives each model the same Python 3.11 interface. Each action starts a fresh offline Docker process with one CPU, 1 GiB of memory, NumPy and Pillow. A bounded set of regular files persists between actions. The model receives its scripts, up to 6,200 characters of output per action and a public consistency report. No solution, hidden case, credential or repository is mounted. The model can print decoded observations, test ideas and repair code. The public consistency check is a diagnostic. Deployment determines the score.

GPT configurations use medium effort through the Codex CLI. DeepSeek configurations use high reasoning effort with a 32,768-token completion allowance per action. The providers report tokens differently. The comparison fixes the number of interactions and the execution environment. It does not establish equal inference cost. The Flash endpoint is recorded as `deepseek-flash`, the [V4.1-Flash-1214 alias at collection](https://api-docs.deepseek.com/zh-cn/news/news261214/). A later call to a rolling alias can produce different results.

### Held-out results

All 120 episodes across the four primary two-action configurations (96 episodes) and the separate six-action GPT-6.3 control (24 episodes) were completed on the frozen panel. No task is excluded from the denominator.

| Configuration | Actions | Other (4) | Inverse pairs (8) | Detached media (12) | Pass@1 (24) | Calibrated | Python errors | Capped | Timed out (3600s) | Median output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 2 | 2/4 | 3/8 | 6/12 | **11/24 (45.8%)** | 11 | 11 | 0 | 1 | 5,564 |
| GPT-6.2 Astra | 2 | 1/4 | 0/8 | 2/12 | **3/24 (12.5%)** | 3 | 15 | 0 | 1 | 2,704 |
| DeepSeek V4 Pro | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 1 | 5 | 23 | 0 | 36,154 |
| DeepSeek Flash | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 1 | 13 | 23 | 0 | 33,058 |
| GPT-6.3 Astra (control) | 6 | 4/4 | 7/8 | 9/12 | **20/24 (83.3%)** | 20 | 6 | 0 | 0 | 4,581 |

* **Primary target met without relying on timeouts.** GPT-6.3 Astra scored **11/24 (45.8%)** under the locked two-action protocol, inside the 30–50% target. Excluding its single 3,600-second non-terminating script gives 11/23 (47.8%), and even the hypothetical upper bound treating that task as a pass gives 12/24 (50.0%).
* **Interaction budget strongly shifts pass rate.** Giving GPT-6.3 Astra up to six independent Python actions on the same 24 racks raised strict pass@1 from **45.8% to 83.3%** (+9 tasks, solving all 11 two-action passes plus 9 additional tasks, with 0 regressions) while lowering median output tokens per episode from 5,564 to 4,581.
* **Public calibration predicts hidden deployment.** Across all 120 episodes, every submission that passed the public calibration check passed all 27 hidden deployment checks (36/36), while 0 of 4 valid-but-uncalibrated submissions passed deployment.

### Diagnostics and failure attribution

Three separate diagnostics accompany the primary table without altering any primary score.

1. **Long-running final scripts (`timed_out`).** Three of 120 episodes hit the 900-second default watchdog on their final action (`gpt-6.2/palindrome`, `gpt-6.2/aircheck`, `gpt-6.3/premiere`). Re-executing those saved scripts unchanged with a 3,600-second watchdog via `benchmark.v05.resume` (zero new generation calls) resolved `gpt-6.2/palindrome` via the 1 GiB container memory limit (`exit = -9`, counted in `python_errors`). The other two ran at 100% CPU for the full 3,600 seconds and are recorded under `timed_out = 1` with no submission. Static inspection confirms algorithmic non-termination rather than a valid solver cut short: `gpt-6.2/aircheck` produced an uncollapsed Stallings graph with zero relations and zero base-loop edges, backtracking over $3^{192}$ states with no path to emit `program.json`; `gpt-6.3/premiere` solved an incorrect permutation relation ($M^2 = R^{-1} M Q$ instead of $Q = M R^2$) by unbounded backtracking over $S_{64}$ (and GPT-6.3 also failed that same installation in the six-action control).
2. **DeepSeek trailing markup replay ([actions.csv](../data/v0.5/actions.csv)).** Only `deepseek-flash` appended literal trailing `</｜｜DSML｜｜ ...>` tags after Python code, affecting 10 first-turn actions. An offline replay (`benchmark.v05.diagnose`) that strips only that exact literal suffix recovered 8 of 10 scripts from syntax errors to clean execution (`exit = 0`), but only 1 of 10 replayed episodes passed (`line` device 1, which had already passed on turn 2 of the original episode, for 0 net additional passes).
3. **DeepSeek 65,536-token completion probe ([budget.csv](../data/v0.5/budget.csv)).** Both DeepSeek models spent all 32,768 completion tokens on reasoning without emitting code in 23 of 24 episodes (V4 Pro: 1 on turn 1, 22 on turn 2; Flash: 23 on turn 2). On four shared truncated turn-2 prompts (`vault`, `duplex`, `master`, `track`), doubling `max_tokens` to 65,536 via `benchmark.v05.budget` left V4 Pro capped on 4/4 (0 code emitted, 0 passed) and Flash capped on 2/4, emitting code on 2/4 (`vault` exited with a Python error; `master` submitted an uncalibrated program) for **0/4 passes** on both models.

### Development pilots

We targeted a 30–50% GPT-6.3 pass rate and tuned both the task mix and interaction budget using development runs. The [pilot records](../data/v0.5/pilots.csv) cover the eight hardest settings. Each row below uses one device per setting. We fixed the two-action protocol after seeing high success on longer runs and before the two-action pilot had finished. Its short feedback budget is part of the experimental condition.

| Allowed Python actions | Inverse pairs | Detached media | Overall |
| ---: | ---: | ---: | ---: |
| 2 | 4/4 | 2/4 | 6/8 |
| 3 | 3/4 | 2/4 | 5/8 |
| 4 | 3/4 | 3/4 | 6/8 |
| 5 | 4/4 | 4/4 | 8/8 |
| 6 | 3/4 | 4/4 | 7/8 |

Only the two- and six-action pilots share the same eight devices. The six-action pilot used the development reader before formatting cleanup. We checked its submissions against the released deployment cases. The other pilot groups use distinct devices. These small, adaptively selected runs do not establish a monotone scaling curve.

### Hidden deployments

Each frozen program runs on nine cases. A, B and C play solo. Three cases change the camera input, the stereo input or both. An echo sequence and a new routing sequence exercise feedback. The last case plays D alone when present and CBA otherwise. The verifier separately compares RGB bytes, signed PCM samples and a second pass after a delayed cross-channel feedback step. A second implementation computes the expected outputs by composing board rows directly.

Harbor reports the mean of 27 binary checks as partial reward. **A pass requires all 27 checks.** Invalid submissions receive zero. The solo inputs distinguish all port and tick choices and cover every level. The checks within a task are correlated. Treating them as separate trials would overstate the evidence.

### Scope

The split holds out new boards, recordings, schedules and deployment data from the same generators. It does not hold out the entire task grammar. Development pilots informed the mix. These results characterize tool-assisted reconstruction on this mix. They do not isolate the effect of tools, compare training strategies or establish the three transfer hypotheses. Keep earlier no-tool studies separate.

## Reproduce the checks

From the repository root, run `make setup` with the pinned media dependencies. The development generator and checks use the local Python environment. The CLI and live tools also require Docker.

```bash
make harbor-v05
make harbor-v05-check
make v05-analysis

cd output/harbor-v05
harbor lint --select ALL tasks/*
harbor run -p tasks -a oracle -n 2
```

Use the task directories with Harbor. Keep the catalog, solution and tests out of the agent workspace. The public oracle copies a known program and tests the verifier. The separate Python checks reconstruct it and test damaged programs. The ZIP contains answer keys and is intended for development.

The following command is an optional, billable single-task smoke test from the repository root. It uses `DEEPSEEK_API_KEY` from the process environment. The GPT adapter uses a signed-in Codex CLI selected by `CODEX_APP_RUNTIME_CLI_PATH`.

```bash
.venv/bin/python -B -m benchmark.v05.agent --model deepseek-flash --limit 1 --live
```

For a fresh independent panel, run these commands in a clean checkout after the public build. A new private salt changes the manifest. The initialization refuses to overwrite an existing panel. Record the commitment before any model requests. Never commit private files.

```bash
.venv/bin/python -B -m benchmark.v05.package --private --init
.venv/bin/python -B -m benchmark.v05.check --private
.venv/bin/python -B -m benchmark.v05.report --freeze
```

Run `benchmark.v05.agent` with `--private --live`, an explicit model, worker count and task limit. Run the same command with `--extended` for the separate GPT-6.3 control. Repeating a command continues from saved turns. For the public pilot cohorts use `--pilot-actions N` in place of `--private`. Once every private configuration is complete, `benchmark.v05.report --export runs/new-results.csv` replays the scores without model calls. The public CSV supports recomputing the statistics, while the original private inputs and responses remain local.
