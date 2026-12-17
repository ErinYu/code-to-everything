"""Published protocol. Every rule needed by a solver is in its instruction."""

DOMAINS = {
    "reservoir": ("Catchment dispatch", "water level", "rain gauge", "pump vibration", "release"),
    "fleet": ("Dock balancing", "vehicle inventory", "traffic sensor", "gate pulses", "rebalance"),
    "grid": ("Island microgrid", "battery charge", "solar exposure", "demand tone", "discharge"),
    "rover": ("Survey rover", "ring position", "terrain grade", "wheel slip", "advance"),
    "habitat": ("Acoustic wildlife station", "detector readiness", "canopy contrast", "call energy", "listen"),
    "stage": ("Projection rehearsal", "scene index", "light cue", "beat strength", "cue"),
}

# Every expression is a trusted constant in the program, never a runtime string from a device.
LAWS = {
    "reservoir": ("min(4,max(0,x+v-u-b-(w==3)))", "z+u+a>=4", "4*u-abs(z-2)*2-5*(z==0)-w*c"),
    "fleet": ("min(4,max(0,x+u+b-(v+a)%4))", "x+u<w+c", "3*min(x+u,v+a)-u*u-2*abs(z-w)"),
    "grid": ("min(4,max(0,x+v+b-w-u))", "x+v+a<w+u", "5*min(x+v,w+u)-4*max(0,w+u-x-v)-u-c*z"),
    "rover": ("(x+(1-2*a)*(u+v)-b*(w+1))%5", "(z+w+c)%5<2", "6*(z==v)-abs(z-w)-u*u+3*b"),
    "habitat": ("(x+1+v+a)%5 if u==0 else max(0,x-u-b)", "x+w+u>=4+a", "u*(2*w+c)-3*max(0,u-x)-abs(v-z)"),
    "stage": ("(x+(v^w)+u*(1+b)+c)%5", "(x+z+w+a)%3==0", "4*(z==w)+(v+1)*(u==b)-abs(x-z)-a*u"),
}
CHECKS = ["evidence", "events", "decision", "certificate", "video", "audio"]
AXES = ["base", "A", "B", "AB", "ties", "shift", "boundary", "transfer"]

PROBE = """## Active diagnosis with one unreliable reading
The fixed hidden mode h is one of 0..7. Probe i resets to x=rows[i][0],
uses u=rows[i][1], and returns observation o from events[i][h][x][u].
Its fee is rows[i][2] plus switch if the last probe was in a different
bank (bank = i%3). There is no initial switch fee. Repetition is allowed.
The signature of h is its eight truthful probe bits in probe order.

Identify the true SIGNATURE, even if the instrument may invert at most
one answer over the entire interaction. Maintain candidates (h,l) with
l lies used, initially (h,0) for all h. On receiving bit d add int(d!=o)
to l for each candidate and discard those above 1. Stop immediately when
all remaining modes have the same signature. Empty branches are absent.
To ensure progress, a probe is legal only when every nonempty child has
strictly smaller potential, the sum of 2-l over remaining candidates.
If unsolved, some probe distinguishes two remaining signatures.

Minimize worst total fee over all possible observations. Return decision
as [minimum_fee,number_of_optimal_trees_modulo_1000000007].
A tree chooses a probe at each nonterminal history and a subtree for
each possible reported bit, with bit labels distinguished. A terminal has
one tree. Count ALL minimizing trees. A branch may spend spare budget
even if its subtree is locally suboptimal. For each i, certificate[i]
is [minimum_fee_if_first_i,number_of_trees_with_first_i_at_the_GLOBAL_minimum_modulo_1000000007].
For an illegal first probe or a terminal root use [-1,0]."""

CYCLE = """## Periodic constrained dispatch
Plan T=8*cycles commands. At tick t use i=t%8 and the announced mode
h=rows[i][0]. Start at x=start and require the state after tick T-1
to equal start. The next state is z. Reward is r minus switch if u
differs from the previous command. Previous at tick 0 means tick T-1.
Use command 1 exactly quota times. Circular constraints on EVERY triple
of consecutive commands, including those spanning the seam, are as follows.
The triple must contain a nonzero command and at most one 2. Adjacent
commands cannot both be 1, including across the seam.

Maximize total reward. Distinct strings are distinct schedules, including
rotations when their strings differ. Return decision as
[best_reward,number_of_maximizers_modulo_1000000007,lexicographically_smallest_maximizing_command_list].
If infeasible use [null,0,[]]. For i=0..7, certificate[i] is a list
in increasing t=i,i+8,... below T. Its entry for t is a list for u=0,1,2
of [best_reward_if_forced,number_of_maximizers_if_forced_modulo_1000000007]
when command u is required at tick t. Use [null,0] for an infeasible
constraint. Optimize afresh under each constraint. Only rows[i][0] is
used here. Input sizes are small but enumerating all 3**T strings is not."""

