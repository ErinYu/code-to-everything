"""Agent-facing specifications. Every bound and tie-break applies to the full grid."""

COMMON = """Save one standalone /app/main.py. Read a single JSON object from stdin in a fresh directory.
Use Python 3.11, standard library, NumPy or Pillow only. No network, subprocesses, external files or calls.
Write only regular files in the current directory (at most 32). The same source runs under every edit.
Limit 20 seconds, 1 GiB RAM and 16 MiB of regular outputs per input. Source limit 1 MiB. No links.
All coordinates, ticks and lanes are zero based. Use integer arithmetic with // denoting floor division.
Input includes gain (4..8), gap (2..5), rows (n ticks of four integers in 0..15). Let x=rows[t].
At each tick derive one cue [lane,level,duration] with lane 0..3, level 1..15 and duration 1..8.
The simulation always runs on every input row, independently of later scheduling choices.
"""

REPLAY = """The archive receives late corrections. Reconstruct the entire original cue list.
Input also has edits, an ordered list of [t,j,value]. Apply each overwrite rows[t][j]=value
permanently in order, including repeats and no-ops. After EACH edit simulate again from the
same initial state. Compare the resulting cue list to the one immediately before this edit.
Record [first changed cue index, last changed cue index, count of changed cues,
sum over all ticks of (new level*new duration - old level*old duration)].
Use [-1,-1,0,0] for no change. The signed sum includes only the difference, not a running total.
Write result.json containing exactly {"original":list of triples,"audit":list of records,
"final":list of triples after all edits}. The diagram is regenerated from these records downstream.
Expect 8..768 ticks and 0..40 corrections."""

CUT = """Prepare a single-channel edit decision list and a fault-tolerance report for every possible
local outage. Up to 18,000 ticks. Input also has a 4x4 nonnegative integer matrix cost (0..15).
A cue starts only at its own tick i. Keeping it occupies [i,i+duration). Omit any cues freely.
A kept cue must finish by n. Occupancy cannot overlap. Its value is 5*level+duration.
Subtract cost[p][j] for each consecutive pair of kept lanes p then j, even across silence.
No entry or exit fee. Score is additive. An empty list earns zero.
For each optimization report a four-integer array [best, ways, air, square]. best is the
exact maximum score. Among ALL distinct optimal lists of starts, ways counts lists, air sums
their total occupied durations D, square sums D*D (square each list's D before summing).
Reduce ways, air and square modulo 1000003, never best. Count the empty list once when
optimal, including ties with nonempty lists. Silence has no decision multiplicity.
Write result.json with wiring and exactly these additional fields:
- value: the four-integer report over all feasible lists.
- starts: lexicographically smallest increasing list of kept start ticks among all optimizers,
  using ordinary Python list order (a proper prefix comes first).
- force: array length n. Entry i is the report with start i mandatory, or null if impossible.
- excerpts: reports in input windows order. The input field windows contains up to 2*n distinct
  or repeated pairs [a,b] with 0<=a<b<=n, in arbitrary order. For each, find the maximum total
  using only cues fully contained in [a,b). No transition fees to or from outside the window.
  Do not trim, shift or resimulate cues. Each excerpt is optimized from scratch conceptually,
  but rescanning every window independently is unlikely to fit the full timeline budget.
- outage: array length n. Entry i is the report forbidding all starts in
  [i,min(n,i+gap+rows[i][0])). Earlier cues may play through the outage and finish after it.
All hypotheticals start from the original instance independently. They alter selection only.
Return exact integer optima; performance on full-length timelines matters."""

