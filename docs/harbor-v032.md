# Code2Everything v0.3.2

[Public Harbor ZIP](../output/harbor-v032/code2everything-v0.3.2.zip?raw=1) · [Taxonomy](../data/v0.3.2/taxonomy.json) · [Seed records](../data/v0.3.2/seeds.jsonl) · [Queries](../data/v0.3.2/queries.jsonl) · [Rubrics](../data/v0.3.2/rubrics.jsonl)

The device has to work on tour. A controller can see a projection lamp and hear a microphone indicator. It cannot see the physical state behind either reading. The author infers how the ports connect. The submitted program decodes actual image and sound files, decides what a controller can guarantee, and renders the results as a loop. The model in the paper received the written task. The program received the media.

## Workload

Each split has six devices with five objectives each. Each device contributes one direct task with seven single-port matches, one partial task with four single-port matches and group counts, and three phase tasks. In a phase task the instrument records the parity of simultaneous contacts. Each sweep of ten probes has exactly one inverted bit. Enumeration checks that only one of the 40,320 possible maps is consistent with all the evidence.

A hardware loader reads a constant before executing the program. The submission must include a literal permutation named `PATCH`. Tools available to a Harbor agent can make this inference much easier. Report the authoring protocol alongside any pass rate. The sample checker validates runtime artifacts. The separate verifier also checks the boot literal.

| Objective | What every hidden path must satisfy |
| --- | --- |
| Beacon | Both flash and accent recur indefinitely. |
| Fade | Conflicts eventually cease. Different paths may have different cutoffs. |
| Duet | Recurring flashes imply recurring accents. |
| Mirror | Flash and accent recur together in the sense of logical equivalence. Simultaneity is unnecessary. |
| Canon | If both flash and accent recur, the auxiliary cue must also recur. |

Each task has eight inputs. Four share the exact same recordings and cross two binary controls. The others exercise observation aliasing, policy memory, boundary cases and a new recording with both controls active. Each input contains eight small machines with two to four states. There is no long numerical search for a noisy calibration panel. A submission must reason about an unbounded number of steps.

For each starting set compute viable first commands under no feedback, camera alone, microphone alone and joint feedback. Count the policies that succeed using only the last observation after the first command. The RGB atlas encodes the viable actions and counts. Each stereo sample depends on the tables and pixels, including the wrap to the first frame.

## Running the public package

Extract the ZIP with normal directory permissions. Harbor copies the solution directory into a container for the unprivileged oracle. An owner-only extraction mode can prevent that account from reading it. The following commands run from the extracted directory with Harbor 0.28.0 and Docker.

```sh
harbor lint --select ALL tasks/*
harbor run -p tasks -a oracle -n 2
```

Expose only each task's instruction and environment to the author. The ZIP contains tests, reference programs and a catalog for the evaluator. The agent writes `/app/main.py`. A separate verifier environment runs each input in its own working directory with a 20-second wall limit, one CPU, 1 GiB of memory and no network. Prompt generation and program execution are different stages.

## Build and test

Use the repository's pinned Python dependencies with Python 3.11 or later.

```sh
make setup
make harbor-v032
make harbor-v032-check
make harbor-v032-controls
.venv/bin/python -B -m benchmark.v032.sensors
```

The controls run reference programs, empty submissions and a version of the reference with both edits frozen to zero. The last control must pass base and fail the task. The independent checks cover small parity games, periodic physical paths, observation and memory counterexamples, media round trips and the matched input grid. The sensor analysis counts starting sets that require both sensors and those that require history. It uses the package's trusted reference programs.

## Scoring a fixed set of programs

Save one source file per query under `runs/my-run/submissions/<id>.py`. Start a fresh directory for each experiment.

```sh
.venv/bin/python -B -m benchmark.v03.grade --strategy --run runs/my-run --workers 2
.venv/bin/python -B -m benchmark.v03.report --strategy --run runs/my-run
```

Report task pass@1 as the fraction of programs passing every check on every input. The Harbor reward is the mean of nine binary checks across the eight inputs. A timeout earns no credit on its input. The summary separately counts affected programs and inputs. Its timeout upper bound grants every affected program a pass. This is a sensitivity bound.

The exploratory `runtime_passed` count ignores only the boot literal. A program may produce every requested artifact by recomputing the patch after startup and still fail commissioning. This distinction matters for agents without interpreter access during authoring.

To diagnose a complete run, replace a valid but incorrect routing literal with the reference value in a separate copy. Invalid declarations and already-correct programs are unchanged. Keep every diagnostic result separate from the original score.

```sh
.venv/bin/python -B -m benchmark.v032.repair --run runs/my-run --out runs/diagnostic
.venv/bin/python -B -m benchmark.v03.grade --strategy --run runs/diagnostic --workers 2
.venv/bin/python -B -m benchmark.v03.report --strategy --run runs/diagnostic
.venv/bin/python -B -m benchmark.v032.analysis
```

The final command reads the paper's [anonymized observations](../paper/arxiv/observations.csv). It reproduces counts for the published run. Private task IDs, recordings, answer keys and submissions remain outside Git. Private devices have different Boolean mixing laws, gate types and feed permutations. Their task contracts and objective families are shared with development. The [private manifest digest](../data/v0.3.2/holdout.sha256) identifies the frozen split. Only the evaluator with `runs/v032-private/sources/devices.json` can rebuild it using `python -m benchmark.v032.build --private`. The check, sensors, grade, report and repair commands also accept `--private`. Use fresh devices for any future revision informed by these results.
