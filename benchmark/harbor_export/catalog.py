"""Taxonomy -> source seeds -> evidence-specific instructions and rubrics."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from benchmark import data
from benchmark.outputs.c2e import tasks
from benchmark.outputs.c2e.world import World
from benchmark.pairs import paired

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CATALOG = ROOT / "data/code2everything"
TAXONOMY = json.loads((CATALOG / "taxonomy.json").read_text())

CHECKS = {
    "image": {
        "disk_count": "One mint component per event",
        "disk_shape": "Each component is a filled radius-7 disk",
        "time": "Horizontal centers within 3 px of 200 times the event time",
        "lane": "Vertical centers within 3 px of the specified lane",
    },
    "video": {
        "disk_shape": "A filled radius-8 mint disk in every frame",
        "trajectory": "Maximum Euclidean center error at most 3 px",
        "flash_shape": "Each flash fills the specified 13 by 7 amber rectangle",
        "flash_count": "One flash per event",
        "flash_frame": "Nearest frame at 30 fps, ties up and clamped to frame 71",
        "lane": "Flash lanes in event order",
    },
    "audio": {
        "note_count": "One detected burst per event",
        "onset": "Onset within 70 ms (0.5 ms detection tolerance)",
        "pitch": "Dominant frequency within 15 Hz of the target",
        "duration": "Detected burst duration from 72 to 84 ms",
        "level": "Detected peak from 0.34 to 0.86 including tolerance",
        "tone": "At least 90% of spectral power within 35 Hz of the peak",
    },
    "sync": {
        "cardinality": "All modalities have the required event count",
        "binding": "All three observed lanes agree for each event",
        "spread": "Observed times span at most 40 ms per event",
    },
    "voxel": {
        "binary": "Only zero and one in the uint8 array",
        "no_extra": "No occupied cell outside the target",
        "no_missing": "Every required voxel is occupied",
    },
    "control": {
        "legal": "Nonempty action sequence without forbidden moves",
        "goal": "Reach the goal under the scene's stopping and key rules",
        "budget": "Win in at most shortest path length plus two actions",
    },
    "pairs": {
        "preview": "Correct first value on the preview",
        "A": "Correct first value on the x edit",
        "B": "Correct first value on the u edit",
        "AB": "Correct first value when both edits are applied",
        "keep": "Second value stays k on all four inputs",
        "use": "The first u in 0..24 predicted to reach a+3 does so in the true world at a new x",
    },
}


def output_seed(track, family):
    task = f"{track}.{family}"
    example = tasks.quartet(task, 0)["base"]
    if track == "control":
        example["obs"] = World(example).obs()
        mechanism = tasks.RULES[family]
    elif track == "voxel":
        mechanism = tasks.SHAPE[family]
    else:
        mechanism = tasks.EVENTS[family]
    seed = dict(seed_id=task, track=track, family=family, mechanism=mechanism,
                domains=tasks.PARAMS[family], example=example,
                source=f"data/{data.VERSION}/{data.OUTPUTS}#{task}")
    if track in ("video", "joint"):
        seed["motion"] = tasks.MOTION[family]
    return seed


def pair_seed(case):
    family, a, b, k = case
    return dict(seed_id=f"pairs.{family}.{a}.{b}", track="pairs", family=family,
                mechanism=paired.FAMILIES[family][0], constants=dict(a=a, b=b, k=k),
                observations=[
                    dict(x=x, u=u, outcomes=[paired.truth(case, r, x, u) for r in (0, 1)])
                    for x, u in ((paired.inputs(case, 0), 0), (paired.inputs(case, 0), 1),
                                 (paired.inputs(case, 1), 0))
                ], source="benchmark/pairs/paired.py#instances,inputs,truth")


def seeds():
    for track, spec in TAXONOMY["tracks"].items():
        for family in spec["families"]:
            if track == "pairs":
                for case in paired.instances():
                    if case[0] == family:
                        yield pair_seed(case)
            else:
                yield output_seed(track, family)


def output_prompt(seed):
    track = seed["track"]
    parts = [tasks.INTRO]
    if track in ("control", "voxel"):
        parts.extend([tasks.POLICY if track == "control" else tasks.VOX, seed["mechanism"]])
    else:
        parts.extend(["Duration 2.4 seconds. Lanes are zero-based.", seed["mechanism"]])
        if track in ("image", "joint"):
            parts.append(tasks.IMG)
        if track in ("video", "joint"):
            parts.extend([tasks.VID, seed["motion"]])
        if track in ("audio", "joint"):
            parts.append(tasks.AUD)
        if track == "joint":
            parts.append(tasks.JOINT)
    parts.extend(["Allowed parameter values " + json.dumps(seed["domains"]),
                  "Example input " + json.dumps(seed["example"])])
    return "\n\n".join(parts)


def pair_prompt(seed, mode, rule):
    c = seed["constants"]
    lines = [seed["mechanism"], paired.CONTRACT, f"a={c['a']}, b={c['b']}, k={c['k']}."]
    if mode == "stated":
        lines.append("Use the " + ("first", "second")[rule] + " rule.")
    seen = {"base": [0], "placebo": [0, 1], "diagnostic": [0, 2], "stated": [0]}
    for index in seen[mode]:
        obs = seed["observations"][index]
        lines.append(f"x={obs['x']}, u={obs['u']} gives {list(obs['outcomes'][rule])}.")
    return "\n".join(lines)


def rubric(seed, cases):
    track = seed["track"]
    spec = TAXONOMY["tracks"][track]
    result = dict(artifact=spec["artifact"], capability=spec["capability"],
                  groups={name: CHECKS[name] for name in spec["groups"]},
                  case_count=len(cases), resolved="All required checks pass.")
    if track == "pairs":
        result.update(gate="Invalid programs score zero. Apply all checks to the same program.",
                      aggregation="Equal check weights. Use the best whole compatible member for Harbor. "
                                  "Keep every raw member for research, including both for shared evidence.",
                      compatible_rules=[c["rule"] for c in cases],
                      resolved="All six checks pass for at least one compatible member.")
    else:
        result.update(gate="Execution failure scores zero. Unreadable artifacts fail their group.",
                      aggregation="Mean checks per group, mean groups per configuration, "
                                  "mean configurations per axis, equal mean of the four axes.",
                      axes={a: dict(weight=0.25, count=sum(c["axis"] == a for c in cases))
                            for a in tasks.VARIANTS},
                      fields=dict(zip("AB", seed["domains"])))
    return result


def queries(records):
    originals = {(mode, row["id"]): row["prompt"]
                 for mode in data.SUITES for row in data.read_prompts(mode)}
    grid = defaultdict(list)
    for line in (data.ROOT / data.GRID).read_text().splitlines():
        item = json.loads(line)
        grid[item["task"]].append(item)
    references = {mode: paired.control(mode, "two_rule") for mode in paired.MODES}
    for seed in records:
        track = seed["track"]
        for mode in (paired.MODES if track == "pairs" else ["outputs"]):
            groups = defaultdict(list)
            if track == "pairs":
                for rule in (0, 1):
                    groups[pair_prompt(seed, mode, rule)].append(dict(rule=rule, **seed["constants"]))
            else:
                groups[output_prompt(seed)] = grid[seed["seed_id"]]
            for prompt, cases in groups.items():
                if track == "pairs":
                    pid = paired.hid(prompt)
                    name = f"c2e-{seed['family']}-{pid}"
                    artifact = "answer.json"
                    answer = json.dumps(references[mode][pid]) + "\n"
                    guidance = ("Write only the array to that file. If both rules fit the evidence, "
                                "either complete rule is acceptable. The same expressions must work "
                                "under separate and combined changes of x and u, preserve k, and "
                                "support a consumer searching for u to reach a target.")
                    smoke = "python -m json.tool /app/answer.json"
                else:
                    pid = seed["seed_id"]
                    name = "c2e-" + pid.replace(".", "-")
                    artifact = "main.py"
                    answer = (HERE.parent / "outputs/baselines/reference.py").read_text()
                    guidance = ("Submit only this program. It will run from a fresh directory for "
                                "every allowed parameter combination, with no changes to the source.")
                    smoke = "python -I /app/main.py < /app/example.json"
                if originals.pop((mode, pid)) != prompt:
                    raise ValueError(f"Source prompt mismatch for {pid}")
                limits = "Submit one regular file up to 1 MiB."
                if track != "pairs":
                    limits += " Write at most 256 entries, including directories, without links."
                instruction = (f"Save your submission as '/app/{artifact}'. {guidance} {limits}\n\n"
                               f"{prompt}\n\nCheck the file locally with the following command. "
                               "This only exercises the example or JSON syntax.\n\n"
                               f"    {smoke}\n")
                query = dict(id=name, seed_id=seed["seed_id"], track=track, family=seed["family"],
                             mode=mode, source_id=pid, source_path=f"data/{data.VERSION}/{data.SUITES[mode]}",
                             source_sha256=sha256(prompt.encode()).hexdigest(),
                             submission=artifact, instruction=instruction)
                yield query, rubric(seed, cases), cases, answer
    if originals:
        raise ValueError("Unassigned public prompts")
