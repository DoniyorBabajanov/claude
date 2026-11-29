"""Qolgan 10 rasmning Blender variantlari: 2.1, 2.3, 3.1, 3.3, 4.2, 5.1, 5.2, 5.3, 6.1, 6.2.

Tekis sxemalar «kanvas tekisligi»da quriladi: dunyo X = kanvas x / 100,
dunyo Y = −kanvas y / 100, kamera tepadan (ortografik). Shunda 3D render va
SVG yozuvlar qatlami bir xil koordinatada bo'ladi.
Foydalanish: python3 bl_rasmlar2.py 2-1 [2-3 ...]
"""
import math
import os
import sys

import numpy as np

import bl_common as B  # bpy ni yuklaydi
from bl_common import C
from mathutils import Vector, Matrix

BLUE, GOLD, CREAM, ACCENT = C.BLUE, C.GOLD, C.CREAM, C.ACCENT
SKIN = C.mix(CREAM, GOLD, 0.30)


def W3(x, y, z=0.0):
    """Kanvas (0,1 mm) -> dunyo koordinatasi."""
    return (x / 100.0, -y / 100.0, z)


def top_camera(W, H, z=40.0):
    cam = B.camera((W / 200, -H / 200, z), (W / 200, -H / 200, 0), ortho_scale=max(W, H) / 100)
    return cam


def caps_tube(name, pts_canvas, width, mat, z, coll=None):
    """Kanvasdagi siniq chiziq bo'ylab dumaloq uchli «kapsula»."""
    P = [W3(x, y, z) for x, y in pts_canvas]
    r = width / 200.0
    obs = [B.tube(name, P, r, mat, coll)]
    for p in (P[0], P[-1]):
        obs.append(B.sphere(name + "_uch", p, r, mat, coll, seg=20))
    return obs


def finish(name, title, W, H, labels, overlay="", glow=None, defs="", raw=None, desc=None):
    raw = raw or B.render(name)
    png = B.flatten(raw, os.path.join(B.OUT_RENDER, name + ".png")) if raw.endswith("_alfa.png") else raw
    if glow:
        B.glow(png, *glow)
    B.compose(name, title, W, H, png, labels, overlay=overlay, defs=defs, desc=desc)


# =========================================================================
# 2.1 — Odamning "to'rt o'lchamli tasviri"
# =========================================================================
def _ang(deg):
    a = math.radians(deg)
    return math.sin(a), math.cos(a)


def walker_parts(x0, y0, H, head=0.135, leg=0.47, arm=0.40, lean=2, head_lean=4,
                 stride=24, hair=C.G1, hair_span=(35, -150), belly=0.0, cane=False, scale_w=1.0):
    """rasm2.walker bilan bir xil skelet, lekin primitivlar ro'yxati (kanvasda)."""
    P = []
    r = head * H / 2
    legw, armw, torw = 0.095 * H * scale_w, 0.072 * H * scale_w, 0.20 * H * scale_w
    hip_h = leg * H
    T, S = hip_h * 0.52, hip_h * 0.48
    nt, ns = stride, stride * 0.55
    ft, fs = -stride * 0.75, -stride * 1.35
    if cane:
        nt, ns, ft, fs = stride * 0.8, stride * 0.2, -stride * 0.5, -stride * 0.9

    def leg_pts(th, sh):
        sx, cy_ = _ang(th)
        k = (sx * T, cy_ * T)
        sx2, cy2 = _ang(sh)
        return (0, 0), k, (k[0] + sx2 * S, k[1] + cy2 * S)
    ln, lf = leg_pts(nt, ns), leg_pts(ft, fs)
    hip = (x0, y0 - max(ln[2][1], lf[2][1]) - legw * 0.35)
    tr = lambda p: (hip[0] + p[0], hip[1] + p[1])
    torso_len = H - 2 * r - hip_h - 0.03 * H
    lx, ly = math.sin(math.radians(lean)), -math.cos(math.radians(lean))
    sh = (hip[0] + lx * torso_len, hip[1] + ly * torso_len)
    hx, hy = math.sin(math.radians(head_lean)), -math.cos(math.radians(head_lean))
    neck = (sh[0] + hx * 0.035 * H, sh[1] + hy * 0.035 * H)
    hc = (neck[0] + hx * r * 0.92, neck[1] + hy * r * 0.92)
    px, py = -ly, lx

    def leg_add(lp, col, z):
        a, k, an = [tr(p) for p in lp]
        P.append(("limb", [a, k, an], legw, col, z))
        P.append(("limb", [an, (an[0] + 0.075 * H, an[1] + legw * 0.12)], legw * 0.62, "shoe", z + 0.01))

    def arm_add(up, fo, col, z):
        sx, sy = _ang(up)
        e = (sh[0] + sx * arm * H * 0.5, sh[1] + sy * arm * H * 0.5)
        fx, fy = _ang(fo)
        w = (e[0] + fx * arm * H * 0.46, e[1] + fy * arm * H * 0.46)
        P.append(("limb", [sh, e, w], armw, col, z))
        P.append(("ball", (w[0] + fx * armw * 0.25, w[1] + fy * armw * 0.25), armw * 0.56, "skin", z))
        return w
    if cane:
        arm_add(-10, 5, "arm_far", -0.25)
    else:
        arm_add(stride * 0.95, stride * 0.95 + 35, "arm_far", -0.25)
    leg_add(lf, "leg_far", -0.12)
    P.append(("limb", [(hip[0], hip[1] - torw * 0.25), (sh[0] - lx * torw * 0.32, sh[1] - ly * torw * 0.32)],
              torw, "torso", 0.0))
    if belly > 0:
        P.append(("ball", (hip[0] + lx * torso_len * 0.38 + torw * 0.30, hip[1] + ly * torso_len * 0.38),
                  torw * 0.36, "torso", 0.02))
    leg_add(ln, "leg_near", 0.12)
    P.append(("limb", [sh, neck], armw, "skin", 0.0))
    P.append(("head", hc, r, "skin", 0.0))
    nb = (sh[0] + lx * torw * 0.05, sh[1] + ly * torw * 0.05)
    P.append(("limb", [(nb[0] - px * torw * 0.30, nb[1] - py * torw * 0.30),
                       (nb[0] + px * torw * 0.26, nb[1] + py * torw * 0.26)], armw * 0.62, "scarf", 0.2))
    P.append(("limb", [(nb[0] - px * torw * 0.26, nb[1] - py * torw * 0.26),
                       (nb[0] - px * torw * 0.52 - lx * torw * 0.42, nb[1] - py * torw * 0.52 - ly * torw * 0.42)],
              armw * 0.5, "scarf", 0.18))
    P.append(("hair", hc, r, hair_span, hair, 0.0))
    if cane:
        w = arm_add(28, 62, "arm_near", 0.25)
        top = (w[0] + armw * 0.2, w[1] - armw * 0.3)
        P.append(("limb", [top, (w[0] + 0.07 * H, y0)], armw * 0.42, "cane", 0.3))
        P.append(("limb", [(top[0] - armw * 0.9, top[1] + armw * 0.15), (top[0] - armw * 0.35, top[1] - armw * 0.6),
                           (top[0] + armw * 0.15, top[1])], armw * 0.42, "cane", 0.3))
    else:
        arm_add(-stride * 0.9, -stride * 0.9 + 28, "arm_near", 0.25)
    return P, hc[1] - r * 1.1


def crawler_parts(x0, y0, s=1.0):
    P = []
    r, torw, legw, armw = 34 * s, 52 * s, 26 * s, 19 * s
    hip = (x0 - 40 * s, y0 - 62 * s)
    sh = (x0 + 30 * s, y0 - 68 * s)
    P.append(("limb", [(sh[0] - 6 * s, sh[1]), (sh[0] - 14 * s, y0 - armw * 0.5)], armw, "arm_far", -0.2))
    P.append(("limb", [(hip[0] + 6 * s, hip[1]), (hip[0] + 12 * s, y0 - legw * 0.5), (hip[0] - 34 * s, y0 - legw * 0.5)],
              legw, "leg_far", -0.12))
    P.append(("limb", [hip, sh], torw, "torso", 0.0))
    P.append(("limb", [(hip[0] - 4 * s, hip[1] + 4 * s), (hip[0] + 2 * s, y0 - legw * 0.5),
                       (hip[0] - 44 * s, y0 - legw * 0.45)], legw, "leg_near", 0.14))
    hc = (sh[0] + 34 * s, sh[1] - 34 * s)
    P.append(("limb", [sh, (hc[0] - 10 * s, hc[1] + 12 * s)], armw, "skin", 0.0))
    P.append(("head", hc, r, "skin", 0.0))
    P.append(("limb", [(sh[0] - 4 * s, sh[1] - 22 * s), (sh[0] + 14 * s, sh[1] - 30 * s)], armw * 0.62, "scarf", 0.2))
    P.append(("hair", hc, r, (20, -120), C.G1, 0.0))
    P.append(("limb", [(sh[0] + 4 * s, sh[1]), (sh[0] + 10 * s, y0 - armw * 0.5)], armw, "arm_near", 0.22))
    P.append(("ball", (sh[0] + 14 * s, y0 - armw * 0.5), armw * 0.58, "skin", 0.22))
    return P, hc[1] - r * 1.1


