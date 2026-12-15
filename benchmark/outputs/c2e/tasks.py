"""Prompt-only task catalogue. No solution or oracle code is sent to candidates."""
from __future__ import annotations
import hashlib
import json
import random

MEDIA = ('bounce','rotor','musicbox')
SOLIDS = ('sleeve','stairs','arch')
CONTROL = ('courier','slider','keydoor')
TRACKS = ('image','video','audio','joint','voxel','control')
TASKS = [f'{track}.{scene}' for track in TRACKS for scene in
         (SOLIDS if track=='voxel' else CONTROL if track=='control' else MEDIA)]
VARIANTS = ('base','A','B','AB')
# Each tuple = nominal, alternative values. A and B alter disjoint fields.
PARAMS = {
 'bounce': {'drop_s':(.44,.36,.38,.40,.48,.50),'restitution':(.70,.50,.54,.58,.62,.78,.80)},
 'rotor': {'first_s':(.25,.11,.15,.19,.33,.37,.41),'period_s':(.60,.46,.50,.54,.67,.71,.76)},
 'musicbox': {'hits':(5,3,4,6,7),'rotation':(0,1,2,3,4,5,6,7)},
 'sleeve': {'outer':(11,8,9,13,14),'bore':(5,2,3,4,6,7)},
 'stairs': {'steps':(5,3,4,6,7),'rise':(3,1,2,4)},
 'arch': {'opening':(10,6,8,12,14,16),'lintel_z':(17,10,12,14,20,22)},
 'courier': {'gap':(2,1,3,4,5,6,7),'goal_y':(6,1,2,3,4,5,7)},
 'slider': {'mirror':(False,True),'turns':(0,1,2,3)},
 'keydoor': {'key_y':(6,1,2,3,4,5,7),'gap':(4,1,2,3,5,6,7)}
}

def quartet(task, seed):
    scene=task.split('.')[1]
    rng=random.Random(hashlib.sha256(f'c2e.1|{scene}|{seed}'.encode()).digest())
    base={k:v[0] for k,v in PARAMS[scene].items()}
    edits={k:rng.choice(v[1:]) for k,v in PARAMS[scene].items()}
    return {variant:{'task':task,'params':{k:edits[k] if ch in variant else base[k]
            for ch,k in zip('AB',base)}} for variant in VARIANTS}