SHIELD = """## Robust feedback under persistent uncertainty
The adversary selects h in 0..7 once at reset. Its initial state is
rows[h][0]. Neither is revealed. The controller starts with fuel units
of energy, capped at 4. Each tick choose u no greater than current energy,
then update energy to min(4, energy-u+int(u==0)). At t use i=t%8.
Apply events[i][h][x][u], update x to z and observe ONLY o. The earned
reward r, state and mode stay hidden. Deduct switch from reward when
the command changes from the previous tick. No deduction at tick zero.
Each possible h accumulates its own total reward over the full horizon.

A deterministic policy can use its entire command and observation history.
It must pick one action per reachable history. No choice is counted on
impossible branches. Count different policies on their induced trees, with
distinct bit labels on branches. Maximize minimum accumulated reward over h.
For each i=0..7, independently solve the prefix horizon L=depth+i after a
fresh reset. certificate[i] is a list for u=0,1,2 of
[best_guaranteed_total_if_first_u,number_of_policies_attaining_that_forced_optimum_modulo_1000000007].
Use [null,0] for an unaffordable command. Count every tree achieving
the guaranteed total, including policies with slack on easier branches.
Return decision for the longest horizon only as [best_guaranteed_total,
bitmask_of_all_optimal_first_commands,number_of_optimal_policies_modulo_1000000007].
Command u sets bit 2**u. A positive count can be zero modulo the modulus.
Only rows[h][0] is used here."""

ROLES = {"probe": PROBE, "cycle": CYCLE, "shield": SHIELD}

PROMPT = """# {title} / {role}

Build a deterministic controller and an audiovisual audit trail. Write
/app/main.py in Python 3.11. Read one JSON object on stdin. Produce
result.json, atlas.png and mix.wav in the current working directory.
Pillow and NumPy are available. No network. One CPU, 1 GiB, 20 seconds
per input. In /app run python main.py < example.json then python smoke.py.
One unmodified program must work on new recordings and sensor interventions.

## Sensor fusion
The state x represents {state}. Command u is a discrete {action} setting.
v measures {vision} and w measures {sound}. Input keys png and wav are
standard base64 strings. The RGB PNG is 8 by 64. Tile i covers y=8*i..8*i+7.
The WAV contains 64 frames of signed 16-bit stereo PCM at 8000 Hz.
L and R are the two channels at frames 8*i through 8*i+7, locally indexed 0..7.
Read all eight tiles i=0..7. In each tile let P(j,k,d) be channel d (RGB
indices 0,1,2) at horizontal j and LOCAL vertical k. Use signed mathematical
integers, no overflow. All sums below run t=0..7. Comparisons give 0 or 1.
{sensor}
The input edits gain and gap are bits. For every tile use v=V^(2*gain)
and w=W^gap. ^ means integer XOR. Return evidence as the eight [v,w] pairs.

## Device model
Return events indexed [i][h][x][u] in this order, for all tiles, modes
h=0..7, states x=0..4 and commands u=0..2. Each entry is [z,o,r] giving
next state, observation bit and reward. The following equations are Python
expressions with integer arithmetic and Python precedence. Use the edited
v,w for tile i. Evaluate in order.
{law}
Input rows has eight integer triples. For probe they contain a valid state,
command and fee in 1..5. For cycle the first entry is a mode, for shield
a state. The other entries for these two jobs can be ignored. Additional
integer keys are switch (0..3), start (0..4), cycles (1..5), quota (0..20),
fuel (0..4) and depth (1..4). Use only the keys specified for your job.

{job}

## Output and rendering
Use exactly four keys evidence, events, decision and certificate in
result.json. All numbers in these arrays must be JSON integers. For each i
let D[i] be the 32 unsigned digest bytes of SHA-256 on the UTF-8 encoding of
json.dumps(certificate[i],separators=(',',':')). Index D frames modulo 8
and bytes modulo 32. In atlas.png (RGB, 512 by 48), lay out eight consecutive
64 by 48 frames left to right. For local pixel (p,q) of frame i put
j=(p//4)+16*(q//24). Set RGB to
(D[i][j], D[i-1][(j+1)%32], (D[i][j]+17*v+29*w+q)%256)
with v,w from tile i. For mix.wav use 2133 signed 16-bit stereo PCM sample
frames at 8000 Hz. For sample s=0..2132 let k,f=divmod(30*s,8000).
For channel c=0,1 (left then right), define
M(i)=100*(blue(i,(s+7*c)%64,(s//11)%48)-128)+D[i][(s+c)%32]
using the local atlas blue channel and wrapping frames modulo 8.
Write ((8000-f)*M(k)+f*M(k+1))//8000 with floor division.
Decoded pixels and sample values must match exactly."""