def build_person(parts, mats, tag, ghost=False):
    import bmesh
    import bpy
    made = []
    for p in parts:
        kind = p[0]
        if kind == "limb":
            _, pts_, w, ck, z = p
            made += caps_tube(tag + "_a'zo", pts_, w, mats[ck], z)
        elif kind == "ball":
            _, c_, r, ck, z = p
            made.append(B.sphere(tag + "_shar", W3(c_[0], c_[1], z), r / 100, mats[ck], seg=24))
        elif kind == "head":
            _, c_, r, ck, z = p
            made.append(B.sphere(tag + "_bosh", W3(c_[0], c_[1], z), r / 100, mats["skin"], seg=40))
            if not ghost:
                B.sphere(tag + "_koz", W3(c_[0] + r * 0.55, c_[1] - r * 0.06, z + r / 100 * 0.75 * 100 / 100),
                         max(2.6, r * 0.09) / 100, mats["eye"], seg=16)
                B.sphere(tag + "_burun", W3(c_[0] + r * 0.95, c_[1] + r * 0.12, z), r * 0.16 / 100, mats["skin"], seg=16)
        elif kind == "hair":
            _, c_, r, span, col, z = p
            if ghost:
                continue
            me = bpy.data.meshes.new(tag + "_soch")
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=r * 1.07 / 100)
            a0, a1 = sorted(span)
            kill = []
            for v in bm.verts:
                x, y, zz = v.co
                ang = math.degrees(math.atan2(x, y))      # 0 = tepa, + = oldinga (kanvas x)
                if not (a0 <= ang <= a1) or (y < -0.15 * r / 100 and x > -0.2 * r / 100):
                    kill.append(v)
            bmesh.ops.delete(bm, geom=kill, context="VERTS")
            bm.to_mesh(me)
            bm.free()
            me.shade_smooth()
            ob = bpy.data.objects.new(tag + "_soch", me)
            ob.location = W3(c_[0], c_[1], z)
            me.materials.append(B.mat("soch" + col, col, rough=0.7))
            bpy.context.scene.collection.objects.link(ob)
    if ghost and made:
        # arvoh siluet: barcha bo'laklarni bitta yopiq jismga birlashtiramiz,
        # shunda yarim shaffof qatlamlar ustma-ust tushib qoraymaydi
        bpy.ops.object.select_all(action="DESELECT")
        for o in made:
            o.select_set(True)
        bpy.context.view_layer.objects.active = made[0]
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        m = ob.modifiers.new("birlashtirish", "REMESH")
        m.mode = "VOXEL"
        m.voxel_size = 0.012
        bpy.ops.object.modifier_apply(modifier=m.name)
        ob.data.shade_smooth()


def rasm_2_1():
    W, H = 1120, 500
    B.reset(samples=64)
    B.size(W, H)
    ground = 405
    mats = dict(torso=B.mat("koylak", BLUE, rough=0.6), arm_near=B.mat("yeng", C.mix(BLUE, CREAM, 0.16), rough=0.6),
                arm_far=B.mat("yeng_uzoq", C.mix(BLUE, "#000000", 0.3), rough=0.6),
                leg_near=B.mat("shim", C.mix(C.G3, C.G1, 0.12), rough=0.7),
                leg_far=B.mat("shim_uzoq", C.mix(C.G3, C.G1, 0.42), rough=0.7),
                skin=B.mat("teri", SKIN, rough=0.6), scarf=B.mat("sharf", GOLD, rough=0.5),
                shoe=B.mat("poyabzal", C.G1, rough=0.6), eye=B.mat("koz", C.G1, rough=0.4),
                cane=B.mat("hassa", C.G1, rough=0.5))
    gm = B.mat("arvoh", BLUE, rough=0.8, alpha=0.13)
    ghost_m = {k: gm for k in mats}
    xs = [100, 275, 450, 625, 797, 962]
    cfg = [dict(H=215, head=0.20, leg=0.42, arm=0.38, lean=3, head_lean=6, stride=22, hair=C.G1, hair_span=(40, -150)),
           dict(H=300, head=0.15, leg=0.47, arm=0.40, lean=2, head_lean=4, stride=25, hair=C.G1, hair_span=(45, -160)),
           dict(H=345, head=0.135, leg=0.47, arm=0.40, lean=2, head_lean=3, stride=25, hair=C.G1, hair_span=(38, -150)),
           dict(H=340, head=0.135, leg=0.46, arm=0.40, lean=3, head_lean=3, stride=21, hair=C.G2, hair_span=(18, -150),
                belly=1.0, scale_w=1.06),
           dict(H=318, head=0.14, leg=0.45, arm=0.40, lean=16, head_lean=24, stride=14, hair=C.G4,
                hair_span=(-25, -150), cane=True)]
    toddler = dict(H=150, head=0.25, leg=0.37, arm=0.36, lean=4, head_lean=6, stride=16)
    num = ["H", "head", "leg", "arm", "lean", "head_lean", "stride"]
    chain = [toddler] + cfg
    gx = [xs[0] + 40] + xs[1:]
    gi = 0
    for i in range(len(chain) - 1):
        for t in (1 / 3, 2 / 3):
            c = {k: C.lerp(chain[i][k], chain[i + 1][k], t) for k in num}
            parts, _ = walker_parts(C.lerp(gx[i], gx[i + 1], t), ground, **c)
            parts = [(p[0],) + p[1:-1] + (p[-1] - 1.0,) for p in parts]
            build_person(parts, ghost_m, f"arvoh{gi}", ghost=True)
            gi += 1
    tops = []
    parts, top = crawler_parts(xs[0], ground)
    build_person(parts, mats, "chaqaloq")
    tops.append(top)
    for k, (x, c) in enumerate(zip(xs[1:], cfg)):
        parts, top = walker_parts(x, ground, **c)
        build_person(parts, mats, f"odam{k}")
        tops.append(top)
    # lenta
    kx = [20] + xs + [1100]
    ky = [ground - 60] + [t - 14 for t in tops] + [tops[-1] + 10]
    xx = np.linspace(20, 1100, 120)
    yy = np.interp(xx, kx, ky)
    yy = np.convolve(np.pad(yy, 6, mode="edge"), np.ones(13) / 13, mode="valid")
    verts = [W3(x, y, -2.0) for x, y in zip(xx, yy)] + [W3(x, ground + 8, -2.0) for x in xx]
    n = len(xx)
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    B.mesh("lenta", verts, faces, B.emission_mat("lenta_m", CREAM, 1.0), smooth=False)
    dash = B.flat_mat("lenta_chet", GOLD)
    for i in range(4, n - 4, 2):
        B.tube("lenta_chet", [W3(xx[i], yy[i], -1.9), W3(xx[i + 1], yy[i + 1], -1.9)], 0.013, dash)
    B.cylinder("yer", W3(30, ground + 8, -1.5), W3(1090, ground + 8, -1.5), 0.012, B.flat_mat("yer_m", C.G4), seg=12)
    am = B.mat("strelka", BLUE, rough=0.5)
    B.cylinder("vaqt", W3(60, 448, 0), W3(1040, 448, 0), 0.014, am, seg=16)
    B.cylinder("vaqt_uchi", W3(1040, 448, 0), W3(1068, 448, 0), 0.06, am, seg=24, r2=0.0)
    B.sun(direction=(0.35, -0.45, -1.0), strength=2.4, angle=15)
    B.world("#FFFFFF", 0.8)
    top_camera(W, H)
    lab = [C.text(560, 492, "vaqt (t)", anchor="middle")]
    finish("rasm_2-1", "Rasm 2.1. Odamning “to‘rt o‘lchamli tasviri”", W, H, lab)


# =========================================================================
# 2.3 — Qora tuynuk va uning "soyasi"
# =========================================================================
def rasm_2_3():
    import importlib
    sys.path.insert(0, os.path.join(B.HERE, "..", "generator"))
    r2 = importlib.import_module("rasm2")
    W = H = 540
    B.reset(samples=32, transparent=False)
    B.size(W, H)
    B.world(C.NIGHT, 1.0)
    cx, cy = 270, 268
    rng = np.random.default_rng(23)
    ph = rng.uniform(0, 2 * np.pi, 6)

    def harm(t):
        return sum(1.0 / (k + 1) * np.sin((k + 2) * t + ph[k]) for k in range(5))
    nt, nr = 360, 90
    th = np.linspace(0, 2 * np.pi, nt, endpoint=False)
    bright = 0.55 + 0.45 * np.clip(np.sin(th) * 0.9 + 0.25, 0, None) ** 1.3 / 1.15 ** 1.3
    bright = np.clip(bright * (1 + 0.22 * harm(th)), 0.15, 1.0)
    rin = 110 + 3 * harm(th + 1)
    width = 40 + 16 * np.clip(np.sin(th), 0, None) + 6 * harm(th + 2)
    rr = np.linspace(80, 260, nr)
    verts, cols = [], []
    for j in range(nt):
        for i in range(nr):
            r = rr[i]
            d = (r - rin[j]) / width[j]
            if d < 0:
                prof = math.exp(-(d / 0.12) ** 2)
            else:
                prof = math.exp(-(d / 0.85) ** 2) * (1 - 0.2 * min(d, 1))
            b = bright[j] * prof
            col = C.hex2rgb(r2.glow_color(min(1.0, b)))
            lc = B.lin(r2.glow_color(min(1.0, b)))
            verts.append(W3(cx + r * math.cos(th[j]), cy + r * math.sin(th[j]), 0))
            kf = 1.0 + 0.5 * min(1.0, b * 3)
            cols.append((lc[0] * kf, lc[1] * kf, lc[2] * kf, 1.0))
    faces = []
    for j in range(nt):
        j2 = (j + 1) % nt
        for i in range(nr - 1):
            faces.append((j * nr + i, j * nr + i + 1, j2 * nr + i + 1, j2 * nr + i))
    B.vcol_mesh("halqa", verts, faces, cols, B.vcol_mat("halqa_m", emission=True, strength=1.0))
    B.cylinder("soya", W3(cx, cy, 0.01), W3(cx, cy, 0.02), 0.96, B.flat_mat("soya_m", "#000000"), seg=96)
    top_camera(W, H)
    c = CREAM
    lab = [C.text_lines(18, 40, ["yorug‘ halqa", "(qizigan gaz)"], fill=c),
           C.leader([(110, 82), (110, 108), (cx - 150 * 0.72, cy - 150 * 0.62)], stroke=c),
           C.text_lines(W - 18, 40, ["qora tuynuk", "soyasi"], anchor="end", fill=c),
           C.leader([(W - 70, 82), (W - 70, 108), (cx + 22, cy - 18)], stroke=c)]
    raw = B.render("rasm_2-3")
    png = B.flatten(raw, os.path.join(B.OUT_RENDER, "rasm_2-3.png"))
    B.glow(png, 24, 1.0, 50)
    B.compose("rasm_2-3", "Rasm 2.3. Qora tuynuk va uning “soyasi”", W, H, png, lab,
              desc="Blender’da yaratilgan original rasm; EHT suratidan nusxa ko‘chirilmagan.")


