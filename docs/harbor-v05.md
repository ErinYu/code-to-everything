# Code2Everything v0.5 · Restore an audiovisual rack

A venue has lost the configuration of a programmable rack. Its engineers recorded several chains of devices together. Can a solver recover the individual boards well enough to use them alone, in another order and with different inputs?

[Harbor development bundle](../output/harbor-v05/code2everything-v0.5.zip?raw=1) · [Taxonomy](../data/v0.5/taxonomy.json) · [Synthetic seeds](../data/v0.5/seeds.jsonl) · [Queries](../data/v0.5/queries.jsonl) · [Rubrics](../data/v0.5/rubrics.jsonl) · [Panel commitment](../data/v0.5/holdout.json) · [Per-episode outcomes](../data/v0.5/outcomes.csv) · [Action diagnostics](../data/v0.5/actions.csv) · [DeepSeek budget probe](../data/v0.5/budget.csv) · [Development pilots](../data/v0.5/pilots.csv)

[Research supplement (PDF)](../output/pdf/code2everything-v05.pdf) · [Analysis source](../paper/v05/) · [Follow-up protocol](../data/v0.5/followup.json) · [Claude and Gemini outcomes](../data/v0.5/followup.csv)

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

An episode stops when a submission fits the public checks. Otherwise the last file is final. A missing or invalid program fails. Python exceptions and completed responses that exhaust the token allowance consume actions. Transport and infrastructure interruptions stay pending.

The original commitment marks watchdog interruptions as unscored. The subsequent release replayed interrupted final scripts unchanged at 3,600 seconds and counted the two unresolved cases as failures, flagged under `timed_out`. We preserve those published scores and show the sensitivity to this decision below.

The harness gives each model the same Python 3.11 interface. Each action starts a fresh offline Docker process with one CPU, 1 GiB of memory, NumPy and Pillow. A bounded set of regular files persists between actions. The model receives its scripts, up to 6,200 characters of output per action and a public consistency report. No solution, hidden case, credential or repository is mounted. The model can print decoded observations, test ideas and repair code. The public consistency check is a diagnostic. Deployment determines the score.

