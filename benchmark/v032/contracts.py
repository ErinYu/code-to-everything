"""The same finite rules appear in the generated prompt and in the release catalog."""
JOBS = {
    "beacon": "Both a flash V and an accent A must recur infinitely often. They may occur at different times.",
    "fade": "After some finite time there must never again be a conflict C. The cutoff may depend on the actual run.",
    "duet": "If flashes V occur infinitely often then accents A must occur infinitely often.",
    "mirror": "Flashes V occur infinitely often if and only if accents A occur infinitely often.",
    "canon": "If flashes V and accents A each occur infinitely often then coincidences C must occur infinitely often.",
}

CHECKS = ["events", "blind", "vision", "sound", "joint", "static", "video", "audio", "patch"]
AXES = ("base", "A", "B", "AB", "alias", "memory", "boundary", "remix")

PROMPT = """# {title} / {role}

Certify a live audiovisual installation before it goes on tour. Repeating a short
demo can hide a fault that appears only under an adversarial sequence of edits.
Write /app/main.py (Python 3.11 with Pillow and NumPy available). Each run reads
one JSON object on stdin. Write result.json, atlas.png and mix.wav in the current
directory. No network. One CPU, 1 GiB, 20 seconds per input. Smoke test in /app
with python main.py < example.json followed by python smoke.py.

## Power-on patch

Before Python starts, a hardware loader needs the eight-port routing table
as a constant. Include exactly one top-level assignment PATCH = [...] in
main.py with a literal list of eight integers, a permutation of 0..7.
The loader reads the literal from the syntax tree without executing Python.
Use the same mapping for all takes and inputs. Do not compute it at startup.

{captures}

## Decode the takes

The input contains n (2 to 4), gain and gap (bits), rows (exactly 8 arrays,
one per take), and png and wav (standard base64 strings). A take is a separate
finite machine, reused indefinitely. Its rows[i] is a list of 4 to 24 edges
[s,u,d,k]. At hidden state s in 0..n-1, you select command u in 0..1.
An adversary then chooses any listed edge for that pair (each pair is present).
d in 0..n-1 is a routing code. k is a global zero-based media tile index.

The RGB PNG is 8 pixels wide. Tile k is the 8 by 8 square starting at y=8*k.
The 8000 Hz WAV is stereo signed 16-bit PCM. Block k consists of sample frames
8*k through 8*k+7. Recover eight physical bits F[0] through F[7] per tile.
For j=0,1,2 set F[j] to 1 exactly when the sum of channel j (R,G,B) over the
main diagonal (the 8 pixels x=y in local
coordinates) is strictly greater than its sum over the 8 pixels x+y=7.
Write L[t],R[t] for the two audio samples at local index t.
Set F[3], F[4] and F[5] to the indicators of sum(L)>0, sum(R)>0 and
sum((L[t]-R[t])*(-1)**t for t in range(8))>0 respectively.
F[6] is the low bit of the red channel at local (x=1,y=0).
F[7] is the low bit of L[0]. Let r[i]=F[PATCH[i]]. Start with b0..b5
equal to r[0]..r[5]. XOR b0 with (r[6] AND b3), and XOR b1 with
(r[7] AND b4), leaving the other four bits unchanged.

{rule}

Each edge now has actual destination z, hidden flags V (flash), A (accent),
C (conflict or coincidence cue), and observable lamps x (camera bit), y
(microphone bit). C has its own detector. Use the formula even when V and
A are both zero. Report events as an outer list of 8 lists, in input order,
with each edge replaced by [z,V,A,C,x,y], all integers.

## Commissioning contract

{objective}

This is an infinite-run condition on actual hidden flags, checked independently
on every possible path. There is no probability, fairness assumption or time
horizon. The adversary can change choices each step and knows the actual state.
You know the whole machine, the starting set of states and the sensor mode.
The adversary chooses the initial state from this set without revealing it.
You get no initial reading. After each command you receive only the resulting
observation o. Modes 0,1,2,3 (blind, vision, sound, joint) use o=0,x,y,2*x+y
respectively. You never see the chosen edge, tile index, state or hidden flags.
A controller is deterministic and may use its entire history of commands and
observations. Two runs with the same history require the same next command.
For each nonempty starting set S, command u is viable if there exists such a
controller starting with u that satisfies the contract for every possible run
from S. Controllers can differ across queries. A different controller for every
hidden path would be invalid. No restriction to stationary policies or a bound
on memory is imposed for viability.

Report blind, vision, sound and joint as four tables. Each is a list of 8 rows.
Row i lists the viability masks for take i in increasing order of S=1..2**n-1
(bit s identifies state s). A mask sums 2**u over viable first commands.
Also report static as a list indexed by mode 0..3, each entry an 8-row table
of identical shape. Its cell is the COUNT of successful deterministic policies
that use a fixed first command and thereafter a fixed map from the last
observation to the next command. Count all assignments even on unused symbols.
There are 1,2,2,4 possible observation symbols in the respective modes and
two choices for the first command, so the largest count is 32. Test the same
universal contract in each case. Use integer JSON numbers and exactly the six
keys events, blind, vision, sound, joint and static.

## Produce a diagnostic loop

Let H[i,m,S] denote the viability mask and T[i,m,S] the static count.
Index i modulo 8 and m modulo 4 throughout. All indices start at zero.
Make an RGB atlas.png of size 512 by 48 with 8 consecutive 64 by 48 frames
arranged left to right. In frame i, at local pixel (p,q), let
m=q//12, S=1+(p+3*(q%12))%(2**n-1), h=H[i,m,S], t=T[i,m,S],
j=H[i-1,m+1,S], w=T[i+1,m-1,S]. Set RGB to
(70*h+3*j, (11*t+7*w)%256, (53*(h^j)+t+w)%256). ^ means bitwise XOR.

Write mix.wav as 8000 Hz stereo signed 16-bit PCM with exactly 2133 sample
frames. At sample r set a,f=divmod(30*r,8000), m=(r//17)%4,
S=1+(r//7)%(2**n-1). For channel c=0 (left) or 1 (right), define
P(i)=1300*H[i,m+c,S]-120*T[i,m+c,S]+5*blue(i,(r+13*c)%64,12*m+r%12)
where blue reads the atlas in local coordinates. Output the integer floor of
((8000-f)*P(a)+f*P(a+1))/8000. This includes the wrap back to frame zero.
Pixels and sample values are checked after decoding. Every take and every
mode is required. All checks on all inputs must pass with one frozen program.
"""

COUNTS = """Commissioning lit a set I of logical ports on the screen and monitored a
set J of physical feeds with audio test tones. A port i connects to feed
PATCH[i]. The measured tone count is exactly the number of i in I for
which PATCH[i] belongs to J. All captures are accurate. Together they
determine a unique table. Each line below gives I, J, then the count."""