# =========================================================================
# 3.1 — Flatlandiya aholisi (ikki kamera: tepadan va tekislik sathidan)
# =========================================================================
def rasm_3_1():
    import bpy
    W, H = 1120, 700
    B.reset(samples=32)
    B.size(W, H)
    t = 0.09                      # yupqa qalinlik — faqat yon ko'rinishda chiziq bo'lib ko'rinishi uchun
    plane = B.emission_mat("tekislik", CREAM)
    B.mesh("flatlandiya", [W3(30, 462, -0.01), W3(1090, 462, -0.01), W3(1090, 62, -0.01), W3(30, 62, -0.01)],
           [(0, 1, 2, 3)], plane, smooth=False)

    def reg(cx, cy, r, n, rot):
        return [(cx + r * math.cos(math.radians(rot + 360 * k / n)), cy + r * math.sin(math.radians(rot + 360 * k / n)))
                for k in range(n)]

    def prism(name, poly, col):
        n = len(poly)
        v = [W3(x, y, 0) for x, y in poly] + [W3(x, y, t) for x, y in poly]
        f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        B.mesh(name, v, f, B.emission_mat(name + "_m", col), smooth=False)
        # chegara chizig'i (tepadan)
        B.tube(name + "_chet", [W3(x, y, t + 0.001) for x, y in poly + [poly[0]]], 0.012, B.flat_mat(name + "_c", BLUE))

    def face(cx, cy, s, dark):
        ink = CREAM if dark else BLUE
        B.cylinder("koz", W3(cx - 4 * s, cy - 8 * s, t), W3(cx - 4 * s, cy - 8 * s, t + 0.004), 0.09 * s,
                   B.flat_mat("oq", "#FFFFFF"), seg=32)
        B.cylinder("qorachiq", W3(cx - 2 * s, cy - 7 * s, t + 0.004), W3(cx - 2 * s, cy - 7 * s, t + 0.008), 0.04 * s,
                   B.flat_mat("qora", C.G1), seg=24)
        arc = [(cx + 14 * s * math.cos(a), cy + 4 * s + 11 * s * math.sin(a)) for a in np.linspace(0.25, math.pi - 0.25, 16)]
        B.tube("tabassum", [W3(x, y, t + 0.004) for x, y in arc], 0.013, B.flat_mat("siyoh" + ink, ink))
    figs = []
    tri = reg(170, 285, 82, 3, -90)
    figs.append((tri, GOLD, (170, 297), False))
    sq = reg(360, 215, 72, 4, -45)
    figs.append((sq, C.mix(BLUE, CREAM, 0.15), (360, 215), True))
    pen = reg(815, 330, 78, 5, -90)
    figs.append((pen, C.G3, (815, 335), False))
    circ = reg(975, 195, 62, 64, 0)
    figs.append((circ, ACCENT, (975, 195), True))
    for k, (poly, col, fc, dark) in enumerate(figs):
        prism(f"figura{k}", poly, col)
        face(fc[0], fc[1], 1.25, dark)
    # uy: devorlar (eshik joyi ochiq)
    hx0, hx1, hy0, hy1 = 498, 690, 140, 345
    dm, gap = 594, 36
    wall = [(dm + gap, hy1), (hx1, hy1), (hx1, hy0), (hx0, hy0), (hx0, hy1), (dm - gap, hy1)]
    B.mesh("uy_ichi", [W3(hx0, hy1, -0.005), W3(hx1, hy1, -0.005), W3(hx1, hy0, -0.005), W3(hx0, hy0, -0.005)],
           [(0, 1, 2, 3)], B.emission_mat("uy_pol", C.mix(CREAM, "#FFFFFF", 0.55)), smooth=False)
    wm = B.emission_mat("devor", C.G1)
    for (a, b) in list(zip(wall, wall[1:])) + [((hx0, 245), (560, 245))]:
        poly = []
        dx, dy = b[0] - a[0], b[1] - a[1]
        L_ = math.hypot(dx, dy)
        nx, ny = -dy / L_ * 4.2, dx / L_ * 4.2
        poly = [(a[0] + nx - dx / L_ * 4.2, a[1] + ny - dy / L_ * 4.2), (b[0] + nx + dx / L_ * 4.2, b[1] + ny + dy / L_ * 4.2),
                (b[0] - nx + dx / L_ * 4.2, b[1] - ny + dy / L_ * 4.2), (a[0] - nx - dx / L_ * 4.2, a[1] - ny - dy / L_ * 4.2)]
        n = 4
        v = [W3(x, y, 0) for x, y in poly] + [W3(x, y, t) for x, y in poly]
        f = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        B.mesh("devor", v, f, wm, smooth=False)
    B.world("#FFFFFF", 1.0)
    # 1) tepadan
    cam = top_camera(W, H)
    raw_top = B.render("rasm_3-1")
    # 2) tekislik sathidan (flatlandiyalik ko'zi): kamera tekislikda, oldingi chetdan qaraydi
    strip_h = 40
    sc = bpy.context.scene
    sc.render.resolution_y = math.ceil(strip_h / 254 * B.DPI)
    cam.location = (W / 200, -6.0, t / 2)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    cam.data.ortho_scale = W / 100
    sc.render.filepath = os.path.join(B.OUT_RENDER, "_rasm_3-1_yon.png")
    bpy.ops.render.render(write_still=True)
    raw_side = sc.render.filepath
    from PIL import Image
    im = Image.open(raw_side).convert("RGBA")
    # tekislikning o'zi (qaymoq) yon ko'rinishda ingichka chiziq — kulrang chiziq bilan almashtiramiz
    png = os.path.join(B.OUT_RENDER, "rasm_3-1.png")
    B.stitch([(raw_top, 0, 0), (raw_side, 0, 585 - strip_h / 2)], W, H, png)
    os.remove(raw_top)
    os.remove(raw_side)
    ov = []
    y_line = 585
    for poly, col, fc, dark in figs:
        a = min(poly, key=lambda p: p[0])
        b = max(poly, key=lambda p: p[0])
        for (px_, py_) in (a, b):
            ov.append(C.line(px_, py_, px_, y_line - 10, stroke=C.G3, sw=C.SW * 0.7, extra=' stroke-dasharray="6 8"'))
    for px_ in (hx0, hx1):
        ov.append(C.line(px_, hy1, px_, y_line - 10, stroke=C.G3, sw=C.SW * 0.7, extra=' stroke-dasharray="6 8"'))
    ov.append(C.line(30, y_line + 6, 1090, y_line + 6, stroke=C.G4, sw=C.SW))
    lab = [C.text(30, 46, "tepadan ko‘rinish (biz)"), C.text(30, 640, "flatlandiyalik ko‘zi bilan")]
    B.compose("rasm_3-1", "Rasm 3.1. Flatlandiya aholisi", W, H, png, lab, overlay="\n".join(ov))


