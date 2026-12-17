# Code2Everything v0.4

The release has three experiments. Each uses its own Harbor ZIP. A task is a prompt and a program interface. The experimental unit is one completed response to that prompt. Device variants and matched prompts share structure, so counting tasks gives a workload size, not an independent sample size.

| Track | Public | Held out | What changes |
| --- | ---: | ---: | --- |
| [Planning](../output/harbor-v04/code2everything-v0.4.zip?raw=1) | 108 | 36 | Six device laws, sensor offsets and three planning objectives |
| [Firmware](../output/harbor-v04-firmware/code2everything-firmware-v0.4.zip?raw=1) | 54 | 18 | Three families of update functions reconstructed from reset experiments |
| [Matched evidence](../output/harbor-v04-channels/code2everything-channels-v0.4.zip?raw=1) | 54 | 18 | Three measurement protocols on each new controller |

The public [planning catalog](../data/v0.4/), [firmware catalog](../data/v0.4/firmware/) and [matched catalog](../data/v0.4/channels/) each include a taxonomy, synthetic seeds, complete queries and binary rubrics. The [private manifest hashes](../data/v0.4/holdout.json) identify the three evaluated packages. The private inputs cannot be reconstructed from those hashes.

## Task design

A reservoir, a vehicle dock, a microgrid, a rover, a wildlife recorder and a projection system provide six contexts. In planning, these use different state transitions, observation bits and reward functions. Each public domain has six instrument profiles, each held-out domain two. Private instruments use new acoustic lags, camera configurations and rule parameters. The questions share a protocol and the held-out tasks reuse the domain laws. In the two firmware tracks, the six contexts label installations of the same algebraic families.

### Planning

Each submitted program reads an RGB PNG and a signed stereo WAV, reconstructs a transition table and solves a control problem. The required atlas and stereo loop encode the per-tile decisions. The program may perform inference at runtime. No source constant is required. The solver gets the written task during collection. Its program receives the binary recordings during evaluation.

- **Probe** asks for the cheapest adaptive experiment that identifies a hidden signature despite one adversarial bit error. A counting pass must retain every legal tree that meets the root budget, including locally suboptimal branches.
- **Cycle** requests an optimum, the number of optima, a lexical witness and a forced-action table for every tick. Resource quotas, forbidden triples and transition costs cross the seam between periods.
- **Shield** fixes the hidden mode before the first command. Fuel, noisy observations and cumulative rewards constrain the entire policy. The program must count maximizing policies over reachable histories.

The reviewer checks evidence, events, decision, certificate, pixels and PCM. Four inputs share identical recordings under two independent edits, followed by ties, shifted timing, numerical boundaries and a new tape. All 48 checks must pass. Controllers sharing a device may share the same recording. The lower-level checks are correlated when one decoding error affects subsequent artifacts.

### Firmware and matched evidence

The compiler accepts a Python function containing a single straight-line integer expression. The task specifies the language, intermediate range and operation limit. The verifier parses the syntax tree without importing the submission. It executes the circuit over every input combination and two streams of sensor measurements. One stream resets the feedback state each tick and the other propagates it. The 24 checks across eight cases cover an exhaustive sweep in disjoint slices, reset responses and recurrent trajectories. The source need not use the reference coefficients. The simulator handles the media decoding for both hardware tracks.

The firmware panel contains bilinear gain, binary coincidence and nonlinear feedback laws. The first has exact calibration data. The others have one corrupt output. Each device and law gets its own function.

The later matched experiment uses a fresh set of bilinear controllers. It was added in response to ceiling performance on the earlier tasks. A controller has six coefficients in 0 through 6. The generator enumerates all 117,649 possibilities and rejects records without a unique solution. It presents the same controller in three separate sessions.

| Evidence | Measurements | Known error model |
| --- | --- | --- |
| Direct | Six independent resets | Exact |
| Integral | Twelve weighted sums of three resets each | Two readings wrong |
| Threshold | Thirty membership tests in three sweeps | One wrong bit per sweep |

For each triplet, the hidden case file and reference implementation are identical. The six held-out devices give six paired observations per comparison. Noise, length and encoding all change at once. Each change alone remains unidentified.

## Build and verify

Use Python 3.11 or newer and Docker. From the repository root run

```sh
make setup
make harbor-v04
make harbor-v04-check
make harbor-v04-controls
make v04-analysis
```

The checks cover small instances by independent enumeration, the packaged inputs, compiler semantics and exact equality of matched test files. Controls run the reference and blank source for every task. A third control fixes both edits at zero on planning tasks or returns a constant on hardware tasks. Each control must exhibit its expected behavior. The full release keeps all previous versions intact.

Unzip a public archive with normal read and execute permissions. Run the following from the extracted directory. Only the task instruction and the contents of its environment belong in the agent workspace. The archive also contains evaluator-only data, including solutions.

```sh
harbor lint --select ALL tasks/*
harbor run -p tasks -a oracle -n 2
```

