# Code2Everything v0.4.1 · Wiring and planning

[54 Harbor tasks](../output/harbor-v041/code2everything-v0.4.1.zip?raw=1) · [Task catalog](../data/v0.4.1/) · [Protocol fingerprint](../data/v0.4.1/holdout.json) · [Held-out outcomes](../data/v0.4.1/outcomes.csv) · [Paper supplement](../output/pdf/code2everything-v04.pdf)

The four models completed a [broader study](harbor-v04.md) before this challenge was designed. GPT-6.3 Astra passed all 36 of its planning prompts. This follow-up restores an installation step from [v0.3.2](harbor-v032.md) and makes it control how the planner pairs video with audio. Each task has a new device, recordings and calibration measurements. We fixed the challenge protocol and manifest locally before collecting any of its model responses. The 30–50% target applies to GPT-6.3 Astra on all 18 challenge tasks. The original 72 results remain separate.

## What a program must do

A camera feeds eight tiles in time order. A recorder returns eight physical blocks of stereo audio. Before processing the first frame the device loads an eight-element routing table from a top-level literal in the source. If the entry at index 2 is 5, the program must pair the third tile with the sixth sound block. A valid table is a permutation of 0 through 7.

The program decodes the aligned sensor streams, incorporates new interventions, reconstructs the device transitions and solves one of three planning problems. Its output consists of JSON, an RGB atlas and a stereo recording. Each decision certificate changes the rendered artifacts. The [taxonomy](../data/v0.4.1/taxonomy.json), [synthetic seeds](../data/v0.4.1/seeds.jsonl), [instructions](../data/v0.4.1/queries.jsonl) and [binary rubrics](../data/v0.4.1/rubrics.jsonl) are included in the ZIP.

| Planning objective | Public, exact | Public, noisy | Held out, exact | Held out, noisy |
| --- | ---: | ---: | ---: | ---: |
| Adaptive diagnosis with one potentially false reading | 6 | 12 | 2 | 4 |
| Periodic scheduling with costs and quotas at the seam | 6 | 12 | 2 | 4 |
| Robust feedback under a persistent hidden mode | 6 | 12 | 2 | 4 |
| Total | 18 | 36 | 6 | 12 |

The six settings are catchment management, vehicle balancing, microgrids, rover navigation, wildlife monitoring and stage projection. Each setting contributes one held-out installation per objective. The exact condition gives four individual connections plus group counts. The noisy condition gives three sweeps of ten parity readings with one inverted bit in each sweep. The hidden mapping is unique in both conditions. These conditions balance the objectives and domains, but use different installations. They are not matched trials of a single noise intervention.

The evaluator checks the mapping, sensor readings, transition table, decision, certificate, decoded pixels and decoded audio for each of eight inputs. The same mapping is checked eight times. The partial reward is the mean of 56 binary checks and does not represent 56 independent trials. The primary metric is the fraction of tasks passing everything on the first completed response. Eight input checks of the mapping can also fail if the program cannot run.

## Build and verify

Use Python 3.11 or newer. Containerized grading needs Docker. From the repository root run

```sh
make setup
make harbor-v041
make harbor-v041-check
make harbor-v041-controls
make v041-analysis
```

The checker searches all 40,320 permutations independently of the generator. It then physically reorders the WAV and runs the original v0.4 decoder. The resulting readings must match the new verifier across all eight inputs, and using the original order must change some readings. The three Docker controls use a reference solution, a blank submission and a program that ignores both sensor edits.

Unzip the archive and run these commands from the extracted folder. The agent should receive only its own instruction and environment. The tests and solutions are evaluator material.

```sh
harbor lint --select ALL tasks/*
harbor run -p tasks -a oracle -n 2
```

## Collection

The solver sees the written instruction and cannot call tools. Its program sees the recordings in the offline evaluator. Each program has the same 20 seconds per input as in v0.4. Both GPT configurations use medium reasoning effort. DeepSeek uses temperature zero with thinking disabled and a 12,288-token output limit. Provider defaults and compute budgets differ. The [additional DeepSeek reasoning control](../data/v0.4/thinking.csv) belongs only to the earlier 18 matched evidence prompts.

For a bounded live run on the public tasks, use the credentials and environment described in the [v0.4 guide](harbor-v04.md). For example, the following commands collect and score the public tasks for one model.

```sh
.venv/bin/python -B -m benchmark.v04.collect --routing --model deepseek-flash --limit 54 --workers 2 --live
.venv/bin/python -B -m benchmark.v03.grade --routing --run runs/v041-dev/models/deepseek-flash
```

For a new private evaluation use a fresh checkout. Generate the held-out split once and retain the new manifest digest and catalog locally. Random splits will differ from the published run. Never regenerate a split in response to measured model performance.

```sh
.venv/bin/python -B -m benchmark.v041.build --private --init
.venv/bin/python -B -m benchmark.v041.build --private --check
.venv/bin/python -B -m benchmark.v041.check --private
```

For each model in the [protocol](../data/v0.4.1/holdout.json), run the public collection and grading commands with `--private` added to both commands, a collection limit of 18, the corresponding model identifier, and the run path under `runs/v041-private/models/`. To audit the complete panel and compute the diagnostic below, use a new CSV path.

```sh
.venv/bin/python -B -m benchmark.v041.report --replay --out runs/replication.csv
.venv/bin/python -B -m benchmark.v041.analysis --csv runs/replication.csv
```

## Interpreting errors

The [CSV](../data/v0.4.1/outcomes.csv) contains one record per configuration and task. The seven check columns count successful inputs out of eight. Errors include program exceptions and rejected outputs. Timeouts count only wall-limit violations. Token counts come from each provider. Empty token fields indicate unavailable counts.

The `literal` field independently inspects the original source. It records a correct permutation, a wrong permutation, or a missing or invalid assignment. For every wrong permutation the diagnostic replaces just its literal bytes with the correct list and repeats the same eight inputs in isolation. It verifies the original hash and never changes the frozen submission. The `replay_pass` and `replay_timeouts` fields are empty for ineligible tasks. Recovery measures whether one substitution suffices for this program and these inputs. It does not show that a model can infer the mapping given a second attempt.

The `runtime_only` count in the analysis records failed tasks where all six runtime checks passed on all eight inputs. The submitted program can infer a second map at runtime, but a correct rendered output does not fix the loader's earlier configuration. GPT-6.2 Astra produced correct runtime outputs on all 18 tasks while passing the full contract on 6. The literal-only intervention recovered the other 12. DeepSeek Flash and V4 Pro each hit the wall limit on one input. Both programs failed checks on their other seven inputs as well.

All outcomes are descriptive. Model responses were sampled once. Domain laws and the legacy commissioning protocol were reused. Private mappings, inputs and programs stay outside the public release. The model could in principle implement an exhaustive search given tool access. The study does not evaluate that setting.
