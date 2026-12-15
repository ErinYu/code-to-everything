# TOE v0.2 public development data

From the repository root, use Python 3.11+ with the standard library. Both commands run offline.

```sh
python -m benchmark.data build
python -m benchmark.data check
```

`build` regenerates the eight files under `data/v0.2/` from the imported
`benchmark.outputs.c2e.tasks` and `benchmark.pairs.paired` modules. It needs
neither the original archive nor model credentials. Keep this directory
dedicated to inputs. Both commands reject unlisted files and symlinks.

`check` is read-only. It regenerates the expected bytes in memory and compares
every file, including the split index and manifest. SHA-256 digests pinned
from the original v0.2 `SHA256SUMS` independently verify all five prompt
files. Editing a prompt and recomputing the manifest will still fail.
The check also runs `paired.tests()` with assertions enabled, including the
two-rule positive control, replay and drift negatives, and invalid expressions.
It runs no candidate Python and writes no scores. Output rendering and grading
are outside this check.

## Files and runner contract

| Path under `data/v0.2/` | Contents |
| --- | --- |
| `outputs/prompts.jsonl` | 18 original records with `id`, `track`, `family` and `prompt` |
| `outputs/configs.jsonl` | 716 unique task and parameter combinations with `id` and `axis` |
| `pairs/{base,placebo,diagnostic,stated}.jsonl` | Original evidence records with `id` and `prompt`, respectively 36, 36, 72 and 72 |
| `splits.json` | `public_dev` → mechanism family → suite → sorted prompt IDs |
| `manifest.json` | Version, split, axis counts, SHA-256 for all seven other files and row counts for JSONL files |

```python
from benchmark.data import read_prompts

for row in read_prompts("outputs"):
    prompt_id, text = row["id"], row["prompt"]
```

Choose `outputs`, `base`, `placebo`, `diagnostic` or `stated`. The iterator
verifies the selected file before yielding only `id` and `prompt`. Send only
the prompt in a fresh context. Keep IDs, family membership and other modes
out of that context. In base and placebo, identical evidence for both rules
shares one ID and one response. The paired scorer handles expansion.

For outputs, reuse one program per prompt. Join `config.task` to the prompt
ID. The configuration ID appends a colon and a zero-based index in the
Cartesian product of the family's parameter domains in declaration order.
Pass only `task` and `params` to the program, adding the simulator's current
`obs` for control tasks. The first value of each domain is nominal. Relative
to that baseline, `base` changes neither field (18), `A` changes the first
(86), `B` the second (104), and `AB` both (508). These labels are independent
of the paired scorer's interventions.

## Split policy

All 11 mechanism groups are **public development only**. Each prompt ID
belongs to one family within its suite. Configurations inherit the prompt's
family. Image, video, audio and joint versions of each of `bounce`, `rotor`
and `musicbox` stay together. All four evidence modes stay together by
family, and `sleeve` also includes `voxel.sleeve`.

There is no training or held-out partition. Reserve any future held-out
evaluation for independently sourced, undisclosed mechanism families.
Splitting these public rows by parameter, track or evidence mode cannot
establish unseen-family transfer.
