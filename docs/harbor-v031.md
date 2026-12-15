# Code2Everything v0.3.1

[Development ZIP](../output/harbor-v031/code2everything-v0.3.1.zip?raw=1) · [Taxonomy](../data/v0.3.1/taxonomy.json) · [Seed records](../data/v0.3.1/seeds.jsonl) · [Queries](../data/v0.3.1/queries.jsonl) · [Rubrics](../data/v0.3.1/rubrics.jsonl)

A device transforms four channels of readings into a sequence of cues. The program must recover its input wiring, simulate the state transitions and perform one production job. Every task is standalone. A single frozen Python file must handle all of its evaluator inputs.

## What changed

[Version 0.2](harbor.md) remains the baseline. [Version 0.3](harbor-v03.md) retains single-branch replays and linear Studio jobs. This challenge keeps all eight development Cut tasks as anchors. Their instructions, test inputs, expected answers and reference source match v0.3 byte for byte. The IDs use the new `c31-` prefix. The other 24 development tasks were written for this version.

| Job | Input executions per task | Output contract |
| --- | ---: | --- |
| Cut | 6 | Find the canonical optimum under switching fees. Report multiplicities and two moments of occupied time for forced starts, outages and arbitrary excerpts. |
| Splice | 8 | Fork the recording, apply overlapping edits and reverse copies, then choose one eligible right-hand column per tick under four exact quotas. Report the cheapest complete route for every possible intervention and repeat with the prior route fixed. Replay the merged readings from reset. |
| Encore | 8 | Allocate three concurrent voices under light and voice budgets. One cue may wrap across the loop boundary. Rank all optimal schedules across different seam choices. Produce an RGB frame atlas and stereo PCM with periodic exposure and echo. |
| Premiere | 8 | Perform the full branch merge and replay before optimizing and rendering the loop. All routing, ranking, image and sound checks must agree with the same solution. |

The advanced tier comprises Splice, Encore and Premiere. This label describes the required work. Difficulty relative to a particular model requires a measured pass rate. Every job includes a field replacement with 38 unlabeled calibration markers and six incorrect readings. The generator checks that the surviving observations span the address space. The clean and compact panels are affine maps over binary digits.

## Reading a run

The development split has 8 devices, 32 programs and 240 executions. Evaluation has 4 new privately authored devices, 16 programs and 120 executions. Each device contributes one task of each type. A private mechanism shares the job contract and scoring protocol with development. Its transition rule is described in its own prompt. Its source, prompts, examples and grading cases remain outside this repository. Only the [evaluation manifest digest](../data/v0.3.1/holdout.sha256) is published.

| Axis | Evaluation condition |
| --- | --- |
| `base`, `A`, `B`, `AB` | Matched recordings. Change gain, gap or both, holding the rest of the input fixed. |
| `stress` | Extended recording, compact panel and corrupted readings. |
| `boundary` | Extreme values, ties and panel bypass. |
| `long_only` | Advanced jobs only. Replay the same corrected long recording as stress with the panel bypassed. |
| `fault_only` | Advanced jobs only. Encode the nominal recording for the compact panel so its corrected rows are identical to base. |

For example, compare `stress` with `long_only` to investigate a failure during calibration. All expected outputs except the wiring must be identical in that pair. Compare `fault_only` with `base` for the same test on the shorter recording. These pairs help localize errors. Execution time includes registration and all downstream work, so they cannot establish a unique cause of failure.

The verifier checks the exact JSON field set and each field's canonical value. For media it decodes pixels and PCM samples. A task's partial reward is the mean fraction of checks passed across its inputs. Report **pass@1** as the number of programs passing every check divided by the total number of tasks. Report development and private results separately. For the two extra diagnostics the denominators are 24 development tasks and 12 private tasks. Never count repeated executions of a program as fresh samples.

For comparisons with the earlier calibration protocol, use one raw Python response per task, medium reasoning effort, no external tools, and no feedback from the verifier. The target range of 30–50% is a calibration goal. Freeze versions, budgets, split membership and model settings before looking at evaluation results. The private set is small and four jobs share each device. Report counts, timeouts and exceptions. Use new private devices for a future revision informed by these results.

## Run with Harbor

Extract the ZIP and open `INDEX.md`. Give each agent only its instruction and its own environment. The ZIP includes evaluator material, so keep the archive, catalog, tests and reference answers out of the agent workspace. From the extracted directory, with Harbor 0.28.0 and Docker installed, run the following commands.

```sh
harbor lint --select ALL tasks/*
harbor run -p tasks -a oracle -n 2
```

Each agent submits `/app/main.py`. Harbor transfers only this file into a separate verifier environment. Each input runs in a new directory without network access, with one CPU, 1 GiB RAM and a 20-second wall limit. Keep concurrency low on shared machines and record the host configuration. A replay under different limits is a diagnostic and must be reported separately.

## Build and verify locally

From a checkout with Python 3.11 or newer, use the following commands.

```sh
make setup
make harbor-v031
make harbor-v031-check
make harbor-v031-controls
```

The generator writes the public catalog and `output/harbor-v031/`. The check rebuilds the package, enumerates small routing and cycle problems, tests rank saturation, compares independently computed video pixels and audio samples, and audits the matched cases and reference anchors. The controls need Docker. The reference must pass every input. An empty submission must earn zero. An otherwise correct submission with fixed gain and gap must pass base and fail the complete task.

For an external batch put one source file per query in `runs/my-challenge/submissions/<task-id>.py`. Use a fresh run directory for each batch. The grader validates the manifest and source digests before using previous scores. The report rejects incomplete runs.

```sh
.venv/bin/python -B -m benchmark.v03.grade --challenge --run runs/my-challenge --workers 2
.venv/bin/python -B -m benchmark.v03.report --challenge --run runs/my-challenge
```

The evaluator machine also supports `python -m benchmark.v031.build --private`, `python -m benchmark.v031.check --private` and the `--private` flag to the two batch commands. These require the private device modules under the Git-ignored `runs/v031-private/sources/`. Do not release that directory, its archives or raw model sessions.
