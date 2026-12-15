"""Self-contained device, editing and delivery contracts."""
from benchmark.v03.contracts import COMMON, SPARSE, FIELD, STUDIO, CUT, CHECKS as OLD_CHECKS

PATCH = SPARSE + "\nNormal panel: radix 2, width 21, 760 markers, no errors. " + FIELD
MERGE = """Two operators reconstructed the same damaged show from a common tape.
Start with the panel-corrected rows. Fork two independent copies L and R. Apply each
branch's log (left or right) in order. Each record is [a,b,j,k,delta,reverse], with
0<=a<b<=n, j and k in 0..3, delta in -15..15 and reverse in {0,1}. Replace column j
on [a,b) by the previous column k on that interval, reversed if reverse is 1, then
add delta to each copied value modulo 16. Read the whole source before this write.
Each log contains at most 96 records. The two branches never see each other's writes.

Simulate L and R independently from reset, producing triples Lcue[t] and Rcue[t].
A production device must route EXACTLY ONE column per tick from R and the rest from L,
even where readings agree. Input offers[t] is a nonempty list of eligible columns.
Across the full timeline use column j from R exactly quota[j] times, for j=0..3.
Feasibility is guaranteed. Routing t to j costs
  abs(L[t][j]-R[t][j]) + abs(Lcue[t][1]-Rcue[t][1])
  + gain*int(Lcue[t][0]==j) + gap*int(Rcue[t][0]!=j)
  + ((Lcue[t][2]*Rcue[t][2]+j+t) % 5).
Use the independent branch simulations for these costs. Do not feed merged cues back.
Minimize the sum. Among all minimizers use the lexicographically smallest length-n
list of right-hand columns. Construct the merged rows from that route and replay
them with the original gain and gap, from reset at tick zero.

Write these fields in result.json in addition to wiring:
- cost: minimum routing cost. route: the canonical column list.
- forced: n rows of four entries. Entry [t][j] is the minimum FULL cost if route[t]
  is forced to j, or null if forbidden or infeasible. Reoptimize every other choice.
- locked: same table, but also freeze all ticks strictly before t to the canonical
  route. Optimize later choices freely. Costs still include the frozen prefix.
- cues: the full list of triples after merging. Every counterfactual is independent.
"""
LOOP = """Author a seamless loop. Input cost is a 4x4 fee matrix of integers in 0..15.
Use the final cue stream. Each cue starts at its own tick i and, when selected, plays
for d=duration ticks modulo n. A start can be selected at most once. At most ONE
selected cue may cross the seam (i+d>n). At most three active cues per tick, with
distinct lanes. Score each selection 2*(level//3)+duration. For each pair of selected
starts i<j, subtract cost[lane_i][lane_j] times the number of shared ticks. Use this
index order even for overlaps near tick zero. A cue crossing the seam is paid once.
The light and voice budgets cover the whole loop. A selected cue consumes its full
level in light and duration in voice. Totals must not exceed light (0..240) and
voice (0..80). Silence is feasible and scores zero.

For every budget sort ALL optimal increasing start lists in Python lexicographic order
(proper prefix first). Merge the ordering across every possible seam choice. For each
input profiles entry [light,voice,k] independently replace both budgets and return
[optimal score, number of optimal lists capped at 32767, k-th optimal list or null
if fewer than k exist]. There are up to 64 entries. Each budget is nonnegative and at
most the corresponding original budget. Ranks are one-based, from 1 through 32767.

Add value (best original score), starts (FIRST original optimal list), profiles
(the ordered reports) to result.json. The original starts drive both media outputs.
""" + STUDIO[STUDIO.index("Video:"):].replace("a=t-i", "a=(t-i)%n").replace(
    "Use plain background for\nraw[-1].", "Use the raw last tile for raw[-1].").replace(
    "Q(t)=(8000*t+15)//30.", "Q(t)=(8000*t+15)//30 for 0<=t<=n.\n"
    "Beyond n use Q(t)=Q(t-n)+Q(n).").replace(
    "Add triangle", "Accumulate at sample s modulo Q(n).\nAdd triangle").replace(
    "dry[s-137]//3 to dry[s] (missing history is zero)",
    "dry[(s-137)%Q(n)]//3 to dry[s]")

END = "\nUse exactly the named JSON fields. All lists and all integer results must be exact."
JOBS = {
    "cut": PATCH + CUT,
    "splice": PATCH + "Length n is 8 through 24000 ticks.\n" + MERGE + END,
    "encore": PATCH + "Length n is a multiple of 8 from 8 through 96. "
              "Use the simulated panel-corrected cues as the final stream. "
              "Include wiring in result.json.\n" + LOOP + END
              + "\nFor this job result.json has exactly four keys: wiring, value, starts, profiles. "
                "The cue list is internal. Do not include a cues field.",
    "premiere": PATCH + "Length n is a multiple of 8 from 8 through 96.\n" + MERGE
                + "\nUse the merged cues for the following stage. The input cost matrix "
                  "and the output routing cost are separate.\n" + LOOP + END,
}
ROUTE_CHECKS = {"cost": "Minimum total under exact quotas", "route": "Canonical joint routing",
                "forced": "Every unconstrained-prefix intervention",
                "locked": "Every committed-prefix intervention", "cues": "Re-simulation of merged rows"}
MEDIA_CHECKS = {"value": "Cyclic optimum", "starts": "Canonical start sequence",
                "profiles": "Global rank and saturated counts for all budgets",
                "video": "Wrapped exposure and decoded pixels", "audio": "Periodic stereo PCM"}
WIRE = {"wiring": "Recovery of the complete affine panel"}
CHECKS = {"cut": OLD_CHECKS["cut"], "splice": WIRE | ROUTE_CHECKS,
          "encore": WIRE | MEDIA_CHECKS, "premiere": WIRE | ROUTE_CHECKS | MEDIA_CHECKS}