The recorded smoke tests used Harbor 0.28.0 and Docker Compose. When the default builder could not reach PyPI, we reproduced the six planning trials with locally cached layers using `DOCKER_BUILDKIT=0 COMPOSE_DOCKER_CLI_BUILD=0`. The other two tracks used the same cached layers. The standard environment image includes Python 3.11, Pillow and NumPy.

## Reproduce the comparisons

The [task outcomes](../data/v0.4/outcomes.csv) include model, track, domain, within-domain device number, role and finish reason. A check column counts correct inputs out of eight. Columns for other tracks are empty. A program that violates the collection protocol earns zero. A truncated reply is scored as received. `errors` counts non-timeout errors on inputs, including compiler rejections. `timeouts` counts only program executions that hit the wall limit. `failed_inputs` includes all unsuccessful cases. The CSV contains no submissions or hidden task identifiers.

`make v04-analysis` verifies the full task grid and reports task counts, check pass counts, device sensitivity by removing one domain at a time, truncation, errors and paired patterns. The [diagnostic table](../data/v0.4/diagnostics.csv) covers only failed planning programs. Its counts come from repeat execution of the same source and inputs. They preserve every original binary check. On each input the diagnostic first records a program exception if present. Otherwise it compares the evidence array to the correct decoder, a decoder with swapped local image axes and one that traverses the alternating diagonal in reverse, in that order. Equivalent arrays can have multiple causes. Diagnostic matches do not establish which line the author wrote incorrectly.

The two GPT configurations requested medium reasoning effort through ephemeral Codex CLI sessions. The two DeepSeek configurations requested temperature zero, thinking disabled and a 12,288-token maximum. The models received identical text for a given task. They could not run tools or see feedback. Client defaults and compute budgets differ. The CLI reports the requested model and its turn events, without a separately attested immutable model snapshot. Report these as configuration results. No model ranking under equal compute is implied.

## Run another model panel

The CLI requires an explicit live flag and per-command request bound. It skips completed responses after verifying their prompt and model. GPT runs need an authenticated Codex CLI at `CODEX_APP_RUNTIME_CLI_PATH`. DeepSeek runs read `DEEPSEEK_API_KEY`. Never put credentials into the task container. To collect the complete **public planning** set with one configuration and score the saved files, use

```sh
.venv/bin/python -B -m benchmark.v04.collect --live --model deepseek-flash --limit 108 --workers 2
.venv/bin/python -B -m benchmark.v03.grade --fusion --run runs/v04-dev/models/deepseek-flash
```

For either hardware track, add `--firmware` or `--channels` to collection, use that flag in place of `--fusion` for grading, and insert `firmware/` or `channels/` before `models/` in the path. Each has 54 public tasks. To grade your own saved programs, provide one `submissions/<task-id>.py` under a fresh run directory. The grading process requires Docker.

For a **new** private split in a fresh checkout, initialize the three random salts once with `.venv/bin/python -B -m benchmark.v04.catalog --init`. Build all three tracks with `--private` on the corresponding Python build commands. Store the new manifest hashes separately. They will differ from the published experiment. Use `--private` for collection and grading, replacing `runs/v04-dev` with `runs/v04-private`. The collector recognizes `gpt-6.3-astra`, `gpt-6.2-astra`, `deepseek-v4-pro` and `deepseek-flash`. After all three panels are complete, `.venv/bin/python -B -m benchmark.v04.report --out runs/new-outcomes.csv` audits each response, source hash, manifest and input check before exporting. Keep new outcomes distinct from the published panel.

## Additional controls

The [thinking control](../data/v0.4/thinking.csv) uses the same 18 matched prompts per DeepSeek model. We enabled high reasoning effort, omitted temperature and retained the same token ceiling. See the [provider configuration](https://api-docs.deepseek.com/guides/thinking_mode/). The original 288 responses and 36 additional responses are reported separately. Use `--channels --thinking` during collection, grade under the separate `channels/thinking/<model>` directory, and use `--thinking` on the report and analysis commands. Token totals are supplied by the CLI or API. Blank reasoning counts indicate unavailable usage fields. Different providers need not count tokens alike.

A separate enumerator reads family labels and extracts calibration measurements from the instruction. It never reads the planted coefficients, hidden test cases or reference programs. Given interpreter access, it can compile a compatible update function. It passed all 144 synthesis and matched prompts across both splits. To reproduce the two public runs, use fresh output directories.

```sh
.venv/bin/python -B -m benchmark.v04.enumerate_laws --out runs/enum-firmware
.venv/bin/python -B -m benchmark.v03.grade --firmware --run runs/enum-firmware
.venv/bin/python -B -m benchmark.v04.enumerate_laws --channels --out runs/enum-channels
.venv/bin/python -B -m benchmark.v03.grade --channels --run runs/enum-channels
```

## Interpreting difficulty

Planning tasks require runtime reasoning about imperfect information and counted policies. Hardware tasks require inference before deployment and use an explicitly constrained expression language. A model can do well on one track and poorly on another. The number of shared measurements and controller families also differs. Report all denominators separately. This release does not calibrate a uniform 30–50% pass rate across tracks, and it does not test learning effects or transfer between training checkpoints.