# =========================================================================
# 3.3 — Ikki o'lchamli BEK dagi uyurmalar
# =========================================================================
def rasm_3_3():
    W = H = 540
    B.reset(samples=64, transparent=False)
    B.size(W, H)
    B.world(C.NIGHT, 1.0)
    cx, cy, Rc = 270, 282, 205
    a = 80
    pts_ = []
    for i in range(-4, 5):
        for j in range(-4, 5):
            pts_.append((a * (i + 0.5 * j), a * (math.sqrt(3) / 2) * j))
    c0 = (a * 0.5, a * math.sqrt(3) / 6)
    pts_ = sorted([(x - c0[0], y - c0[1]) for x, y in pts_], key=lambda p: math.hypot(*p))[:12]
    rot = math.radians(8)
    cores = [(cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)) for x, y in pts_]
    n = 260
    xs = np.linspace(cx - Rc - 20, cx + Rc + 20, n)
    ys = np.linspace(cy - Rc - 20, cy + Rc + 20, n)
    X, Y = np.meshgrid(xs, ys)
    r2 = ((X - cx) ** 2 + (Y - cy) ** 2) / Rc ** 2
    dens = np.clip(1 - r2, 0, None) ** 0.8
    xi = 15.0
    for (vx, vy) in cores:
        d2 = (X - vx) ** 2 + (Y - vy) ** 2
        dens *= d2 / (d2 + xi * xi)
    Z = 0.32 * dens
    stops = [(0.0, C.NIGHT), (0.25, C.mix(GOLD, C.NIGHT, 0.5)), (0.6, GOLD), (0.85, C.mix(GOLD, CREAM, 0.6)), (1.0, "#FFF7E6")]

    def col(v):
        for (t0, c0_), (t1, c1) in zip(stops, stops[1:]):
            if v <= t1:
                return B.lin(C.mix(c0_, c1, (v - t0) / (t1 - t0)))
        return B.lin(stops[-1][1])
    verts = [W3(x, y, z) for x, y, z in zip(X.ravel(), Y.ravel(), Z.ravel())]
    cols = [col(float(v)) for v in dens.ravel()]
    faces = []
    for i in range(n - 1):
        for j in range(n - 1):
            k = i * n + j
            faces.append((k, k + 1, k + n + 1, k + n))
    m = B.vcol_mat("bulut", emission=False, rough=0.5)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    ca = [nd for nd in nt.nodes if nd.type == "VERTEX_COLOR"][0]
    nt.links.new(ca.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.9
    rad = np.hypot(X - cx, Y - cy).ravel()
    faces = [f_ for f_ in faces if max(rad[k_] for k_ in f_) <= Rc + 2]
    B.vcol_mesh("kondensat", verts, faces, cols, m)
    # aylanish strelkalari
    am = B.emission_mat("strelka", CREAM)
    for idx in (0, 4, 9):
        vx, vy = cores[idx]
        rr = 31
        angs = np.linspace(math.radians(200), math.radians(200) - math.radians(280), 30)
        P = [W3(vx + rr * math.cos(t_), vy + rr * math.sin(t_), 0.36) for t_ in angs]
        o1 = B.tube("strelka", P[:-3], 0.012, am)
        e1, e2 = Vector(P[-4]), Vector(P[-1])
        o2 = B.cylinder("strelka_uchi", tuple(e1), tuple(e2 + (e2 - e1) * 0.6), 0.045, am, seg=16, r2=0.0)
        o1.visible_shadow = o2.visible_shadow = False
    B.sun(direction=(-0.6, 0.5, -0.55), strength=1.6, angle=10)
    top_camera(W, H)
    c = CREAM
    tx, ty = max(cores, key=lambda p: p[0] + p[1])
    lab = [C.text(18, 38, "kondensat", fill=c),
           C.leader([(70, 50), (70, 78), (cx - Rc * 0.66, cy - Rc * 0.62)], stroke=c),
           C.text(W - 18, H - 20, "uyurma o‘zagi", anchor="end", fill=c),
           C.leader([(W - 110, H - 52), (W - 110, ty + 40), (tx + 9, ty + 9)], stroke=c)]
    raw = B.render("rasm_3-3")
    png = B.flatten(raw, os.path.join(B.OUT_RENDER, "rasm_3-3.png"))
    B.glow(png, 14, 0.45, 120)
    B.compose("rasm_3-3", "Rasm 3.3. Ikki o‘lchamli Boze–Eynshteyn kondensatidagi uyurmalar", W, H, png, lab)


# =========================================================================
# 6.2 — Reliktli nurlanish xaritasi (bo'rtma relyef)
# =========================================================================
def rasm_6_2():
    from scipy.spatial import cKDTree
    sys.path.insert(0, os.path.join(B.HERE, "..", "generator"))
    import rasm6
    W, H = 1120, 550
    B.reset(samples=48)
    B.size(W, H)
    cx, cy, a, b = 560, 228, 450, 225
    rng = np.random.default_rng(62)
    nu, nv = 640, 320
    u = np.linspace(-1, 1, nu)
    v = np.linspace(-1, 1, nv)
    U, V = np.meshgrid(u, v)
    th = np.arcsin(np.clip(V, -1, 1))
    lat = np.arcsin(np.clip((2 * th + np.sin(2 * th)) / math.pi, -1, 1))
    lon = np.clip(math.pi * U / np.maximum(np.cos(th), 1e-3), -math.pi, math.pi)
    Pp = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1).reshape(-1, 3)
    field = np.zeros(len(Pp))
    tree = cKDTree(Pp)
    for nn, sig, amp in [(9000, 0.020, 1.0), (2500, 0.045, 0.8)]:
        Cc = rng.normal(size=(nn, 3))
        Cc /= np.linalg.norm(Cc, axis=1, keepdims=True)
        w = rng.normal(size=nn) * amp
        for ci, wi in zip(Cc, w):
            idx = tree.query_ball_point(ci, 3 * sig)
            if idx:
                d2 = np.sum((Pp[idx] - ci) ** 2, axis=1)
                field[idx] += wi * np.exp(-d2 / (2 * sig * sig))
    field = field.reshape(nv, nu)
    field = (field - field.mean()) / field.std()
    tnorm = np.clip((field + 2.0) / 4.0, 0, 1)
    X = cx + U * a
    Y = cy - V * b
    Z = 0.035 * np.clip(field, -2.5, 2.5)
    verts = [W3(x, y, z) for x, y, z in zip(X.ravel(), Y.ravel(), Z.ravel())]
    cols = [B.lin(rasm6.cmb_color(float(t_))) for t_ in tnorm.ravel()]
    faces = []
    for i in range(nv - 1):
        for j in range(nu - 1):
            k = i * nu + j
            faces.append((k, k + 1, k + nu + 1, k + nu))
    m = B.vcol_mat("xarita", emission=False, rough=0.55)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    ca = [nd for nd in nt.nodes if nd.type == "VERTEX_COLOR"][0]
    nt.links.new(ca.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.55
    B.vcol_mesh("osmon", verts, faces, cols, m)
    B.sun(direction=(-0.8, 0.35, -0.45), strength=2.0, angle=4)
    B.world("#FFFFFF", 0.45)
    top_camera(W, H)
    raw = B.render("rasm_6-2")
    # ellips bo'yicha kesish (antialias)
    from PIL import Image, ImageDraw
    im = Image.open(raw).convert("RGBA")
    k = 4
    mask = Image.new("L", (im.width * k, im.height * k), 0)
    s = im.width / W * k
    ImageDraw.Draw(mask).ellipse([(cx - a) * s, (cy - b) * s, (cx + a) * s, (cy + b) * s], fill=255)
    mask = mask.resize(im.size, Image.LANCZOS)
    im.putalpha(Image.fromarray(np.minimum(np.array(im.getchannel("A")), np.array(mask))))
    im.save(raw)
    png = B.flatten(raw, os.path.join(B.OUT_RENDER, "rasm_6-2.png"))
    ov = [C.ellipse(cx, cy, a, b, fill="none", stroke=BLUE, sw=C.SW)]
    sx0, sw_, sy, sh = 330, 460, 474, 22
    nb = 9
    for kk in range(nb):
        ov.append(f'<rect x="{C.f(sx0 + kk * sw_ / nb)}" y="{sy}" width="{C.f(sw_ / nb + 0.5)}" height="{sh}" '
                  f'fill="{rasm6.cmb_color(kk / (nb - 1))}"/>')
    ov.append(f'<rect x="{sx0}" y="{sy}" width="{sw_}" height="{sh}" fill="none" stroke="{BLUE}" stroke-width="{C.SW}"/>')
    lab = [C.text(sx0 - 16, sy + 20, "sovuqroq", anchor="end"), C.text(sx0 + sw_ + 16, sy + 20, "issiqroq"),
           C.text(cx, 538, "farq: gradusning yuz mingdan bir ulushi", anchor="middle", size=C.FS_SMALL)]
    B.compose("rasm_6-2", "Rasm 6.2. Reliktli nurlanish xaritasi", W, H, png, lab, overlay="\n".join(ov),
              desc="Blender’da relyef sifatida yaratilgan original xarita; ESA Planck xaritasidan nusxa emas.")


TMP = os.path.join(B.HERE, "_tmp")


def _tmp(name):
    os.makedirs(TMP, exist_ok=True)
    return os.path.join(TMP, name)


# =========================================================================
# 4.2 — Chumoli va arqon (asosiy manzara + lupa ichidagi alohida render)
# =========================================================================
def rasm_4_2():
    import bpy
    W, H = 1120, 600
    # --- 1) uzoqdan: daraxtlar va arqon ---
    B.reset(samples=48)
    B.size(W, H)
    ground, ry = 262, 192
    trunk = B.mat("tana", C.mix(C.G2, GOLD, 0.25), rough=0.8)
    leaf1 = B.mat("barg1", C.mix(GOLD, CREAM, 0.15), rough=0.7)
    leaf2 = B.mat("barg2", C.mix(GOLD, "#000000", 0.12), rough=0.7)
    for x in (92, 1028):
        h = 215
        B.cylinder("tana", W3(x, ground, 0), W3(x, ground - h * 0.62, 0), 0.13, trunk, seg=24)
        blobs = [(0, -0.72, 0.30), (-0.22, -0.60, 0.22), (0.22, -0.60, 0.22), (0, -0.90, 0.22),
                 (-0.13, -0.80, 0.2), (0.15, -0.82, 0.2)]
        for i, (dx, dy, r) in enumerate(blobs):
            B.sphere("barg", W3(x + dx * h, ground + dy * h, 0.3 * (i % 3) - 0.3), r * h / 100,
                     leaf2 if i < 3 else leaf1, seg=32)
    xs = np.linspace(105, 1015, 80)
    ys = ry + 16 * (1 - ((xs - 560) / 455) ** 2) * 0.55
    B.tube("arqon", [W3(x, y, 0.4) for x, y in zip(xs, ys)], 0.022, B.mat("arqon_m", C.G1, rough=0.6))
    B.cylinder("yer", W3(20, ground, -0.5), W3(W - 20, ground, -0.5), 0.012, B.flat_mat("yer_m", C.G4), seg=12)
    B.sun(direction=(0.4, -0.5, -1.0), strength=2.4, angle=10)
    B.world("#FFFFFF", 0.85)
    top_camera(W, H)
    raw_main = B.render("rasm_4-2")
    # --- 2) yaqindan: arqon silindri va chumoli ---
    B.reset(samples=96)
    B.size(300, 300)
    rope = B.mat("arqon_yaqin", C.mix(GOLD, CREAM, 0.45), rough=0.75)
    for k in range(3):
        t = np.linspace(-7, 7, 300)
        ph = 2 * math.pi * k / 3
        P = np.stack([t, 0.5 * np.cos(t * 2.1 + ph), 0.5 * np.sin(t * 2.1 + ph)], 1)
        B.tube("tola", P, 0.56, rope)
    body = B.mat("chumoli", C.G1, rough=0.35, spec=0.6)
    white = B.mat("oq", "#FFFFFF", rough=0.3)
    black = B.mat("qora", "#111111", rough=0.2)
    zt = 1.06
    ab = B.sphere("qorin", (-1.25, 0, zt + 0.38), 1.0, body, seg=40)
    ab.scale = (0.62, 0.42, 0.40)
    th = B.sphere("kokrak", (-0.45, 0, zt + 0.42), 1.0, body, seg=32)
    th.scale = (0.30, 0.22, 0.22)
    B.sphere("bosh", (0.12, 0, zt + 0.58), 0.34, body, seg=40)
    for sg in (-1, 1):
        B.sphere("koz", (0.34, sg * 0.15, zt + 0.70), 0.12, white, seg=24)
        B.sphere("qorachiq", (0.44, sg * 0.15, zt + 0.72), 0.06, black, seg=16)
        B.tube("mo'ylov", [(0.12, sg * 0.12, zt + 0.86), (0.25, sg * 0.25, zt + 1.25), (0.55, sg * 0.32, zt + 1.4)], 0.025, body)
        B.sphere("mo'ylov_uchi", (0.55, sg * 0.32, zt + 1.4), 0.06, body, seg=16)
        for k, dx in enumerate((-0.7, -0.45, -0.2)):
            a = math.radians(48)
            foot = (dx + (k - 1) * 0.35, sg * 1.08 * math.sin(a), 1.08 * math.cos(a))
            B.tube("oyoq", [(dx * 0.6 - 0.2, sg * 0.15, zt + 0.40), (dx + (k - 1) * 0.2, sg * 0.55, zt + 0.62), foot], 0.035, body)
    B.tube("tabassum", [(0.43, -0.09, zt + 0.48), (0.46, 0, zt + 0.45), (0.43, 0.09, zt + 0.48)], 0.018,
           B.flat_mat("tab", "#FFFFFF"))
    blue_m = B.mat("strelka_k", BLUE, rough=0.4)
    acc_m = B.mat("strelka_q", ACCENT, rough=0.4)
    B.cylinder("boylab", (-2.6, -1.35, 0.25), (1.2, -1.35, 0.25), 0.06, blue_m, seg=16)
    B.cylinder("boylab_uchi", (1.2, -1.35, 0.25), (1.65, -1.35, 0.25), 0.16, blue_m, seg=24, r2=0.0)
    xa = 2.5
    angs = np.linspace(math.radians(-60), math.radians(225), 60)
    P = [(xa, 1.35 * math.cos(a), 1.35 * math.sin(a)) for a in angs]
    B.tube("aylana", P, 0.06, acc_m)
    e1, e2 = Vector(P[-3]), Vector(P[-1])
    d = (e2 - e1).normalized()
    B.cylinder("aylana_uchi", tuple(e2), tuple(e2 + d * 0.45), 0.16, acc_m, seg=24, r2=0.0)
    B.sun(direction=(0.4, 0.6, -1.0), strength=2.6, angle=10)
    B.world("#FFFFFF", 0.9)
    cam = B.camera((-1.2, -9.5, 4.8), (0.2, 0, 0.55), lens=50)
    bpy.context.view_layer.update()
    cam.data.lens = 62
    raw_in = B.render("rasm_4-2_lupa")
    ring_pt = B.project((xa, 1.35 * math.cos(math.radians(140)), 1.35 * math.sin(math.radians(140))))
    png = os.path.join(B.OUT_RENDER, "rasm_4-2.png")
    B.stitch([(raw_main, 0, 0)], W, H, png)
    os.remove(raw_main)
    inset = os.path.join(B.OUT_RENDER, "rasm_4-2_lupa.png")
    B.flatten(raw_in, inset)
    mx, my, mr = 560, 432, 150
    zx, zy = 560, ry + 8
    ov = []
    for sgn in (-1, 1):
        ang = math.atan2(my - zy, mx - zx) + sgn * math.pi / 2
        ov.append(C.line(zx + 15 * math.cos(ang), zy + 15 * math.sin(ang), mx + mr * math.cos(ang), my + mr * math.sin(ang),
                         stroke=BLUE, sw=C.SW * 0.8))
    ov.append(C.circle(zx, zy, 15, fill="none", stroke=BLUE, sw=C.SW))
    ov.append(C.circle(mx, my, mr, fill="#FFFFFF", stroke="none", sw=0))
    ov.append(B.img_tag(inset, mx - mr, my - mr, 2 * mr, 2 * mr, clip_circle=(mx, my, mr - 1), cid="lupa"))
    ov.append(C.circle(mx, my, mr, fill="none", stroke=BLUE, sw=C.SW * 1.5))
    rx, ry_ = mx - mr + ring_pt[0] * (2 * mr / 300), my - mr + ring_pt[1] * (2 * mr / 300)
    lab = [C.text(370, ry - 22, "uzoqdan: 1 o‘lcham", anchor="middle"),
           C.text(mx - mr - 26, my - 120, "yaqindan:", anchor="end"),
           C.text(mx - mr - 26, my - 84, "2 o‘lcham", anchor="end"),
           C.text(mx + mr + 40, my + 108, "o‘ralgan o‘lcham"),
           C.leader([(mx + mr + 32, my + 98), (mx + mr - 6, my + 98), (rx, ry_)])]
    B.compose("rasm_4-2", "Rasm 4.2. Chumoli va arqon", W, H, png, lab, overlay="\n".join(ov))


# =========================================================================
# 5.1 — Ikki tirqishli tajriba
# =========================================================================
def rasm_5_1():
    from PIL import Image, ImageDraw
    sys.path.insert(0, os.path.join(B.HERE, "..", "generator"))
    import rasm5 as R5
    W, H = 1120, 700
    B.reset(samples=48)
    B.size(W, H)
    yc, ytop, ybot = 292, 82, 502
    xs_src, xs_w, xs_scr, xs_gr = 42, 190, 420, 452
    LAM, DSL, SLIT = R5.LAM, R5.DSL, R5.SLIT_W
    ys = np.linspace(ytop, ybot, 600)
    floor = B.mat("pol", "#FFFFFF", rough=0.9, spec=0.05)
    B.mesh("pol", [W3(-50, 760, -0.02), W3(1170, 760, -0.02), W3(1170, -50, -0.02), W3(-50, -50, -0.02)],
           [(0, 1, 2, 3)], floor, smooth=False)
    wall_m = B.mat("devor", C.G2, rough=0.6)
    hz = 0.32

    def wall(ox):
        y1, y2 = yc - DSL / 2, yc + DSL / 2
        h = SLIT / 2
        for a, b in [(ytop, y1 - h), (y1 + h, y2 - h), (y2 + h, ybot)]:
            B.box("devor", W3(ox + xs_w, (a + b) / 2, hz / 2), (0.12, (b - a) / 100, hz), wall_m)

    def screen(ox, I, name):
        img = Image.new("RGB", (8, len(I)))
        for k, v in enumerate(I):
            c = C.hex2rgb(C.mix(BLUE, "#FFF4DA", float(v) ** 0.8))
            for x in range(8):
                img.putpixel((x, k), c)
        p = _tmp(name + ".png")
        img.save(p)
        x0, x1 = ox + xs_scr - 10, ox + xs_scr + 10
        B.box("ekran", W3((x0 + x1) / 2, (ytop + ybot) / 2, hz / 2), (0.2, (ybot - ytop) / 100, hz), B.mat("ekran_tana", BLUE))
        B.plane_uv("ekran_yuz", [W3(x0, ybot, hz + 0.002), W3(x1, ybot, hz + 0.002), W3(x1, ytop, hz + 0.002),
                                 W3(x0, ytop, hz + 0.002)], B.image_mat(name, p))

    def graph(ox, I):
        g = B.flat_mat("grafik", BLUE)
        B.tube("grafik", [W3(ox + xs_gr + 72 * v, y, 0.005) for v, y in zip(I[::3], ys[::3])], 0.013, g)
        B.tube("o'q", [W3(ox + xs_gr, ytop, 0.004), W3(ox + xs_gr, ybot, 0.004)], 0.011, B.flat_mat("oq_m", C.G3))
    # chap: zarrachalar
    ox = 22
    traj = B.flat_mat("trayektoriya", C.G4)
    ball = B.mat("zarracha", BLUE, rough=0.35, spec=0.6)
    for sl in (-1, 1):
        ysl = yc + sl * DSL / 2
        for dy in (-3.5, 0, 3.5):
            k = (ysl + dy - yc) / (xs_w - xs_src)
            B.tube("tr", [W3(ox + xs_src, yc, 0.004), W3(ox + xs_scr, yc + k * (xs_scr - xs_src), 0.004)], 0.009, traj)
            for t in (0.25, 0.55, 0.8):
                x = xs_src + t * (xs_scr - xs_src)
                B.sphere("zarracha", W3(ox + x, yc + k * (x - xs_src), 0.06), 0.06, ball, seg=20)
    for yy in (yc - 110, yc + 85, yc - 12):
        k = (yy - yc) / (xs_w - xs_src)
        B.tube("tr", [W3(ox + xs_src, yc, 0.004), W3(ox + xs_w - 7, yy, 0.004)], 0.009, traj)
        B.sphere("zarracha", W3(ox + xs_w - 14, yy - k * 7, 0.06), 0.06, B.mat("zarracha2", C.G3, rough=0.4), seg=20)
    yb = yc + (DSL / 2) * (xs_scr - xs_src) / (xs_w - xs_src)
    Ip = np.exp(-((ys - (2 * yc - yb)) / 17) ** 2) + np.exp(-((ys - yb) / 17) ** 2)
    Ip /= Ip.max()
    wall(ox)
    screen(ox, Ip, "ekran_zarracha")
    graph(ox, Ip)
    B.box("manba", W3(ox + xs_src - 12, yc, 0.2), (0.44, 0.40, 0.4), B.mat("manba_m", C.G1, rough=0.5))
    B.cylinder("manba_trubka", W3(ox + xs_src + 10, yc, 0.2), W3(ox + xs_src + 26, yc, 0.2), 0.08, B.mat("manba_m", C.G1, rough=0.5))
    # o'ng: to'lqinlar
    ox = 590
    wave_m = B.flat_mat("tolqin", C.mix(BLUE, "#FFFFFF", 0.35))

    def arcs(cx_, cy_, r, xmin, xmax):
        out, cur = [], []
        for a in np.linspace(-math.pi / 2, math.pi / 2, 160) if xmin >= cx_ - 1 else np.linspace(-math.pi, math.pi, 320):
            x, y = cx_ + r * math.cos(a), cy_ + r * math.sin(a)
            if xmin <= x <= xmax and ytop <= y <= ybot:
                cur.append(W3(x, y, 0.003))
            else:
                if len(cur) > 1:
                    out.append(cur)
                cur = []
        if len(cur) > 1:
            out.append(cur)
        return out
    for k in range(1, 11):
        for seg in arcs(ox + xs_src, yc, k * LAM, ox + xs_src, ox + xs_w - 7):
            B.tube("tolqin", seg, 0.0075, wave_m)
    for sl in (-1, 1):
        for k in range(1, 17):
            for seg in arcs(ox + xs_w, yc + sl * DSL / 2, k * LAM, ox + xs_w + 7, ox + xs_scr - 11):
                B.tube("tolqin", seg, 0.0065, wave_m)
    gold_m = B.flat_mat("yonalish", GOLD)
    for m_ in range(-3, 4):
        ptsm = []
        for x in np.linspace(xs_w + 8, xs_scr - 12, 60):
            lo, hi = yc - 260, yc + 260
            fn = lambda y: (math.hypot(x - xs_w, y - (yc - DSL / 2)) - math.hypot(x - xs_w, y - (yc + DSL / 2))) - m_ * LAM
            if fn(lo) * fn(hi) > 0:
                continue
            for _ in range(50):
                md = (lo + hi) / 2
                if fn(lo) * fn(md) <= 0:
                    hi = md
                else:
                    lo = md
            y = (lo + hi) / 2
            if ytop <= y <= ybot:
                ptsm.append((ox + x, y))
        for i in range(0, len(ptsm) - 1, 2):
            B.tube("yonalish", [W3(*ptsm[i], 0.006), W3(*ptsm[i + 1], 0.006)], 0.011, gold_m)
    Iw = R5.wave_I(ys, xs_w, xs_scr, yc)
    Iw /= Iw.max()
    wall(ox)
    screen(ox, Iw, "ekran_tolqin")
    graph(ox, Iw)
    B.sphere("manba_nur", W3(ox + xs_src, yc, 0.1), 0.1, B.mat("nur", GOLD, emit=1.5), seg=32)
    # pastki lenta: elektronlar birma-bir
    rng = np.random.default_rng(51)
    yy = np.linspace(yc - 205, yc + 205, 4000)
    pdf = R5.wave_I(yy, xs_w, xs_scr, yc)
    cdf = np.cumsum(pdf)
    cdf /= cdf[-1]
    pw, ph, py = 330, 74, 572
    for i, (n, x0) in enumerate([(10, 40), (100, 395), (10000, 750)]):
        k = 6
        img = Image.new("RGB", (pw * k, ph * k), C.hex2rgb(BLUE))
        dr = ImageDraw.Draw(img)
        u = rng.random(n)
        sx = np.interp(u, cdf, yy)
        px = (sx - (yc - 205)) / 410 * pw * k
        pyy = (4 + rng.random(n) * (ph - 8)) * k
        rad = (1.7 if n < 1000 else 0.8) * k
        for a, b in zip(px, pyy):
            dr.ellipse([a - rad, b - rad, a + rad, b + rad], fill=(255, 244, 218))
        p = _tmp(f"nuqtalar_{n}.png")
        img.save(p)
        B.box("panel", W3(x0 + pw / 2, py + ph / 2, 0.02), (pw / 100, ph / 100, 0.04), B.mat("panel_m", BLUE))
        B.plane_uv("panel_yuz", [W3(x0, py + ph, 0.0405), W3(x0 + pw, py + ph, 0.0405), W3(x0 + pw, py, 0.0405),
                                 W3(x0, py, 0.0405)], B.image_mat(f"nuqtalar{n}", p))
    B.sun(direction=(0.45, -0.5, -1.0), strength=2.2, angle=8)
    B.world("#FFFFFF", 0.85)
    top_camera(W, H)
    lab = [C.text(22 + xs_src + 230, 48, "zarrachalar: 2 yo‘l", anchor="middle", weight="bold"),
           C.text(590 + xs_src + 230, 48, "to‘lqinlar: interferensiya", anchor="middle", weight="bold")]
    for oxx in (22, 590):
        lab += [C.text(oxx + xs_src - 10, 540, "manba", anchor="middle", size=C.FS_SMALL),
                C.text(oxx + xs_w, 540, "ikki tirqish", anchor="middle", size=C.FS_SMALL),
                C.text(oxx + xs_scr + 4, 540, "ekran", anchor="middle", size=C.FS_SMALL)]
    for n, x0 in [(10, 40), (100, 395), (10000, 750)]:
        lab.append(C.text(x0 + pw / 2, py + ph + 36, f"{n:,}".replace(",", " "), anchor="middle"))
    finish("rasm_5-1", "Rasm 5.1. Ikki tirqishli tajriba", W, H, lab)


# =========================================================================
# 5.2 — Shryodinger mushugi
# =========================================================================
def rasm_5_2():
    import bpy
    from PIL import Image, ImageDraw
    W, H = 540, 640
    B.reset(samples=96)
    B.size(W, H)
    kont = B.collection("kontur")
    wood = B.mat("karton", C.mix(CREAM, GOLD, 0.40), rough=0.85)
    wood_in = B.mat("karton_ichi", C.mix(CREAM, GOLD, 0.30), rough=0.9)
    glass = B.mat("oyna", "#DDE6EE", rough=0.05, alpha=0.06, spec=0.8)
    bw, bd, bh, t = 4.0, 3.0, 2.5, 0.06
    B.box("pol", (0, 0, t / 2), (bw, bd, t), wood_in, kont)
    B.box("orqa", (0, bd / 2, bh / 2), (bw, t, bh), wood_in, kont)
    B.box("chap", (-bw / 2, 0, bh / 2), (t, bd, bh), wood_in, kont)
    B.box("ong", (bw / 2, 0, bh / 2), (t, bd, bh), wood, kont)
    B.box("old", (0, -bd / 2, bh / 2), (bw, t, bh), glass, kont)
    ang = math.radians(-138)
    off = Vector((0, -bd / 2, 0))
    rot = Matrix.Rotation(ang, 3, "X") @ off
    B.box("qopqoq", (0, bd / 2 + rot.y, bh + rot.z), (bw, bd, t), wood, kont, rot=(ang, 0, 0))
    # mushuk
    cx, cy = -0.95, 0.15
    fur = B.mat("jun", C.G3, rough=0.8)
    furd = B.mat("jun_toq", C.G2, rough=0.8)
    cream = B.mat("qaymoq", CREAM, rough=0.7)
    pink = B.mat("pushti", C.mix(CREAM, ACCENT, 0.3), rough=0.7)
    white = B.mat("oq", "#FFFFFF", rough=0.3)
    black = B.mat("qora", "#111111", rough=0.2)
    o = B.sphere("tana", (cx, cy, 0.68), 0.62, fur, seg=48)
    o.scale = (1.0, 0.85, 1.12)
    o = B.sphere("kokrak", (cx, cy - 0.42, 0.72), 0.36, cream, seg=40)
    o.scale = (0.8, 0.5, 1.2)
    B.sphere("bosh", (cx, cy - 0.06, 1.62), 0.47, fur, seg=48)
    for sg in (-1, 1):
        B.cylinder("quloq", (cx + sg * 0.26, cy - 0.02, 1.92), (cx + sg * 0.40, cy - 0.02, 2.30), 0.17, fur, seg=24, r2=0.0)
        B.cylinder("quloq_ichi", (cx + sg * 0.26, cy - 0.10, 1.95), (cx + sg * 0.37, cy - 0.10, 2.22), 0.10, pink, seg=24, r2=0.0)
        B.sphere("koz", (cx + sg * 0.17, cy - 0.44, 1.70), 0.12, white, seg=32)
        B.sphere("qorachiq", (cx + sg * 0.16, cy - 0.53, 1.75), 0.065, black, seg=24)
        B.sphere("tumshuq", (cx + sg * 0.075, cy - 0.47, 1.50), 0.11, cream, seg=24)
        B.sphere("panja", (cx + sg * 0.24, cy - 0.52, 0.12), 0.14, cream, seg=24)
        for k in (-1, 0, 1):
            B.tube("mo'ylov", [(cx + sg * 0.15, cy - 0.55, 1.50 + k * 0.04),
                               (cx + sg * 0.62, cy - 0.62, 1.53 + k * 0.10)], 0.007, B.flat_mat("mo'ylov_m", C.G1))
    for dx in (-0.08, 0, 0.08):
        B.tube("chiziq", [(cx + dx, cy - 0.32, 2.0), (cx + dx * 0.8, cy - 0.40, 1.86)], 0.022, furd)
    B.sphere("burun", (cx, cy - 0.55, 1.57), 0.05, B.mat("burun_m", ACCENT, rough=0.5), seg=20)
    tail = [(cx + 0.55, cy + 0.2, 0.15), (cx + 0.95, cy - 0.1, 0.15), (cx + 0.95, cy - 0.5, 0.35), (cx + 0.80, cy - 0.65, 0.75)]
    t_ = np.linspace(0, 1, 30)
    tp = [tuple((1 - u) ** 3 * np.array(tail[0]) + 3 * (1 - u) ** 2 * u * np.array(tail[1]) +
                3 * (1 - u) * u * u * np.array(tail[2]) + u ** 3 * np.array(tail[3])) for u in t_]
    B.tube("dum", tp, 0.09, fur)
    # savol belgisi
    q = bpy.data.curves.new("savol", "FONT")
    q.body = "?"
    q.size = 1.3
    q.extrude = 0.05
    q.align_x = "CENTER"
    q.font = bpy.data.fonts.load("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")
    qo = bpy.data.objects.new("savol", q)
    qo.location = (cx, cy, 2.55)
    qo.rotation_euler = (math.pi / 2, 0, 0)
    q.materials.append(B.mat("savol_m", BLUE, rough=0.4, alpha=0.35))
    bpy.context.scene.collection.objects.link(qo)
    # radioaktiv manba (trefoil teksturasi)
    sx, sy = 0.30, -0.45
    B.cylinder("manba", (sx, sy, t), (sx, sy, 0.32), 0.33, B.mat("manba_m", C.G2, rough=0.4, metal=0.3), seg=48)
    k = 256
    img = Image.new("RGB", (k, k), C.hex2rgb(GOLD))
    d = ImageDraw.Draw(img)
    for i in range(3):
        a0 = -90 + 120 * i - 30
        d.pieslice([k * 0.07, k * 0.07, k * 0.93, k * 0.93], a0, a0 + 60, fill=C.hex2rgb(BLUE))
    d.ellipse([k * 0.38, k * 0.38, k * 0.62, k * 0.62], fill=C.hex2rgb(GOLD))
    d.ellipse([k * 0.43, k * 0.43, k * 0.57, k * 0.57], fill=C.hex2rgb(BLUE))
    p = _tmp("trefoil.png")
    img.save(p)
    rr = 0.30
    B.plane_uv("trefoil", [(sx - rr, sy - rr, 0.325), (sx + rr, sy - rr, 0.325), (sx + rr, sy + rr, 0.325),
                           (sx - rr, sy + rr, 0.325)], B.image_mat("trefoil_m", p, emission=False))
    # Geyger hisoblagichi
    gx, gy = 1.25, 0.65
    B.box("hisoblagich", (gx, gy, 0.48), (1.0, 0.6, 0.85), B.mat("hisob_m", BLUE, rough=0.5), kont)
    B.cylinder("siferblat", (gx - 0.12, gy - 0.28, 0.48), (gx - 0.12, gy - 0.30, 0.48), 0.19, cream, seg=48)
    B.cylinder("strelka", (gx - 0.12, gy - 0.305, 0.48), (gx + 0.0, gy - 0.305, 0.62), 0.015, B.mat("str", ACCENT), seg=8)
    B.box("chiroq", (gx + 0.24, gy - 0.28, 0.58), (0.18, 0.02, 0.07), B.mat("chiroq_m", GOLD, emit=0.5))
    B.cylinder("trubka", (gx - 0.42, gy - 0.1, 0.25), (sx + 0.15, sy + 0.25, 0.42), 0.07, B.mat("trubka_m", C.G4, rough=0.3, metal=0.5), seg=24)
    # bolg'acha va zahar idishchasi
    vx, vy = 1.35, -0.55
    prof = [(0.0, 0.0), (0.32, 0.0), (0.35, 0.07), (0.32, 0.30), (0.12, 0.54), (0.11, 0.78), (0.13, 0.83)]
    B.lathe("idish", prof, B.mat("shisha", "#E8EEF2", rough=0.05, alpha=0.3, spec=0.8), (vx, vy, t))
    liq = [(0.0, 0.01), (0.30, 0.01), (0.32, 0.07), (0.30, 0.25), (0.0, 0.25)]
    B.lathe("zahar", liq, B.mat("zahar_m", ACCENT, rough=0.3), (vx, vy, t))
    B.cylinder("tiqin", (vx, vy, t + 0.8), (vx, vy, t + 0.93), 0.13, B.mat("tiqin_m", C.G1), seg=24)
    pv = (gx + 0.1, gy - 0.25, 1.05)
    B.sphere("o'q", pv, 0.06, B.mat("metall", C.G4, rough=0.3, metal=0.6), seg=20)
    B.cylinder("dasta", pv, (vx, vy + 0.05, 1.25), 0.04, B.mat("metall", C.G4, rough=0.3, metal=0.6), seg=12)
    B.box("bolgacha", (vx, vy + 0.05, 1.25), (0.38, 0.18, 0.18), B.mat("bolg_m", C.G2, rough=0.4, metal=0.4), kont)
    wp = [(gx + 0.42, gy, 0.5), (gx + 0.6, gy - 0.2, 0.75), (pv[0] + 0.1, pv[1], pv[2] + 0.05)]
    B.tube("sim", wp, 0.02, B.mat("sim_m", GOLD, rough=0.4))
    B.outlines(kont)
    B.sun(direction=(0.35, 0.55, -1.0), strength=2.3, angle=12)
    B.world("#FFFFFF", 0.9)
    cam = B.camera((-2.2, -10.5, 6.6), (0.1, 0.3, 1.3), lens=50)
    pts = [(sx_ * bw / 2, sy_ * bd / 2, z) for sx_ in (-1, 1) for sy_ in (-1, 1) for z in (0, bh)]
    pts += [(0, bd / 2 + rot.y * 2, bh + rot.z * 2)]
    import bpy as _b
    fit_camera2(cam, pts, span=(0.96, 0.82), top=0.02)
    P = B.project
    src = P((sx, sy, 0.33))
    vial = P((vx + 0.05, vy, 0.16))
    cnt = P((gx, gy - 0.28, 0.6))
    lab = [C.text(18, 592, "radioaktiv atom"), C.leader([(110, 572), (110, 556), (src[0] - 30, 556), src]),
           C.text(W - 18, 592, "zahar", anchor="end"), C.leader([(W - 50, 572), (W - 50, 556), vial]),
           C.text(W - 18, 630, "hisoblagich", anchor="end"),
           C.leader([(W - 170, 620), (W - 190, 620), (W - 190, cnt[1] + 40), cnt])]
    finish("rasm_5-2", "Rasm 5.2. Shryodinger mushugi", W, H, lab)


# =========================================================================
# 5.3 — Tarmoqlanuvchi olamlar
# =========================================================================
def rasm_5_3():
    W, H = 1120, 700
    B.reset(samples=64)
    B.size(W, H)
    rng = np.random.default_rng(53)
    xs = [70, 255, 420, 618, 840, 1080]

    class N:
        def __init__(self, d):
            self.d, self.kids, self.y = d, [], None
    root, m1 = N(0), N(1)
    root.kids = [m1]
    up, down = N(2), N(2)
    m1.kids = [up, down]

    def grow(node, depth):
        if depth >= len(xs) - 1:
            return
        k = 2 if depth >= 4 else int(rng.choice([2, 3], p=[0.4, 0.6]))
        node.kids = [N(depth + 1) for _ in range(k)]
        for c in node.kids:
            grow(c, depth + 1)
    grow(up, 2)
    grow(down, 2)
    leaves = []

    def collect(n):
        if not n.kids:
            leaves.append(n)
        for c in n.kids:
            collect(c)
    collect(root)
    for i, lf in enumerate(leaves):
        lf.y = 40 + (625 - 40) * i / (len(leaves) - 1)

    def place(n):
        if n.kids:
            for c in n.kids:
                place(c)
            n.y = sum(c.y for c in n.kids) / len(n.kids)
    place(root)
    root.y = m1.y
    widths = [12, 12, 9, 6.5, 4.6, 3.4]
    mats = [B.mat(f"shox{d}", C.mix(BLUE, "#FFFFFF", 0.09 * d), rough=0.5) for d in range(6)]
    gold_m = B.mat("tugun", GOLD, rough=0.4)
    leaf_m = B.mat("barg", BLUE, rough=0.4)

    def bez(x0, y0, x1, y1, n=40):
        t = np.linspace(0, 1, n)
        X = (1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * (x0 + (x1 - x0) * 0.55) + 3 * (1 - t) * t * t * (x0 + (x1 - x0) * 0.45) + t ** 3 * x1
        Y = (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * y0 + 3 * (1 - t) * t * t * y1 + t ** 3 * y1
        return X, Y

    def draw(n):
        for c in n.kids:
            X, Y = bez(xs[n.d], n.y, xs[c.d], c.y)
            B.tube("shox", [W3(x, y, 0.06) for x, y in zip(X, Y)], widths[c.d] / 200, mats[c.d])
            if 2 <= c.d <= 3 and c.kids:
                B.sphere("tugun", W3(xs[c.d], c.y, 0.06), (widths[c.d] * 0.9 + 3) / 100, gold_m, seg=24)
            if not c.kids:
                B.sphere("olam", W3(xs[c.d], c.y, 0.06), 0.055, leaf_m, seg=20)
            draw(c)
    draw(root)
    B.cylinder("ildiz_disk", W3(xs[0], root.y, 0.0), W3(xs[0], root.y, 0.04), 0.38, B.mat("disk", CREAM, rough=0.8), seg=64)
    B.sphere("sayyora", W3(xs[0], root.y, 0.2), 0.16, B.mat("sayyora_m", C.mix(BLUE, "#FFFFFF", 0.15), rough=0.5), seg=48)
    ring = [W3(xs[0] + 27 * math.cos(a), root.y + 9 * math.sin(a), 0.2 + 0.06 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 80)]
    B.tube("halqa", ring, 0.018, B.mat("halqa_m", GOLD, rough=0.4), cyclic=True)
    wood = B.mat("quti", C.mix(CREAM, GOLD, 0.45), rough=0.7)
    wood_d = B.mat("quti_ichi", C.mix(CREAM, GOLD, 0.25), rough=0.8)

    def small_box(cx_, cy_, s, open_=False, cat=False):
        z0 = 0.12
        sz = 0.30 * s
        if not open_:
            B.box("quti", W3(cx_, cy_, z0 + sz / 2), (sz, sz * 0.75, sz), wood)
            return
        for (dx, dy, wx, wy) in ((0, -sz * 0.36, sz, 0.02), (0, sz * 0.36, sz, 0.02), (-sz / 2, 0, 0.02, sz * 0.75),
                                 (sz / 2, 0, 0.02, sz * 0.75)):
            B.box("quti_devor", W3(cx_ + dx * 100, cy_ - dy * 100, z0 + sz / 2), (wx, wy, sz), wood)
        B.box("quti_pol", W3(cx_, cy_, z0 + 0.01), (sz, sz * 0.75, 0.02), wood_d)
        B.box("qopqoq", W3(cx_, cy_ - sz * 0.36 * 100 - 4, z0 + sz + 0.09), (sz, 0.02, sz * 0.7), wood, rot=(math.radians(-25), 0, 0))
        if cat:
            hz = z0 + sz * 0.95
            fur = B.mat("jun", C.G3, rough=0.8)
            B.sphere("mushuk_bosh", W3(cx_, cy_, hz), 0.11 * s, fur, seg=32)
            for sg in (-1, 1):
                B.cylinder("quloq", W3(cx_ + sg * 6 * s, cy_, hz + 0.06 * s), W3(cx_ + sg * 10 * s, cy_, hz + 0.18 * s), 0.045 * s, fur, seg=16, r2=0.0)
                B.sphere("koz", W3(cx_ + sg * 4 * s, cy_ + 3 * s, hz + 0.08 * s), 0.028 * s, B.mat("oq", "#FFFFFF", rough=0.3), seg=12)
    B.cylinder("o'lchov_disk", W3(xs[1], m1.y, 0.0), W3(xs[1], m1.y, 0.03), 0.34, B.mat("disk_o", "#FFFFFF", rough=0.8), seg=64)
    B.tube("o'lchov_halqa", [W3(xs[1] + 34 * math.cos(a), m1.y + 34 * math.sin(a), 0.035) for a in np.linspace(0, 2 * math.pi, 80)],
           0.012, B.flat_mat("oltin_h", GOLD), cyclic=True)
    small_box(xs[1], m1.y + 4, 1.5)
    bx = (xs[1] + xs[2]) / 2 + 10

    def ybez(y0, y1, t=0.5):
        return (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * y0 + 3 * (1 - t) * t * t * y1 + t ** 3 * y1
    yu, yd = ybez(m1.y, up.y), ybez(m1.y, down.y)
    for yy_, cat in ((yu, True), (yd, False)):
        B.cylinder("natija_disk", W3(bx, yy_, 0.0), W3(bx, yy_, 0.03), 0.30, B.mat("disk_o", "#FFFFFF", rough=0.8), seg=64)
        B.tube("natija_halqa", [W3(bx + 30 * math.cos(a), yy_ + 30 * math.sin(a), 0.035) for a in np.linspace(0, 2 * math.pi, 80)],
               0.009, B.flat_mat("kok_h", BLUE), cyclic=True)
        small_box(bx, yy_ + 3, 1.3, open_=True, cat=cat)
    B.sun(direction=(0.4, -0.55, -1.0), strength=2.3, angle=10)
    B.world("#FFFFFF", 0.85)
    top_camera(W, H)
    lab = [C.text(xs[1] - 52, m1.y + 72, "kvant o‘lchov", anchor="middle"), C.text(W - 20, H - 20, "vaqt →", anchor="end")]
    finish("rasm_5-3", "Rasm 5.3. Tarmoqlanuvchi olamlar", W, H, lab)


# =========================================================================
# 6.1 — To'rt darajali multikoinot (pog'onali disklar)
# =========================================================================
def rasm_6_1():
    import bpy
    W = H = 1120
    B.reset(samples=64)
    B.size(W, H)
    rng = np.random.default_rng(61)
    cx, cy = 560, 560
    radii = [175, 300, 422, 548]
    fills = [C.mix(CREAM, "#FFFFFF", 0.25), C.mix(CREAM, BLUE, 0.20), C.mix(CREAM, BLUE, 0.46), C.mix(CREAM, BLUE, 0.78)]
    inks = [BLUE, BLUE, CREAM, CREAM]
    kont = B.collection("kontur")
    zt = {}
    for k in range(3, -1, -1):
        z1 = 0.12 * (4 - k)
        zt[k] = z1
        B.cylinder(f"daraja{k + 1}", W3(cx, cy, 0), W3(cx, cy, z1), radii[k] / 100, B.mat(f"daraja{k}", fills[k], rough=0.8), kont, seg=160)

    def free(x, y, rmin, rmax, pad=0):
        d = math.hypot(x - cx, y - cy)
        if not (rmin + pad < d < rmax - pad):
            return False
        a = math.degrees(math.atan2(y - cy, x - cx)) % 360
        return not (192 < a < 348 and d > rmax - 64)
    # I — galaktikalar
    gm = B.mat("galaktika", GOLD, rough=0.5, emit=0.2)
    for gx in np.arange(cx - 170, cx + 171, 46):
        for gy in np.arange(cy - 170, cy + 171, 46):
            x, y = gx + rng.uniform(-10, 10), gy + rng.uniform(-10, 10)
            if not free(x, y, 30, radii[0], 12) or (abs(x - cx) < 160 and 572 < y < 662):
                continue
            rot = rng.uniform(0, 2 * math.pi)
            B.sphere("yadro", W3(x, y, zt[0] + 0.02), 0.035, gm, seg=16)
            for sg in (-1, 1):
                arm = [(x + sg * (3 + 10 * t) * math.cos(rot + 2.2 * t), y + sg * (3 + 10 * t) * math.sin(rot + 2.2 * t))
                       for t in np.linspace(0, 1, 12)]
                B.tube("qol", [W3(px, py, zt[0] + 0.012) for px, py in arm], 0.011, gm)
    # II — pufakchalar
    cols = [GOLD, ACCENT, CREAM, C.mix(BLUE, "#FFFFFF", 0.55), C.G4, C.mix(ACCENT, CREAM, 0.5)]
    bmats = [B.mat(f"pufak{i}", c, rough=0.15, spec=0.9) for i, c in enumerate(cols)]
    placed = []
    tries = 0
    while len(placed) < 40 and tries < 6000:
        tries += 1
        r_ = rng.uniform(9, 25)
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(radii[0] + r_ + 6, radii[1] - r_ - 6)
        x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        if not free(x, y, radii[0], radii[1], r_) or any(math.hypot(x - px, y - py) < r_ + pr + 7 for px, py, pr in placed):
            continue
        placed.append((x, y, r_))
        B.sphere("pufak", W3(x, y, zt[1]), r_ / 100, bmats[len(placed) % len(cols)], seg=32)
    # III — tarmoqlar
    tm = B.mat("tarmoq", CREAM, rough=0.6)

    def branch(x, y, ang, ln, depth):
        if depth == 0:
            return
        x2, y2 = x + ln * math.cos(ang), y + ln * math.sin(ang)
        B.tube("tarmoq", [W3(x, y, zt[2] + 0.01), W3(x2, y2, zt[2] + 0.01)], (0.45 + 0.25 * depth) * C.SW / 200, tm)
        for da in (-0.42, 0.42):
            branch(x2, y2, ang + da, ln * 0.7, depth - 1)
    for k in range(20):
        a = 2 * math.pi * k / 20 + 0.1
        if 196 < math.degrees(a) % 360 < 344:
            continue
        r0 = radii[1] + 18
        branch(cx + r0 * math.cos(a), cy + r0 * math.sin(a), a, 34, 4)
    for k in range(9):
        a = math.radians(198 + 148 * (k + 0.5) / 9)
        r0 = radii[1] + 12
        branch(cx + r0 * math.cos(a), cy + r0 * math.sin(a), a, 20, 3)
    # IV — matematik belgilar va ko'pyoqlar
    font = bpy.data.fonts.load("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    sm = B.mat("belgi", CREAM, rough=0.5)
    pm = B.mat("koplik", GOLD, rough=0.35, metal=0.3)
    syms = ["π", "∞", "∑", "∫", "√2", "∂", "φ", "e", "i", "ℵ₀", "∇", "≅", "∈", "∀", "ħ"]
    k_s = 0
    for k in range(30):
        a = 2 * math.pi * k / 30 + 0.05
        ad = math.degrees(a) % 360
        rr = (radii[2] + radii[3]) / 2 + (18 if k % 2 else -14)
        if 194 < ad < 346:
            rr = radii[2] + 34
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        if k % 2 == 0:
            cu = bpy.data.curves.new("belgi", "FONT")
            cu.body = syms[k_s % len(syms)]
            k_s += 1
            cu.size = 0.5
            cu.extrude = 0.015
            cu.align_x = "CENTER"
            cu.align_y = "CENTER"
            cu.font = font
            ob = bpy.data.objects.new("belgi", cu)
            ob.location = W3(x, y, zt[3] + 0.016)
            cu.materials.append(sm)
            bpy.context.scene.collection.objects.link(ob)
        else:
            sh = (k // 2) % 4
            s = 0.15
            if sh == 0:      # kub (sim)
                V = [(x / 100 + dx * s, -y / 100 + dy * s, zt[3] + s + dz * s) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
                for i in range(8):
                    for j in range(i + 1, 8):
                        if sum(1 for p, q in zip(V[i], V[j]) if abs(p - q) > 1e-9) == 1:
                            B.tube("kub", [V[i], V[j]], 0.012, pm)
            elif sh == 1:    # tetraedr
                V = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
                V = [(x / 100 + p[0] * s * 0.8, -y / 100 + p[1] * s * 0.8, zt[3] + s + p[2] * s * 0.8) for p in V]
                B.mesh("tetraedr", V, [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)], pm, smooth=False)
            elif sh == 2:    # oktaedr
                V = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
                V = [(x / 100 + p[0] * s, -y / 100 + p[1] * s, zt[3] + s + p[2] * s) for p in V]
                F = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
                B.mesh("oktaedr", V, F, pm, smooth=False)
            else:            # tor (torus)
                ring = [(x / 100 + s * math.cos(t), -y / 100 + s * math.sin(t), zt[3] + 0.05) for t in np.linspace(0, 2 * math.pi, 48)]
                B.tube("halqa", ring, 0.035, pm, cyclic=True)
    B.sphere("bizning_koinot", W3(cx, cy, zt[0] + 0.02), 0.13, B.mat("markaz", GOLD, rough=0.35, spec=0.6), seg=48)
    B.outlines(kont)
    B.sun(direction=(0.55, -0.6, -0.75), strength=2.4, angle=6)
    B.world("#FFFFFF", 0.8)
    top_camera(W, H)
    defs, lab = [], []
    names = ["I daraja: gorizontdan nari", "II daraja: pufakcha-koinotlar", "III daraja: kvant tarmoqlari",
             "IV daraja: matematik tuzilmalar"]
    for k, (r, nm) in enumerate(zip(radii, names)):
        rr = r - 40
        pid = f"yoy{k + 1}"
        defs.append(f'<path id="{pid}" d="M{C.f(cx - rr)},{C.f(cy)} A{C.f(rr)},{C.f(rr)} 0 0 1 {C.f(cx + rr)},{C.f(cy)}"/>')
        lab.append(f'<text font-size="{C.FS}" fill="{inks[k]}" font-weight="bold">'
                   f'<textPath href="#{pid}" xlink:href="#{pid}" startOffset="50%" text-anchor="middle">{C.esc(nm)}</textPath></text>')
    lab.append(C.text_lines(cx, cy + 58, ["bizning kuzatiladigan", "koinot"], anchor="middle", size=C.FS_SMALL))
    lab.append(C.line(cx, cy + 16, cx, cy + 30, stroke=BLUE, sw=C.SW))
    finish("rasm_6-1", "Rasm 6.1. To‘rt darajali multikoinot", W, H, lab, defs="\n".join(defs))


def fit_camera2(cam, pts3d, span=(0.95, 0.86), top=0.10):
    sys.path.insert(0, B.HERE)
    import bl_rasmlar
    bl_rasmlar.fit_camera(cam, pts3d, span, top)


if __name__ == "__main__":
    for w in sys.argv[1:]:
        globals()["rasm_" + w.replace("-", "_")]()
