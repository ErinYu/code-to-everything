"""Author-visible installation contracts and score axes."""

AXES = ["dry-A", "dry-B", "dry-C", "camera", "stereo", "both", "echo", "repatch", "extension"]
CHECKS = ["pixels", "pcm", "feedback"]
FAMILIES = {
    "line": ("Studio alignment", "anchor", 0, 0),
    "loop": ("Touring stage", "loop", 0, 0),
    "relay": ("Relay diagnostics", "loop", 2, 0),
    "splice": ("Archive restoration", "loop", 4, 1),
    "mesh": ("Mobile projection wall", "loop", 7, 1),
    "vault": ("Damaged patch cabinet", "loop", 11, 1),
    "duet": ("Unlabelled duet", "crosstalk", 2, 0),
    "crowd": ("Shared return bus", "crosstalk", 5, 0),
    "spill": ("Monitor spill", "crosstalk", 8, 0),
    "bleed": ("Backstage bleed", "crosstalk", 12, 0),
    "prism": ("Roaming capture deck", "recorder", 3, 0),
    "hall": ("Unmarked concert hall", "recorder", 8, 0),
    "festival": ("Festival changeover", "recorder", 13, 0),
    "arena": ("Arena relay wall", "recorder", 17, 0),
    "beacon": ("Beacon diagnostic", "recorder", 4, 0),
    "scope": ("Shared indicator", "recorder", 9, 0),
    "monitor": ("Intermittent stage monitor", "recorder", 13, 0),
    "blackout": ("Blackout rehearsal", "recorder", 18, 0),
    "encore": ("Encore remaster", "recorder", 6, 0),
    "dubbing": ("Dubbing stage", "recorder", 9, 0),
    "delay": ("Delay line rehearsal", "recorder", 12, 0),
    "broadcast": ("Broadcast handover", "recorder", 15, 0),
    "reel": ("Loose reels", "recorder", 5, 0),
    "rewind": ("Rewound field tapes", "recorder", 8, 0),
    "spliceout": ("Out-of-order takes", "recorder", 11, 0),
    "archive": ("Unslated archive", "recorder", 15, 0),
    "rushes": ("Mixed rushes", "recorder", 6, 0),
    "remix": ("Remapped takes", "recorder", 9, 0),
    "spliceover": ("Studio crossover", "recorder", 12, 0),
    "aircheck": ("Unlabelled aircheck", "recorder", 15, 0),
    "sync": ("Clock reconstruction", "recorder", 7, 0),
    "duplex": ("Duplex recorder", "recorder", 10, 0),
    "palindrome": ("Reversible console", "recorder", 13, 0),
    "master": ("Master tape recovery", "recorder", 16, 0),
    "track": ("Detached soundtracks", "recorder", 7, 0),
    "drift": ("Drifting recorders", "recorder", 10, 0),
    "cutback": ("Cutback recording", "recorder", 13, 0),
    "premiere": ("Premiere restoration", "recorder", 16, 0),
}

# A second independent patch schedule for the two labelled returns and
# a shared lead-in before the three unlabelled routes.
REPATCH = {"encore": (3, 2), "dubbing": (4, 3), "delay": (5, 4), "broadcast": (6, 5)}
LOOSE = {"reel": (2, 2), "rewind": (3, 3), "spliceout": (4, 4), "archive": (5, 5)}
POOL = {"rushes": (2, 2), "remix": (3, 3), "spliceover": (4, 4), "aircheck": (5, 5)}
PAIRED = {"sync": (3, 2), "duplex": (4, 3), "palindrome": (5, 4), "master": (6, 5)}
SPLIT = {"track": (3, 2), "drift": (4, 3), "cutback": (5, 4), "premiere": (6, 5)}
PAIRED.update(SPLIT)
POOL.update(PAIRED)
LOOSE.update(POOL)
REPATCH.update(LOOSE)


def names(family):
    return "ABCD" if FAMILIES[family][1] == "recorder" else "ABC"


PROMPT = """# {title} / restore a programmable audiovisual rack

Three independently programmed boards A, B and C route camera and microphone
cues. The original program is gone. Only recordings made through combinations
of boards survive. Recover one executable rack program that will work when
the venue repatches the boards in arbitrary orders. You have Python, NumPy,
Pillow and a public simulator in lab.py. The deliverable is program.json.

Each trial is a loop of 11 ticks on 64 ports. Ports 0..47 are the channels
of a 4 by 4 RGB tile in row-major RGB order. Ports 48..63 are eight pairs
of stereo PCM levels, interleaved left/right. All use the same quantized
levels 0..4. Boards can route between sound and light. Every tick is local
to its trial. No carry between trials on a board.

The file must be a JSON object with exactly keys A, B, C. For each board
write a list of 64 rows indexed by OUTPUT port j. A row is eight integers
[i,a,b,u0,u1,u2,u3,u4]. This board reads INPUT port i. Its value at
output tick t is u[x[i,(a*t+b)%11]], where u is that row's table and x
is the input trial. For each board, the 64 i's permute 0..63. Independently
on every output, a is in 1..10, b in 0..10, and u permutes 0..4.
Routes are executed left-to-right: ABC applies A, then B, then C.
The same board has the same program on every occurrence, including repeats.

Use lab.load() to decode camera.png and sound.wav into a dict of integer
NumPy arrays shaped (20,64,11) in (trial,port,tick) order. Key "input"
is the original recording for ALL routes. The other keys give measured
outputs: {routes}. Missing readings are -1 and impose no constraint.
{errors} The input is exact. No board is faulty in deployment. All three
programs are uniquely determined by the surviving evidence.

lab.apply(program, route, array) simulates a route on uncorrupted inputs.
lab.check(program) returns the number of inconsistent port/tick columns
per recording. Run python lab.py to test program.json. Zero on all
recordings means your program fits the visible calibration.

Deployment checks use unseen loops, separate camera and microphone changes,
solo boards, novel chains and output fed back through the rack. We compare
all rendered RGB values, signed stereo samples and the resulting feedback
state. Only a program correct on every case passes. Equivalent behavior
is accepted. No code, explanations or calibration files in program.json."""
