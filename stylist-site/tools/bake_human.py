"""Bake MakeHuman (CC0) body mesh + macro targets into vendor/human/human.{bin,json}.
Usage: python3 tools/bake_human.py base.obj targets.npz vendor/human/human
"""
import sys, json, zipfile, io
import numpy as np
obj, npz, out = sys.argv[1], sys.argv[2], sys.argv[3]
V = []; faces = []; groups = {}; g = None
for l in open(obj):
    if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
    elif l.startswith('g '): g = l.split()[1]
    elif l.startswith('f '):
        idx = [int(p.split('/')[0]) - 1 for p in l.split()[1:]]
        groups.setdefault(g, set()).update(idx)
        if g == 'body': faces.append(idx)
V = np.array(V, np.float64)
NB = 13380
assert max(max(f) for f in faces) < NB
tris = []
for f in faces:
    for k in range(1, len(f) - 1): tris += [f[0], f[k], f[k + 1]]
tris = np.array(tris, np.uint16)
z = np.load(npz)
def target(name):
    i = z[f'targets/{name}.index'].astype(np.int64); v = z[f'targets/{name}.vector'].astype(np.float64) * 1e-3
    d = np.zeros_like(V); d[i] = v; return d
names = {
  'male': 'macrodetails/caucasian-male-young', 'female': 'macrodetails/caucasian-female-young',
}
for gnd in ('male', 'female'):
    for key, t in (('slim', 'averagemuscle-minweight'), ('full', 'averagemuscle-maxweight'), ('athletic', 'maxmuscle-averageweight')):
        names[f'{gnd}_{key}'] = f'macrodetails/universal-{gnd}-young-{t}'
names['female_cup'] = 'breast/female-young-averagemuscle-averageweight-maxcup-averagefirmness'
D = {k: target(v) for k, v in names.items()}
def centroid(gname, d=None):
    s = sorted(groups[gname]); return (V[s] + (0 if d is None else d[s])).mean(0)
JOINTS = ['joint-pelvis', 'joint-neck', 'joint-head', 'joint-head-2', 'joint-l-eye', 'joint-r-eye', 'joint-l-shoulder', 'joint-r-shoulder',
          'joint-l-elbow', 'joint-r-elbow', 'joint-l-hand', 'joint-r-hand', 'joint-l-upper-leg', 'joint-r-upper-leg', 'joint-l-knee', 'joint-r-knee',
          'joint-l-ankle', 'joint-r-ankle', 'joint-l-finger-3-4', 'joint-r-finger-3-4', 'joint-l-toe-3-4', 'joint-r-toe-3-4', 'joint-l-clavicle', 'joint-r-clavicle', 'joint-mouth']
J = {j: centroid(j) for j in JOINTS}
# body-part labels by nearest bone (distance minus radius)
P = V[:NB]
def seg(p, a, b):
    ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1); return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)
SKIN, TOP, PELVIS, UARM, LARM, HAND, THIGH, SHIN, FOOT = range(9)
bones = []
pel, neck = J['joint-pelvis'], J['joint-neck']
bones.append((TOP, pel, neck, 1.25))
bones.append((SKIN, neck, J['joint-head-2'], 0.6))
for s in 'lr':
    bones += [(UARM, J[f'joint-{s}-shoulder'], J[f'joint-{s}-elbow'], 0.42), (LARM, J[f'joint-{s}-elbow'], J[f'joint-{s}-hand'], 0.34),
              (HAND, J[f'joint-{s}-hand'], J[f'joint-{s}-finger-3-4'], 0.3), (TOP, J[f'joint-{s}-clavicle'], J[f'joint-{s}-shoulder'], 0.6),
              (THIGH, J[f'joint-{s}-upper-leg'], J[f'joint-{s}-knee'], 0.72), (SHIN, J[f'joint-{s}-knee'], J[f'joint-{s}-ankle'], 0.48),
              (FOOT, J[f'joint-{s}-ankle'], J[f'joint-{s}-toe-3-4'], 0.4)]
dist = np.stack([seg(P, a, b) - r for _, a, b, r in bones], 1)
lab = np.array([bones[k][0] for k in dist.argmin(1)], np.uint8)
lab[(P[:, 1] > neck[1] + 0.2) & (np.abs(P[:, 0]) < 1.3)] = SKIN  # голова и шея
waist = pel[1] + 0.2 * (neck[1] - pel[1])
lab[(lab == TOP) & (P[:, 1] < waist)] = PELVIS
lab[(lab == SKIN) & (P[:, 1] < neck[1] - 0.25)] = TOP  # collar covers base of the neck
# majority smoothing over mesh neighbours
nb = [set() for _ in range(NB)]
for f in faces:
    for a in f:
        nb[a].update(f)
for _ in range(2):
    new = lab.copy()
    for i in range(NB):
        c = np.bincount(lab[list(nb[i])], minlength=9); m = c.argmax()
        if c[m] > c[lab[i]]: new[i] = m
    lab = new
print('labels', np.bincount(lab, minlength=9))
# write binary: base positions f32 (m), tris u16, labels u8, then sparse targets (u16 idx + i16 xyz in 0.1mm)
buf = io.BytesIO(); meta = {'nv': NB, 'nt': len(tris) // 3, 'targets': {}, 'joints': {}, 'scale': 0.1}
def put(arr):
    while buf.tell() % 4: buf.write(b'\0')
    off = buf.tell(); buf.write(arr.tobytes()); return off
meta['pos'] = put((P * 0.1).astype(np.float32))
meta['tri'] = put(tris)
meta['lab'] = put(lab)
for k, d in D.items():
    dd = d[:NB]; idx = np.nonzero(np.abs(dd).sum(1) > 1e-6)[0]
    q = np.round(dd[idx] * 0.1 * 1e4).astype(np.int16)  # 0.1 mm
    meta['targets'][k] = {'n': int(len(idx)), 'idx': put(idx.astype(np.uint16)), 'vec': put(q),
                          'joints': {j: [round(x, 5) for x in ((centroid(j, d) - J[j]) * 0.1)] for j in JOINTS}}
meta['joints'] = {j: [round(x, 5) for x in (J[j] * 0.1)] for j in JOINTS}
meta['labels'] = ['skin', 'top', 'pelvis', 'uarm', 'larm', 'hand', 'thigh', 'shin', 'foot']
open(out + '.bin', 'wb').write(buf.getvalue())
json.dump(meta, open(out + '.json', 'w'), separators=(',', ':'))
print('bytes', buf.tell(), {k: v['n'] for k, v in meta['targets'].items()})