STUDIO = """Produce a synchronized stereo mix and frame atlas. Input also has a 4x4 integer cost
matrix (0..15). n is a multiple of 8 from 8 to 192 inclusive. Choose a subset of cues, each
starting at its own tick i and active for i <= t < i+duration. No selected cue may overrun n.
At most three active cues per tick and never two of the same lane. Score each selected cue
2*(level//3)+duration. For each pair of overlapping selected cues subtract
overlap_length*cost[earlier_lane][later_lane].
The installation shares two hard budgets across the WHOLE performance. Each selected cue
consumes level units of light and duration units of voice time. Overlaps consume both cues'
full charges. Sums may not exceed the input fields light (0..640) and voice (0..168).
For each budget, sort ALL distinct maximum-score increasing start lists in ordinary
Python lexicographic order (a proper prefix comes first). The empty list scores zero.
Report [best, count, selected], where count is the number of optimizers capped at 32767
(not modulo), selected is the k-th such list, ONE-based, or null if k exceeds the count.
Input profiles has up to 64 [light,voice,k] triples with caps between zero and the original
budgets inclusive and k between 1 and 32767. For each triple replace BOTH budgets and
return its report in input order. These are independent runs on the same cue sequence.
For the actual audio and video, use the FIRST optimal list under the original budgets.
Write result.json with exactly {"wiring":the panel answer,"value":optimal score,"starts":that list,
"profiles":list of alternative reports}. All outputs must agree with a single scheduling rule.

Video: write atlas.png as one opaque RGB8 PNG, 8 tiles per row in time order, each 64x48 pixels.
Each tick's raw tile starts at RGB (8,12,20). For each active cue in ascending start order, let
i,l,v,d denote its start,lane,level,duration and a=t-i. Its center is
X=(13*l+3*i+(v+1)*a)%64 and Y=7+10*l+((a*a+v)%7). Radius R=2+v%5.
For integer pixels with dx=min(abs(x-X),64-abs(x-X)), dy=abs(y-Y), and dx*dx+dy*dy<=R*R,
composite color (32+13*v,40+55*l,210-12*a) at opacity w=1+((v+d-a)%7).
Each channel becomes (old*(8-w)+color*w+4)//8. Only horizontal distance wraps.
The actual stored tile is (3*raw[t]+raw[t-1]+2)//4 per channel. Use plain background for
raw[-1]. Never feed back a filtered tile. Compute without uint8 overflow.

Audio: mix.wav is stereo signed little-endian PCM16 at 8000 Hz, timeline at 30 ticks/s.
Tick boundary Q(t)=(8000*t+15)//30. Produce exactly Q(n) stereo frames. For a cue and each
absolute sample s in [Q(i),Q(i+d)), let h=s-Q(i), N=Q(i+d)-Q(i), period P=16+4*l.
Let triangle=P-4*abs(((h+v)%P)-P//2) and e=min(32,h+1,N-h).
Add triangle*v*e*(4-l)//2 to the left and triangle*v*e*(l+1)//2 to the right.
Floor each contribution independently, sum all contributions and retain an unbounded dry mix.
For each channel add dry[s-137]//3 to dry[s] (missing history is zero), then saturate once
to [-32768,32767]. No echo feedback. The decoded samples and pixel values must be exact."""

PANEL = """Before simulating, identify the wiring of a replaceable input panel. A null panel
is bypass mode: use rows unchanged and report wiring=[]. Otherwise, the panel object
encodes two UNORDERED point sets, markers and readings. Addresses are integers in
0..p**d-1 and represent d base-p digits, least significant digit first. p=radix,
d=width. A fixed but unknown invertible affine map F(z)=M z+b acts on digit vectors
modulo p, with no carries. Applying F to every marker and encoding the results back
as integers gives the readings set, except that panel.errors (0 or 1) true points
are replaced by that many distinct points outside the true image. No correspondences
are provided. Markers are a uniformly sampled subset, not a designed basis.
Report wiring as the d+1 integers [F(0),F(1),F(p),...,F(p**(d-1))] in that order.
panel.check is the SHA-256 hex digest of those decimal integers joined with commas,
no spaces or newline. It identifies the correct map.
At every tick t use this map on the tick address itself. Replace rows[t][j] by
(rows[t][j]+((F(t) >> (4*j)) & 15)) % 16 for all lanes j exactly once, using the
ordinary binary shifts of the encoded integer F(t) even for ternary addresses.
ALL later references to rows (including outages) use those corrected rows.
Add the field "wiring" to the required result.json fields below even in bypass mode."""

SPARSE = PANEL.replace("(0 or 1)", "(0 or 6)")
FIELD = ("In field replacement mode a compact binary panel takes over: radix 2, width 21, "
         "38 markers, SIX readings replaced. Both modes are required.\n\n")
DENSE_STUDIO = PANEL+"\nTernary panel: radix 3, width 9, 1200 markers.\n\n"+STUDIO
JOBS = {"replay": REPLAY,
        "cut": SPARSE+"\nNormal panel: radix 2, width 21, 760 markers, no errors. "+FIELD+CUT,
        "studio": SPARSE+"\nNormal panel: radix 3, width 9, 1200 markers, no errors. "+FIELD+STUDIO}
CHECKS = {
    "replay": {"original": "Original event stream", "audit": "Effects of each correction",
               "final": "Replayed state after every correction has been applied"},
    "cut": {"wiring": "Identify the binary panel", "value": "Score, multiplicity and two airtime moments",
            "starts": "Canonical optimal schedule",
            "force": "All inclusion counterfactuals", "outage": "All outage counterfactuals",
            "excerpts": "Optimal reports for arbitrary independent cut windows"},
    "studio": {"wiring": "Identify the installed panel", "value": "Exact three-voice objective",
               "starts": "Canonical synchronized starts",
               "profiles": "Score, saturated count and ranked schedule under each resource envelope",
               "video": "Decoded atlas pixels including exposure history",
               "audio": "Stereo PCM samples including echo and saturation"},
}