GPT configurations use medium effort through the Codex CLI. DeepSeek configurations use high reasoning effort with a 32,768-token completion allowance per action. The providers report tokens differently. The comparison fixes the number of interactions and the execution environment. It does not establish equal inference cost. The Flash endpoint is recorded as `deepseek-flash`, the [V4.1-Flash-1214 alias at collection](https://api-docs.deepseek.com/zh-cn/news/news261214/). A later call to a rolling alias can produce different results.

### Held-out results

The original study reports 96 two-action episodes across four configurations and 24 six-action control episodes. The denominator includes both unresolved watchdog cases. Python errors, caps and watchdog counts refer to actions. Each pass rate counts installations.

| Configuration | Actions | Other (4) | Inverse pairs (8) | Detached media (12) | Pass@1 (24) | Calibrated | Python errors | Capped actions | Timed out (3,600 s) | Median output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 2 | 2/4 | 3/8 | 6/12 | **11/24 (45.8%)** | 11 | 11 | 0 | 1 | 5,564 |
| GPT-6.2 Astra | 2 | 1/4 | 0/8 | 2/12 | **3/24 (12.5%)** | 3 | 15 | 0 | 1 | 2,704 |
| DeepSeek V4 Pro | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 1 | 5 | 23 | 0 | 36,154 |
| DeepSeek Flash | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 1 | 13 | 23 | 0 | 33,057.5 |
| GPT-6.3 Astra (control) | 6 | 4/4 | 7/8 | 9/12 | **20/24 (83.3%)** | 20 | 6 | 0 | 0 | 4,580.5 |

* **Sensitivity to watchdogs.** GPT-6.3 scored **11/24 (45.8%)**. Excluding the interrupted final script gives 11/23 (47.8%). Counting it as a pass gives 12/24 (50.0%). The two-action target holds under all three conventions.
* **Paired comparison.** GPT-6.3 passed **20/24 (83.3%)** in fresh six-action sessions. It kept all 11 passes and gained nine. Eight gains had no two-action submission. The ninth had a valid file that missed calibration. All nine fits appeared on actions four to six. Median reported output tokens fell from 5,564 to 4,580.5. Histories, strategies and input costs can change from the first action.
* **Calibration and deployment.** Of 120 original episodes, 79 had no file, two had an invalid file and 39 had a valid program. All 36 public fits passed deployment. The other three valid programs missed calibration and failed the full suite.

### Later two-action comparison

We committed the [follow-up protocol](../data/v0.5/followup.json) in [`bd45d51`](https://github.com/ErinYu/code-to-everything/commit/bd45d5129306fd34f2778d5311f44c0b60fbe32d) after the original results and before sampling either additional provider. The 48 [follow-up episodes](../data/v0.5/followup.csv) use the same frozen installations. Each model started from scratch on each device. No follow-up score replaces an earlier outcome.

| Configuration | Actions | Other (4) | Inverse pairs (8) | Detached media (12) | Pass@1 (24) | Files | Valid | Fit | Python errors | Capped actions | Watchdogs | Median output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Haiku 4.5 | 2 | 0/4 | 0/8 | 0/12 | **0/24 (0.0%)** | 1 | 1 | 0 | 15 | 0 | 0 | 267 |
| Gemini 3.8 Flash | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 5 | 5 | 1 | 9 | 9 | 1 | 31,659 |

Both configurations use native APIs with a requested output limit of 32,768 tokens per action and provider defaults for reasoning and sampling. Claude reports output tokens. For Gemini we add candidate and thought tokens when reported. The model receives the same task text and Python interface as the original panel. Each response contains a script to execute in the offline sandbox. The model sees the media through the code it runs.

**Submission outcomes.** Six of 48 later episodes produced a file. All six programs were valid. The only public fit passed all 27 hidden checks. None of the five programs that missed calibration passed deployment.

**Response diagnostics.** We added [action-level counts](../data/v0.5/followup-actions.csv) after observing the first responses. On 3 of 24 second actions, the Claude endpoint returned only `{}`. Python accepts this expression, which writes no file. In 3 of those episodes, the final submission was missing. The records cannot distinguish model behavior from a serving issue. Interpret this result as a measurement of the tested interface.

Gemini reported a length stop on 9 of 24 second actions. On 5 of 48 actions, reported candidate plus thought tokens exceeded the requested limit. We retained the reported counts. A cap is determined by the provider's stop reason. Both providers experienced connection interruptions. We resumed incomplete work from saved turns without replacing any saved reply.

**Watchdog sensitivity.** Gemini's final action on the second duplex device triggered the 900-second watchdog. The same saved script ran for another 3,600 seconds with no new generation and still produced no final submission. The frozen policy leaves this interruption unscored, giving **1/23 (4.3%)**. The table above follows the original release convention of **1/24 (4.2%)**. Treating the interruption as a success would give **2/24 (8.3%)**. The `timed_out` column preserves the distinction in both CSVs.

### Diagnostics and failure attribution

Three separate diagnostics accompany the primary table without altering any primary score.

The original CSV also records `protocol_events`. This counts actions with a native CLI tool event, including three GPT-6.3 two-action turns, one GPT-6.2 turn and 17 GPT-6.3 control turns. Native execution was disabled. The CLI recorded no tool name or status for these events. The evaluator ran the final Python script through the same sandbox and kept the event flag.

1. **Long-running final scripts.** Three original final actions reached 900 seconds. Replaying the same scripts with `benchmark.v05.resume` required no new model requests. The GPT-6.2 palindrome script exited with code −9 under a 1 GiB memory limit. The GPT-6.2 aircheck and GPT-6.3 premiere scripts still had no submission at 3,600 seconds. Static inspection suggested large searches over unresolved constraints in aircheck and an incorrect permutation equation in premiere. A watchdog alone cannot establish non-termination. GPT-6.3 also failed that premiere installation in the six-action control.
2. **DeepSeek trailing markup replay ([actions.csv](../data/v0.5/actions.csv)).** Only `deepseek-flash` appended literal trailing `</｜｜DSML｜｜ ...>` tags after Python code, affecting 10 first-turn actions. An offline replay (`benchmark.v05.diagnose`) that strips only that exact literal suffix recovered 8 of 10 scripts from syntax errors to clean execution (`exit = 0`), but only 1 of 10 replayed episodes passed (`line` device 1, which had already passed on turn 2 of the original episode, for 0 net additional passes).
3. **DeepSeek 65,536-token probe ([budget.csv](../data/v0.5/budget.csv)).** Each model exhausted its allowance on reasoning without emitting code on 23 actions. V4 Pro hit the limit on one first action and 22 second actions. Both actions were capped on the first palindrome device, leaving 22 distinct affected devices. Flash hit the limit on 23 second actions on 23 devices. On four shared truncated second prompts (`vault`, `duplex`, `master`, `track`), doubling the allowance left Pro capped on 4/4 and Flash capped on 2/4. Flash produced code twice, with a Python error on vault and an uncalibrated file on master. Both models passed **0/4**.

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

### Reproducing the later comparison

Run `make v05-analysis` for the released tables or `.venv/bin/python -B -m benchmark.v05.followup` for the two added configurations alone. Both commands are offline. The [supplement sources](../paper/v05/) include instructions for rebuilding the PDF.

To collect **new** episodes on a fresh panel, use a separate checkout and keep the published files intact in the release checkout. After private initialization above, save the JSON printed by `benchmark.v05.report --freeze` as `data/v0.5/holdout.json` in the new checkout. Move the released `followup.json` and `followup.csv` out of that checkout. Run `.venv/bin/python -B -m benchmark.v05.followup --freeze` before sampling the two additional models. Record the new commitments before making any requests. The runner refuses to mix panel fingerprints.

The following optional commands make billable requests. Use trusted HTTPS roots with no credentials or query string. Set `ANTHROPIC_BASE_URL` and `ANTHROPIC_API_KEY` for Messages, or `GOOGLE_GEMINI_BASE_URL` and `GEMINI_API_KEY` for GenerateContent, in the calling environment. Never put secrets in task files. A limit of one runs the next unfinished task. Repeating with a limit of 24 fills the remaining tasks for that configuration. Export only after both are complete.

```bash
.venv/bin/python -B -m benchmark.v05.followup --live --model claude-haiku-4-5 --limit 1
.venv/bin/python -B -m benchmark.v05.followup --live --model gemini-3.8-flash --limit 1
.venv/bin/python -B -m benchmark.v05.followup --live --model claude-haiku-4-5 --limit 24
.venv/bin/python -B -m benchmark.v05.followup --live --model gemini-3.8-flash --limit 24
.venv/bin/python -B -m benchmark.v05.followup --export runs/new-followup.csv
```

The export checks saved prompts, tool traces, calibration and hidden scores locally. Only anonymous per-episode counts belong in the public CSV. Keep private installations, scripts, request metadata and tool logs local.

To reconstruct the [later action counts](../data/v0.5/followup-actions.csv) in the new checkout, place the new episode export at `data/v0.5/followup.csv` and run `.venv/bin/python -B -m benchmark.v05.followup_actions --export runs/new-actions.csv`. This diagnostic checks each returned model identifier and reconciles each episode's action counts, errors, caps and token total. It requires no new requests.