INTRO="""Return one standalone Python 3.11+ source file. You may use the standard library, NumPy and Pillow. No network, precomputed assets, external processes or model calls. Run in an empty working directory. Read a single JSON line from stdin with task and params. Reuse this same program unchanged for every configuration. Inputs are independent. Deterministic output. Do not print explanations. Limit 12 seconds and 16 MiB of total regular output per configuration. RGB denotes opaque 8-bit PNG. Coordinates start at top left with integer pixel centers. Render as close as possible to specified values. Design the unscored visual surroundings freely, avoiding the reserved signal colors."""
EVENTS={
 'bounce':"""A ball drops from rest and latches on contact three. Let d=drop_s, e=restitution. Gravity is constant. Initial height is 91 px, so g=182/d^2. On each contact reverse the incoming speed and scale by e. Emit an event at each of the three contacts, lanes 2,1,0 respectively. Ignore later impacts.""",
 'rotor':"""A rotor moves clockwise at one turn per period_s. Its first crossing of the rightmost point is at first_s, followed by one event every turn. Number these events from i=0. Lane is (2*i+1) modulo 3. Include events at t <= 2.30 seconds only.""",
 'musicbox':"""A mechanical music box has eight time slots j=0..7, centers t=0.15+0.30*j seconds. Let k=(j-rotation) mod 8, n=hits. Strike iff (k*n) mod 8 < n. Lane is (2*k+k//3) mod 3. Order strikes by time."""
}
MOTION={
 'bounce':"Center x=22+60*t, y=118 minus height above ground. Continue horizontal motion after latching.",
 'rotor':"Center follows a circle of radius 51 about (96,72). At the rightmost point it moves downward.",
 'musicbox':"""At strike time center is (44+52*lane,111). Before the first and after the last strike hold that strike position. Between adjacent strikes let u be the elapsed fraction of the interval. Interpolate x by (1-cos(pi*u))/2. Set y=111-78*sin(pi*u)."""
}
IMG="""Make score.png, a 480x144 event strip spanning 2.4 s. Draw one filled mint disk of radius 7 at (200*t,112-40*lane) per event. No other mint marks. Mint is #41edc2. Disk centers within 3 px."""
VID="""Write frames/000.png through frames/071.png, 192x144 at 30 fps, frame i at t=i/30. In every frame draw a filled mint (#41edc2) disk of radius 8. Center error <= 3 px. On the single nearest frame to each event (round halves up, clamp to last), light a filled amber (#ffbc52) 13x7 pixel rectangle centered at (44+52*lane,135). No other amber or mint marks. All flashes must be on the correct frame and lane."""
AUD="""Write sound.wav, 2.4 s mono signed 16-bit PCM at 16000 Hz. At each event start a clean 80 ms tone with dominant frequency for lane 0/1/2 = 440/660/880 Hz. Use a short attack (<=2 ms) and release, peak 0.35..0.85. Silence elsewhere. Onset error <=70 ms, frequency error <=15 Hz. No overlap or extra notes."""
JOINT="""All three filesets must represent the same performance. For each event the spread between observed disk time, flash time and tone onset must be <=40 ms. Lane identity must agree across all three."""
VOX="""Write solid.npy as a binary NumPy uint8 array of shape (32,32,32) indexed [z,y,x]. Coordinates x,y,z are integer voxel indices 0..31. Occupy exactly the requested solid with 1 and leave the rest 0. Bounds are inclusive unless stated otherwise."""
SHAPE={
 'sleeve':"Make a hollow cylinder 4<=z<=27 around (15.5,15.5). Keep voxels whose planar radius r satisfies bore<=r<outer.",
 'stairs':"Build steps treads, indexed i=0..steps-1. Tread i is a solid column spanning x=2+4*i through 5+4*i, y=6..25 and z=0 through (i+1)*rise-1.",
 'arch':"Extrude a rectangular doorway. Start from x=3..28, y=8..23, z=0..26. Remove voxels with abs(x-15.5)<opening/2 and z<lintel_z, through the full depth."
}
POLICY="""Control a simulated agent on a fully visible 9x9 board. This is an interactive stdin/stdout session. The initial line also contains obs, and every subsequent line has the same schema with updated obs. obs.rows is a list of strings (# wall, . floor, G goal, K key, D door). obs.pos is [x,y]. obs.key is boolean. Print exactly one plain action U/D/L/R per input line and flush, then read again until EOF. Up decreases y. Never attempt a blocked or off-board move. Reach G within the optimal number of actions plus 2. The simulator owns all state transitions."""
RULES={
 'courier':"Move one cell per action. The wall has one opening. Replan from the observed position.",
 'slider':"Each action slides in that direction until the next cell would be blocked. You can stop only against a wall. Win only by STOPPING on G. An action producing zero displacement is invalid.",
 'keydoor':"Move one cell per action. Entering K collects a persistent key. You may enter D only after collecting K. Reach G holding the key."
}

def prompt(task):
    track,s=task.split('.')
    sections=[INTRO]
    if track=='voxel': sections.extend([VOX,SHAPE[s]])
    elif track=='control': sections.extend([POLICY,RULES[s]])
    else:
        sections.extend(['Duration 2.4 seconds. Lanes are zero-based.',EVENTS[s]])
        if track in ('image','joint'): sections.append(IMG)
        if track in ('video','joint'): sections.extend([VID,MOTION[s]])
        if track in ('audio','joint'): sections.append(AUD)
        if track=='joint': sections.append(JOINT)
    sections.append('Allowed parameter values '+json.dumps(PARAMS[s]))
    sample=quartet(task,0)['base']
    if track=='control':
        from .world import World
        sample['obs']=World(sample).obs()
    sections.append('Example input '+json.dumps(sample))
    return '\n\n'.join(sections)

def records():
    return [{'id':t,'track':t.split('.')[0],'family':t.split('.')[1],'prompt':prompt(t)} for t in TASKS]
