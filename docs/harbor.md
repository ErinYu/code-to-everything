# Code2Everything · Harbor development benchmark

This package covers the **public TOE v0.2 development split**. Its 234 tasks come from 54 synthetic seeds. Each has one query, a machine-readable rubric, a runnable reference answer, an isolated environment and a deterministic verifier. No model responses or research outcomes are packaged.

## Taxonomy

Classify a seed by the output the consumer needs. The mechanism is a second label shared across tracks. The third label records which inputs or evidence change. A configuration is a test of a frozen submission, not another query.

| Track | Capability | Mechanisms | Seeds | Queries | Scoring unit |
| --- | --- | --- | ---: | ---: | --- |
| image | Event time and lane as spatial marks | bounce, rotor, musicbox | 3 | 3 | One RGB strip |
| video | Motion and event timing | bounce, rotor, musicbox | 3 | 3 | 72 frames |
| audio | Pitch, timbre, onset and duration | bounce, rotor, musicbox | 3 | 3 | One waveform |
| joint | Cross-modal identity and synchronization | bounce, rotor, musicbox | 3 | 3 | Three artifacts plus alignment |
| voxel | Parametric geometry | sleeve, stairs, arch | 3 | 3 | Exact 3D occupancy |
| control | Replanning under movement constraints | courier, slider, keydoor | 3 | 3 | Simulator replay |
| pairs | Rule inference, preservation and inverse use | bell, chart, sleeve | 36 | 216 | One expression pair per evidence string |

H1 uses the six output tracks and needs independent coding measurements. H2 compares nominal and edited inputs and the four paired evidence conditions. For H3, keep all versions of a mechanism together, including both uses of sleeve. All 11 mechanisms are public. None can establish transfer to unseen families.

## From seeds to tasks

Open `INDEX.md` in the unpacked bundle to browse each seed, instruction and rubric by track. The index includes evaluator labels. Keep it outside the agent context.

In the archive, inspect `catalog/taxonomy.json`, then `catalog/seeds/<track>.jsonl`, `catalog/queries.jsonl` and `catalog/rubrics.jsonl`. The source repository keeps the same catalog in `data/code2everything/`. Join the files on `seed_id` and join each query with its rubric on `id`. The latter is also the directory name under `tasks/`. Each query records its source path, source ID and the SHA-256 of its original core prompt.

The source is the project's own TOE v0.2 Research Pack. No external examples, API completions or experiment logs enter generation. Output seeds store mechanism text, parameter domains, nominal inputs and any motion law. Paired seeds store constants and observations under two candidate worlds. Each family supplies 12 distinct choices of a and b. The generator reconstructs prompts from these seeds and verifies the core text against the pinned development inputs before adding the Harbor file contract.

For instance, a bell seed with a = 12, b = 3 and k = 2 has a shared preview at speed 3. A one-tick delay leaves the trigger ambiguous. At speed 6 the timer still triggers at tick 12 while a marker trigger fires at tick 6. This seed yields one base query, one placebo query, two diagnostic queries and two stated queries. The answer is always one pair of expressions. The shared prompts contain neither the other observation nor the world label.

## Run the tasks

The repository build requires Python 3.11+ with the standard library. Run `make harbor` to regenerate the catalog, local tasks and ZIP. Run `make harbor-check` to audit the exported bytes and test the packaged graders against trusted controls in two offline Docker containers, one per dependency set. Run `make harbor-schema PYTHON=/path/to/harbor-venv/bin/python` to validate every task with the official Harbor loader. The build reads the original data without changing it.

Use Harbor 0.28.0 with Python 3.12+, Docker and Docker Compose. Both sandboxes use Docker Compose's `network_mode: none` for offline execution. Other providers must enforce equivalent isolation before accepting untrusted submissions. The agent runs as an unprivileged user. From the **unpacked ZIP root** (or `output/harbor/` in the source checkout), run:

```sh
harbor run -p tasks/c2e-image-bounce -a oracle -n 1 --jobs-dir ../jobs
harbor run -p tasks/c2e-image-bounce -a nop -n 1 --jobs-dir ../jobs
harbor run -p tasks -a oracle -n 2 --jobs-dir ../jobs
```

Keep Harbor job logs outside the generated directory, for example by adding `--jobs-dir ../../runs/harbor` in the checkout. The dataset uses [Harbor task format](https://docs.harborframework.com/tasks/overview) schema 1.4. Each task contains `instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh`, `tests/rubric.json` and `tests/test.sh`. Only the instruction and environment are agent inputs. The [separate verifier](https://docs.harborframework.com/tasks/separate-verifier) receives one file under `/app`. The image build may fetch pinned packages. Run time is offline. Use the container for untrusted submissions. Never mount the dataset root into the agent or run its generated programs on the host.

## Reading a score

The [verifier](https://docs.harborframework.com/tasks/verifier) writes a scalar `/logs/verifier/reward.txt` in [0, 1] and `details.json` alongside it. Inspect the latter for per-check results, source hashes and strict resolution. A missing, empty, symlinked or oversized submission scores zero. Only submit one regular file up to 1 MiB. A Python program has 12 seconds, 16 MiB and up to 256 output entries per configuration. Each configuration starts in a clean directory.

* **Outputs.** Freeze `main.py` and evaluate all 716 configurations across 18 programs. Within a configuration, average binary checks within each group, then average the groups equally. A missing or malformed modality receives zero for that group. For joint tasks the four groups are image, video, audio and synchronization. Average configurations within each axis, then weight base, A, B and AB at 25% each. Strict resolution requires all checks in all configurations. This grid statistic is distinct from the paper's sampled quartet estimator.
* **Pairs.** Parse `answer.json` with the original bounded expression interpreter. An invalid program receives zero. Within a world, weight preview, A, B, AB, preservation and inverse use equally. For base and placebo, either rule is compatible with the evidence. The Harbor reward takes the maximum **whole-world** score, with no mixing of partial checks across worlds. Diagnostic and stated queries have a single compatible world. Strict resolution requires one complete compatible rule. Keep both raw member rows for shared queries. The 36 + 36 + 72 + 72 queries yield 288 member records, 72 per mode. Never use the best-world reward as a measure of identifying a hidden rule.
* **Reporting.** Report tracks and evidence conditions separately. A flat average over 234 tasks overweights the rule probes. The file-based agent protocol permits tools and differs from the direct API pilot. Keep inference budgets, trial counts and sources separate. No pass rate on these controls is a model result.

The archive contains author materials and reference answers. Its `manifest.json` hashes all other payload files. The public split is suitable for reproducibility and development, not confidential evaluation.
