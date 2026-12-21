# Code to Everything

> **Research draft.** The three conclusions below are hypotheses. The public v0.2 development set supports implementation checks and pilot comparisons. We reserve the paper's outcome tables for reviewed experiments.

## Working Conclusions

### H1 — Coding ability transfers across domains

Models that are better at writing and debugging code are also better at constructing executable representations in vision, audio, geometry, and simulated embodied tasks. What transfers is the ability to express state, constraints, and rules as a program and revise that program when its behavior is wrong. The transfer is not uniform: it is strongest when the target task exposes rules the model can test through execution.

### H2 — Output fidelity and program reusability are distinct capabilities

A perfect render can leave the underlying rules unspecified. Two programs can produce the same image, clip, or trajectory and still behave differently when we move an object, change a constraint, or compose edits. Models that rank highest on initial output fidelity need not rank highest on intervention correctness, preservation of untouched behavior, or reuse. We expect rank reversals between fidelity and reuse to be the clearest evidence of this separation.

### H3 — Training with execution feedback improves transfer to unseen tasks

Reinforcement learning with execution feedback teaches models to write, test, and repair programs that generalize beyond the tasks used for training. The gain is not just better scores on familiar verifiers or more retries at inference time: it persists on held-out task families when models are given the same tools and inference budget. We expect this gain to be most visible when the program must adapt correctly to a new condition rather than reproduce a known output.

## TOE-Bench

At the original speed, a cart reaches a marker at tick 12 and a bell rings. Did a timer trigger it, or did it ring because the cart reached the marker? Doubling the speed makes the difference observable. TOE-Bench asks a model to submit one program, freezes the source, and checks what happens when a consumer changes its inputs.

| Public development set | Unit | What changes |
| --- | --- | --- |
| Outputs | 18 Python tasks across image, video, audio, joint media, voxel geometry and interactive control | 716 configurations vary two input fields separately and together |
| Rule pairs | 36 pairs across bell, chart and sleeve | Four evidence conditions yield 216 distinct prompts. Each program is tested on edits, preservation and inverse use. |

The [data guide](docs/data.md) describes the public split and file hashes. The [experiment protocol](docs/experiments.md) defines H1–H3, matching, denominators and missing data. The [paper source](paper/main.tex) discusses the survey and the design.

## Code2Everything in Harbor

### v0.5 tool-enabled audiovisual rack

[152 public tasks (ZIP)](output/harbor-v05/code2everything-v0.5.zip?raw=1) · [Protocol and diagnostics](docs/harbor-v05.md) · [Panel commitment](data/v0.5/holdout.json) · [Held-out outcomes](data/v0.5/outcomes.csv) · [Action diagnostics](data/v0.5/actions.csv) · [DeepSeek budget probe](data/v0.5/budget.csv) · [Development pilots](data/v0.5/pilots.csv)

[Research supplement (PDF)](output/pdf/code2everything-v05.pdf) · [Analysis source](paper/v05/) · [Follow-up protocol](data/v0.5/followup.json) · [Claude and Gemini outcomes](data/v0.5/followup.csv)

