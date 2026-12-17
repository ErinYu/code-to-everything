# Separating Inference from Execution in Audiovisual Code Generation

[Read the manuscript](../../output/pdf/code2everything-inference.pdf) · [Download the TeX source package](../../output/arxiv/code2everything-inference.zip?raw=1) · [Task outcomes](observations.csv) · [Benchmark protocol](../../docs/harbor-v032.md)

This is a manuscript for author review. It has no arXiv identifier. The earlier [survey and protocol](../../output/pdf/code-to-everything.pdf) is maintained separately.

## Build the paper

From the project root with Tectonic and a Python environment available, run

```sh
make setup
make preprint TECTONIC_FLAGS=
make preprint-sources
.venv/bin/python -B -m benchmark.v032.analysis
```

The optional empty `TECTONIC_FLAGS` lets Tectonic fetch missing standard TeX packages on first use. Subsequent builds use the local cache. The source ZIP contains the six TeX inputs at the root. Compile `main.tex` twice with a current LaTeX installation or use Tectonic. References are embedded and need no bibliography service.

## Reading the data

Each row represents one scored task under one prompt condition. There are 30 development and 30 private tasks. The 18 rows labeled `counts` are a development comparison matched by device and objective to the phase tasks. The other 12 development answers are shared between versions and appear once. Each device identifier is local to its split. Public device IDs D1 through D6 follow the alphabetical order of the catalog's `family` field.

To recover the earlier comparison prompts, run `.venv/bin/python -B -m benchmark.v032.seeds > counts.jsonl`. The command checks the entire 30-row catalog against the original SHA-256 before writing to stdout. Use only the 18 rows with `tier` equal to `group` for the paired comparison. The verifier and recordings are identical for each matched pair.

For the model experiment the collector prefixed each instruction with the following text and saved the completed reply verbatim. It requested `gpt-6.3-astra` with medium reasoning effort in a fresh ephemeral Codex CLI session. No tools or feedback were allowed.

> This is a single-response file submission. A harness will save your entire final reply verbatim at the requested location. Return only the file contents, no Markdown fences, commentary or file path. Do not use tools, run commands, access files, or ask questions. There is no second attempt.

## Outcome columns

- `passed` records whether all nine checks succeeded on all eight inputs. The individual check columns record whether the corresponding check succeeded on every input.
- `edit` records whether the submitted permutation was correct, replaced or ineligible. `replay` records a second execution on the same inputs. A replacement changes the value of the routing assignment only. `replay_runtime` records whether the eight runtime checks all passed in that replay. The original runtime result is derived from the eight original check columns other than `patch`.
- `timeout` and `other_error` count original input executions. `independent_failures` counts inputs that failed without timing out. Collection failures before an answer was produced are described separately in the paper.
- `recollected` identifies a task where the collector had to launch a replacement request after an interruption with no complete answer. Completed submissions were never resampled within a prompt condition.
- `protocol_failure` identifies completed responses discarded by the collector for containing a tool call. These score zero and stay in the denominator. An empty evaluation slot in this case contributes no model runtime error or timeout.

The analysis command checks the device grid and recomputes the paired counts, per-tier and per-objective rates, intervention outcomes and leave-one-device-out sensitivity. The device analysis in Table 3 is independent of model submissions. Run `python -m benchmark.v032.sensors` after building the public benchmark. Private stimuli and model submissions stay on the evaluator machine.

The manuscript lists Ailing Yu without an affiliation. It requires author review and license selection before submission. The repository does not initiate any arXiv upload.