Recover three or four independent 64-channel routing boards (port, affine clock mod 11, and 5-level permutation per row) from aligned PNG and stereo WAV recordings of chained, mixed, inverse-transformed, and detached-media runs, then submit `program.json` for nine hidden deployments (27 binary checks). Unlike v0.2–v0.4.1, each model operates a real offline Python 3.11 Docker sandbox (1 CPU, 1 GiB RAM, NumPy, Pillow) with stdout and public calibration feedback. We locked the 24 held-out installations and both interaction protocols in [commit `f71aeea`](https://github.com/ErinYu/code-to-everything/commit/f71aeea414b6df464a5b89d3c90d002deb9cf9f3) before model sampling.

| Configuration | Actions | Other (4) | Inverse pairs (8) | Detached media (12) | Pass@1 (24) | Python errors | Capped actions | Timed out (3,600 s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 2 | 2/4 | 3/8 | 6/12 | **11/24 (45.8%)** | 11 | 0 | 1 |
| GPT-6.2 Astra | 2 | 1/4 | 0/8 | 2/12 | **3/24 (12.5%)** | 15 | 0 | 1 |
| DeepSeek V4 Pro | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 5 | 23 | 0 |
| DeepSeek Flash | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 13 | 23 | 0 |
| GPT-6.3 Astra (control) | 6 | 4/4 | 7/8 | 9/12 | **20/24 (83.3%)** | 6 | 0 | 0 |

GPT-6.3 Astra passed **11/24 (45.8%)** with two Python actions. Excluding the one script still running at 3,600 seconds gives 11/23 (47.8%). Counting it as a pass gives 12/24 (50.0%). All three estimates fall inside the 30–50% target.

With six actions in fresh sessions, GPT-6.3 passed **20/24 (83.3%)** with zero timeouts. It kept all 11 passes and solved nine more devices. On eight of those nine, the two-action run had submitted no file. The target therefore describes the two-action protocol. In the original 120 episodes, 36/36 valid submissions that fit public calibration passed all hidden checks, compared with 0/3 that missed calibration.

DeepSeek V4 Pro and Flash each exhausted 32,768 tokens without emitting code on **23 actions**. This affected **22/24 devices for Pro** and **23/24 for Flash** (V4.1-Flash-1214 at collection). Removing trailing markup fixed 8/10 Flash scripts without adding a pass. With a 65,536-token allowance, each model passed 0/4 selected final-turn probes.

#### Later two-action comparison

The [follow-up](data/v0.5/followup.json) fixed two more configurations before their first requests. Each ran once on the same 24 devices. The 48 new episodes are separate from the original study.

| Configuration | Actions | Other (4) | Inverse pairs (8) | Detached media (12) | Pass@1 (24) | Files | Valid | Fit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Haiku 4.5 | 2 | 0/4 | 0/8 | 0/12 | **0/24 (0.0%)** | 1 | 1 | 0 |
| Gemini 3.8 Flash | 2 | 1/4 | 0/8 | 0/12 | **1/24 (4.2%)** | 5 | 5 | 1 |

The file column counts nonempty submissions. A fit means a valid program matched public calibration. The Claude endpoint returned just `{}` on 3/24 second actions. Gemini reached its generation limit on 9/24 second actions. These [diagnostics](docs/harbor-v05.md#later-two-action-comparison) limit what the rates say about reasoning ability. Provider defaults and token accounting differ.

The tables follow the original release convention of counting unresolved watchdog cases as failures. The frozen protocol left interruptions unscored. Excluding the one Gemini script still running after a 3,600-second replay gives **1/23 (4.3%)**.

Run `make harbor-v05 harbor-v05-check v05-analysis` after setup.

### v0.4.1 wiring and planning challenge

[54 public tasks (ZIP)](output/harbor-v041/code2everything-v0.4.1.zip?raw=1) · [Challenge protocol](docs/harbor-v041.md) · [Held-out outcomes and diagnostic counts](data/v0.4.1/outcomes.csv) · [Six-page research supplement](output/pdf/code2everything-v04.pdf)

Pair each camera tile with its physical audio block before loading the controller. Infer the wiring from factory measurements, then plan and render a synchronized trace under changes to the recordings. This challenge follows the v0.4 study below. We fixed the mix of six exact-count and twelve noisy tasks before sampling these 18 new installations. Each configuration received one attempt per task without tools.

| Configuration | Exact counts | Noisy parity | Pass@1 | Boot-only failures | Recovered / eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 6/6 | 3/12 | 9/18 (50.0%) | 9 | 9/9 |
| GPT-6.2 Astra | 6/6 | 0/12 | 6/18 (33.3%) | 12 | 12/12 |
| DeepSeek V4 Pro | 0/6 | 0/12 | 0/18 (0.0%) | 0 | 0/9 |
| DeepSeek Flash | 0/6 | 0/12 | 0/18 (0.0%) | 0 | 2/14 |

GPT-6.3 Astra passed **9/18 (50.0%)** on this challenge, within the 30–50% target. This small follow-up has its own denominator. The broader v0.4 study below remains at 69/72 for that configuration. Both GPT runs requested medium reasoning. DeepSeek ran with thinking disabled. Compute budgets differ.

Across all 90 new prompts, GPT-6.3 Astra passed 78 (86.7%). This descriptive total exceeds the earlier difficulty target. The challenge alone reached it. The studies were designed sequentially and use different task mixes.

A boot-only failure passes all runtime checks but supplies the wrong or missing table at startup. Both GPT configurations produced correct runtime outputs on all 18 tasks. For every valid but wrong table, we replaced only the literal and repeated all eight inputs. Recovery is a separate diagnostic. Each DeepSeek model had one execution timeout. Both affected programs failed on all seven other inputs too.

Run `make harbor-v041 harbor-v041-check v041-analysis` after setup.

### v0.4 sensor fusion and controller synthesis

[Planning ZIP · 108](output/harbor-v04/code2everything-v0.4.zip?raw=1) · [Firmware ZIP · 54](output/harbor-v04-firmware/code2everything-firmware-v0.4.zip?raw=1) · [Matched evidence ZIP · 54](output/harbor-v04-channels/code2everything-channels-v0.4.zip?raw=1)

[Protocol and taxonomy](docs/harbor-v04.md) · [Four-model supplement](output/pdf/code2everything-v04.pdf) · [Outcomes](data/v0.4/outcomes.csv) · [Thinking control](data/v0.4/thinking.csv)

The release includes 216 public prompts and 72 held-out prompts. In the first experiment a program must decode images and sound, plan under partial information, and render an audit trail. The other two experiments test controller synthesis from calibration records. The final 18 prompts show six devices under three measurement protocols. We use every completed first response, with no tools or test feedback.

| Configuration | Planning | Firmware | Matched evidence | All prompts |
| --- | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 36/36 | 18/18 | 15/18 | 69/72 (95.8%) |
| GPT-6.2 Astra | 35/36 | 18/18 | 16/18 | 69/72 (95.8%) |
| DeepSeek V4 Pro | 0/36 | 2/18 | 0/18 | 2/72 (2.8%) |
| DeepSeek Flash | 10/36 | 1/18 | 0/18 | 11/72 (15.3%) |

GPT runs requested medium reasoning effort. The main DeepSeek runs disabled thinking. In a separate control on the 18 matched prompts, enabling high reasoning effort gave V4 Pro 6/18 and Flash 8/18. These settings have different compute budgets. The overall fraction describes this particular prompt mix. The matched prompts share devices, and the later panels were added after observing high pass rates.

GPT-6.3 Astra passed all 36 planning tasks. Removing the pre-start wiring check and changing the planning objectives left this panel too easy for that configuration. The earlier 30–50% target was missed. A deterministic enumerator solved all 144 public and private controller prompts from their records. These runs do not establish difficulty for agents with a local interpreter.

Run `make setup`, `make harbor-v04`, `make harbor-v04-check` and `make v04-analysis`. Keep solutions and hidden cases outside the model workspace.

### v0.3.2 audiovisual strategy tasks

[Download 30 public tasks (ZIP)](output/harbor-v032/code2everything-v0.3.2.zip?raw=1) · [Design and scoring](docs/harbor-v032.md) · [Paper](output/pdf/code2everything-inference.pdf) · [TeX sources](output/arxiv/code2everything-inference.zip?raw=1) · [Observations](paper/arxiv/observations.csv)

Can an installation guarantee that every recurring visual cue has a recurring sound when it sees only two imperfect indicators? Each submission commits to an eight-port map, decodes PNG and stereo WAV inputs, computes strategies for partially observed machines and renders a synchronized loop. Each program must work on eight recordings or interventions. Five objectives cover recurrence, stabilization, implication, equivalence and joint conditions.

**GPT-6.3 Astra passed 13/30 held-out tasks (43.3%) and 17/30 public development tasks (56.7%).** We scored the first completed response per prompt with medium reasoning effort and no tools. We reissued interrupted requests only where no answer had arrived. None of the 240 held-out program executions timed out. Ten more held-out programs produced every correct runtime output but supplied an incorrect pre-start routing table. Ignoring that one check gives 23/30 (76.7%). This diagnostic is separate from the benchmark score.

Each split contains six devices and 30 tasks. On held-out devices the model passed all 12 count tasks and 1 of 18 noisy phase tasks. In a diagnostic replay, replacing only the incorrect routing literal recovered all 17 failures. This makes pre-execution inference the main source of difficulty for this model. An agent with an interpreter could enumerate all 40,320 permutations. The [preprint](paper/arxiv/README.md) examines the distinction. The original [survey and protocol](output/pdf/code-to-everything.pdf) remain available separately.

Build with `make setup`, `make harbor-v032` and `make harbor-v032-check`. Use `.venv/bin/python -B -m benchmark.v032.analysis` to recompute the published task counts.

### v0.3.1 challenge

[Download 32 Harbor development tasks (ZIP)](output/harbor-v031/code2everything-v0.3.1.zip?raw=1) · [Design and scoring](docs/harbor-v031.md) · [Queries](data/v0.3.1/queries.jsonl) · [Rubrics](data/v0.3.1/rubrics.jsonl)

Each of eight devices gets one scheduling task and three new assignments. Merge competing revisions with exact quotas, produce a seamless audiovisual loop, then integrate both steps in one program. For example, a late edit can change the last cue in a loop, the first frame's exposure and the echo at the first audio sample.

| Assignment | Tasks | Main challenge |
| --- | ---: | --- |
| Cut | 8 | Optimize 36,000 excerpts and evaluate forced starts and outages |
| Splice | 8 | Merge two branches over 24,000 ticks and price every alternative with and without the committed prefix |
| Encore | 8 | Rank cyclic schedules under two budgets and render a seamless loop |
| Premiere | 8 | Feed the optimal merge into the loop planner and deliver synchronized video and stereo audio |

After `make setup`, run `make harbor-v031` and `make harbor-v031-check`. The eight Cut prompts and cases come from v0.3. Count them once when comparing versions. Sixteen evaluation tasks on four other devices remain private.

### v0.3 calibration set

[Download the original 24 Harbor development tasks (ZIP)](output/harbor-v03/code2everything-v0.3.zip?raw=1).

The [challenge guide](docs/harbor-v03.md) covers long replays, scheduling under outages, and synchronized video and stereo audio. Eight development mechanisms yield [24 tasks](data/v0.3/queries.jsonl) with [per-task rubrics](data/v0.3/rubrics.jsonl). Four additional mechanisms are reserved for private evaluation. Build the development archive with `make harbor-v03` after `make setup`. Report the two splits separately.

### v0.2 baseline

[Download the complete Harbor benchmark (ZIP)](output/harbor/code2everything-v0.2.zip?raw=1). Open `INDEX.md` after extraction to browse all 234 tasks by track, seed and evidence condition.

The [Harbor guide](docs/harbor.md) explains the seven tracks, their seeds, and the scoring contract. Inspect the [taxonomy](data/code2everything/taxonomy.json), [54 seeds](data/code2everything/seeds), [234 queries](data/code2everything/queries.jsonl) and [matching rubrics](data/code2everything/rubrics.jsonl).

Run `make harbor` for a self-contained local dataset in `output/harbor/tasks/` and a portable `output/harbor/code2everything-v0.2.zip`. Use `make harbor-check` with Docker to replay all reference solutions and negative controls. The agent receives only the instruction and environment. Keep the catalog, solutions and verifiers on the evaluator side.

## Run locally

Use Python 3.11+ on macOS or Linux and a running Docker engine for Python submissions. From the repository root:

```sh
make setup
make check
make image
make smoke
make plan
```

`make check` is offline after setup. It checks the versioned inputs, original paired controls and in-memory H1–H3 fixtures. `make smoke` also runs a reference and negative controls in disposable containers. `make plan` shows planned completions before retries. Rebuild the public inputs with `make data`.

### Model pilot

Only the command with `--live` can spend API credits. Set `DEEPSEEK_API_KEY` in the shell before using it. The default two-model pilot requests up to 108 completions. Each model submits one program per output template and 36 responses for six pairs. The scorer expands those submissions to 72 output trials and 48 member checks per model.

```sh
.venv/bin/python -m benchmark.run --directory runs/pilot --profile pilot --rule-tokens 256 --rule-format original --live
.venv/bin/python -m benchmark.grid runs/pilot --model deepseek-flash
.venv/bin/python -m benchmark.grid runs/pilot --model deepseek-v4-pro
make report
```

The grid commands are optional offline sweeps. They evaluate the same programs on every configuration. `make report` validates the local ledger and writes `runs/pilot/report.md` and `runs/pilot/report.json`. Keep generated submissions and run logs out of version control. See the [runner guide](docs/running.md) for custom models, offline rescoring, costs and controls.

### All 36 rule pairs

New rule runs use a 1,024-token cap and a shared ASCII JSON array instruction. The pilot above retains the earlier protocol. Run both models on all four evidence conditions without Docker:

```sh
.venv/bin/python -m benchmark.run --profile full --suite pairs --directory runs/pairs-full --rule-tokens 1024 --rule-format array --workers 4 --live
make report RUN=runs/pairs-full
```

## Experimental Evidence

H1 requires independent coding scores and a matched model panel. H2 can be evaluated on frozen programs from the public pilot. H3 needs a matched training comparison and sealed task families. The analyzer leaves unavailable estimates null.

Build the English manuscript with `make paper` and Tectonic. On a fresh machine run `make paper TECTONIC_FLAGS=` once to fetch missing TeX resources. The compiled draft is written to `output/pdf/code-to-everything.pdf`.
