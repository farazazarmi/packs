#!/usr/bin/env python3
"""Previz for the 911 film: ONE continuous camera move, 57.5 s. v4: eight real models, toy physics, smooth changes.

    BL=/Applications/Blender.app/Contents/MacOS/Blender
    $BL -b -P previz911.py -- --stills 0.5,3.7,13.75     stills at these times (s) -> stills/
    $BL -b -P previz911.py -- --render                   all frames as JPEG -> frames/ (resumes)
    $BL -b -P previz911.py -- --blend                    save previz911.blend to open and scrub

The windowsill world is built 50 times life size, so the toy is the same model as the real car and one camera
path runs from the child's hand to the lookout without a cut. The eight cars come from cars911.py; each one is
its own model and they change at SWAP, hidden by something in the shot or blended over a few frames. The camera is keyed around the car
(angle, distance, height) and everything is baked per frame. Units are metres; the car starts along +X.
"""
import bpy, bmesh, math, os, sys, json, random
import numpy as np
from mathutils import Vector, Matrix, Euler, noise as mnoise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cars911 as C
FPS, DUR = 24, 57.5
NF = int(FPS * DUR)
TOY = 50.0
OBJ, MATS, CARS, MORPHS = {}, {}, [], []

# year, moment the change is hidden (s), length m, width m
# The years are the ones Porsche itself gives for each generation (director's note: "go with what Porsche says"):
# G series 1973, 964 1989. The cars on the sheets are unchanged (911 2.7 of model year 1974, 964 Carrera 4 at launch).
GENS = [(1963, 0.0, 4.16, 1.61), (1973, 13.75, 4.29, 1.65), (1989, 18.75, 4.25, 1.65), (1993, 23.75, 4.25, 1.74),
        (1997, 28.5, 4.43, 1.77), (2004, 33.75, 4.43, 1.81), (2011, 38.75, 4.49, 1.81), (2018, 42.55, 4.52, 1.85)]
TRANS = [("T0 toy to real", 6.25, 8.75), ("T1 the pass", 12.5, 15.0), ("T2 the trunks", 17.5, 20.0),
         ("T3 over the bonnet", 22.5, 25.0), ("T4 over the top", 27.5, 30.0), ("T5 round the nose", 32.5, 35.0),
         ("T6 the bridge", 37.5, 40.0), ("T7 down the back", 41.0, 43.5)]
T_LIFT, T_TOUCH, T_REL = 2.5, 4.86, 6.1
T_FLY_END = T_LIFT + (T_TOUCH - T_LIFT) / 0.9959      # the lift's arc is aimed a hair past the touch: the toy arrives moving
TOUCH_PITCH = 0.07                                     # nose down by this much (rad) when the front wheels touch
REAR_LAG = 0.045                                       # the rear wheels come down this much later
HOPS = [(0.045, 0.105, 0.15), (0.150, 0.06, 0.04)]     # then two small hops: start (s after the touch), length (s), height (m x 50)
# each change of generation: the moment, and half the length of the blend (0 = swapped in one frame while the car is hidden)
# v7 (director's note: "you shouldn't feel the cut or camera stop", the car "should be visible all" the way,
# and he likes the door pass, the tunnel and the drone view): the three changes that are not hidden by the place
# (T1, T3, T5, T7) all happen the way T1 does - in one flowing pass close over the car's own bodywork, with a short blend
# while paint fills the frame, coming out to a side of the car that has not been seen for some seconds.
SWAP = [(13.75, 0.085), (18.75, 0.0), (23.75, 0.085), (28.5, 0.0), (33.75, 0.085), (38.75, 0.0), (42.55, 0.085)]
T_TUN_IN, T_TUN_OUT, T_BRIDGE, T_FOREST_END, T_STOP = 27.5, 29.35, 38.75, 47.4, 52.2

# v8: a change of generation that can be WATCHED (director's note: "I want to see the transformation ... like the
# parts is changing ... but smooth, mechanical and realistic", "seamless, detailed and correct change, not random ...
# minimal"). During the T3 pass the 964 becomes the 993 part by part, and only by its real differences: every measured
# figure of the body moves between the two cars' own values. The change runs along the car with the camera - the nose
# while the camera rises over it, the mirror as it passes, the hips and the tail as it reaches them - so what changes
# is always what is in the picture. For each frame of the change one car is built at that frame's state.
# Timed to the camera, which in v9 stands back through the change (director's note: "camera angle a bit like zoom out, so
# shows the changing ... smooth and recognizable"): the whole car is in the picture and the change runs along it in
# order, one group of parts after the other, like a mechanism - lamps, nose, face, mirror and middle, tail.
MORPH = dict(a=2, b=3, lamp=(22.55, 23.15), nose=(22.75, 23.35), face=(22.95, 23.55), mirror=(23.50, 24.00),
             mid=(23.50, 24.10), rear=(24.05, 24.90))
MGROUPS = ("lamp", "nose", "face", "mirror", "mid", "rear")
MF0 = int(math.ceil(min(MORPH[k][0] for k in MGROUPS) * FPS)) + 1     # first and last frame shown as a car in between
MF1 = int(math.floor(max(MORPH[k][1] for k in MGROUPS) * FPS)) + 1

# speed of the car (t, m/s). On the sill these are toy speeds times 50.
VK = [(0, 2.0), (0.8, 8.5), (1.7, 6.0), (2.5, 7.5), (3.8, 9.0), (5.0, 2.5), (5.4, 4.0), (6.1, 13.0), (8.5, 21.0),
      (12.5, 22.5), (15, 23), (27.5, 23.5), (30, 24), (35, 22), (36, 18.5), (40, 19), (42.5, 23), (45, 26.5),
      (47.5, 26), (48.5, 22), (50, 15), (T_STOP, 0.0), (DUR + 1, 0.0)]
# road curves, by the time the car is in them: (from s, to s, radius m; + is left)
CURVES = [(15.0, 17.5, 200), (20.0, 22.5, -220), (25.2, 26.9, 170), (30.6, 32.4, -260), (35.0, 37.1, 75),
          (39.3, 41.0, -80), (47.3, 50.2, 160)]
# camera around the car: t, angle deg (0 = in front, -90 = right side, +-180 = behind), distance, height, lens,
# then the point it looks at in the car's frame (forward, left, up)
CK = [
    (0.0, -78, 11.0, 3.2, 60, 0.3, 0, 0.6), (1.3, -88, 10.5, 3.4, 60, 0.3, 0, 0.6), (2.5, -96, 10.0, 3.0, 60, 0.2, 0, 0.7),
    (3.75, -100, 15.0, 9.5, 50, 0.0, 0, 0.6), (5.0, -112, 9.5, 2.6, 58, 0.2, 0, 0.6), (6.1, -128, 8.0, 1.6, 52, 0.4, 0, 0.6),
    # toy to real: round the back of the car, low, to the left front wheel
    (7.3, -180, 6.5, 1.0, 38, 0.5, 0, 0.55), (8.2, -232, 4.6, 0.7, 35, 0.8, 0.3, 0.45), (8.75, -262, 3.4, 0.6, 35, 0.9, 0.5, 0.42),
    (10.0, -305, 4.6, 0.9, 35, 0.3, 0, 0.6), (12.0, -340, 6.6, 1.3, 40, 0, 0, 0.6), (12.5, -347, 7.0, 1.1, 40, 0, 0, 0.6),
    # T1: across the nose and down the right side as it passes
    (13.0, -372, 5.6, 0.95, 32, 0, 0, 0.6), (13.4, -405, 3.6, 0.8, 28, 0, 0, 0.6), (13.75, -450, 2.1, 0.75, 24, 0, 0, 0.6),
    (14.1, -500, 3.4, 0.8, 28, 0, 0, 0.6), (15.0, -532, 7.5, 1.2, 40, 0, 0, 0.6), (16.5, -575, 7.5, 1.5, 45, 0, 0, 0.6),
    # T2: a wide arc outside the tree line, trunks wiping
    (17.5, -600, 11.5, 1.4, 70, 0, 0, 0.6), (18.75, -630, 12.5, 1.4, 80, 0, 0, 0.6), (20.0, -665, 11.0, 1.4, 70, 0, 0, 0.6),
    (21.25, -690, 6.4, 1.1, 42, 0, 0, 0.6), (22.4, -701, 5.1, 1.35, 36, 0.3, 0, 0.65),
    # T3 (v9): one unbroken arc with the whole car in the picture: the camera lifts in front of it, swings high round its
    # right side about five and a half metres out, and comes down behind. The car changes along its length as the
    # camera goes round - face first, tail last - so every part is seen while it moves. About 3.5 to 6.5 m/s against
    # the car the whole way.
    (23.0, -718, 5.6, 2.6, 34, 0.6, 0, 0.75), (23.6, -756, 5.44, 2.9, 32, 0.3, 0, 0.72),
    (24.2, -797.5, 5.53, 2.6, 32, 0, 0, 0.7), (24.8, -837.5, 5.64, 2.1, 34, -0.4, 0, 0.7),
    (25.4, -872.5, 5.64, 1.6, 36, -0.5, 0, 0.7), (26.0, -892, 6.2, 1.7, 36, 0, 0, 0.7),
    (26.6, -910, 7.4, 2.3, 33, 0.8, 0, 0.9), (27.0, -903, 8.6, 3.0, 31, 1.5, 0, 1.2), (27.4, -895, 10.0, 4.5, 28, 6, 0, 2.5),
    # T4: up and over in one curve; the car comes out first, then the camera dives after it
    (27.9, -905, 12.0, 14.0, 26, 20, 0, 6), (28.5, -915, 9.0, 21.0, 24, 22, 0, 2), (29.0, -910, 5.0, 19.0, 24, 8, 0, 0.8),
    (29.35, -905, 2.0, 15.5, 26, 2.5, 0, 0.6), (29.9, -900, 9.0, 10.5, 28, 1, 0, 0.7), (30.6, -900, 10.0, 4.5, 30, 0.5, 0, 0.7),
    (31.3, -925, 6.5, 1.6, 35, 0.3, 0, 0.6), (32.0, -941.5, 3.47, 0.8, 33, 0.2, 0.4, 0.55),
    # T5: low along the left side from the rear wheel forward, closing on the paint, past the front wheel, round the
    # front wing and the corner of the nose, and out in front: the face that appears is the 997's, its round lamps back.
    # The camera keeps about 3 m/s against the car the whole way (measured), it never slows to look.
    # (the view leads the camera: it looks at the wing ahead, so the wheel slides through the frame and is not held;
    # in front of the car it rises at once, so the picture keeps turning)
    (32.6, -977.1, 1.80, 0.62, 28, 1.1, 0.6, 0.5), (33.15, -1028.2, 2.10, 0.6, 26, 2.0, 0.55, 0.52),
    (33.45, -1045.4, 2.55, 0.6, 24, 2.0, 0.45, 0.52), (33.75, -1060.7, 3.02, 0.64, 24, 1.7, 0.25, 0.54),
    (34.1, -1076.3, 3.91, 0.9, 30, 1.3, 0, 0.62), (34.6, -1084, 5.2, 1.9, 33, 0.6, 0, 0.62),
    (35.3, -1089, 6.6, 4.2, 35, 0.2, 0, 0.6), (36.2, -1092, 8.0, 8.0, 35, 0, 0, 0.6), (37.5, -1105, 8.0, 33.0, 28, 0, 0, 0.6),
    # T6: the view from above turns as the bridge passes
    (38.75, -1150, 8.0, 35.0, 28, 0, 0, 0.6), (40.0, -1195, 9.0, 22.0, 28, 0, 0, 0.6), (41.0, -1230, 4.0, 11.0, 26, 0, 0, 0.6),
    # T7: the drone view from above does not break off: it comes down in one curve onto the back of the car, close over
    # the rear window, the engine lid and the left rear haunch, slides off the tail, levels out behind it and swings on
    # round to the left side. As the rear deck fills the frame the car changes; the light bar that comes into view is
    # the 992's. The camera is behind its target the whole way down, so the picture never spins, and it never pauses.
    (41.7, -1252.2, 1.40, 5.0, 24, 0.2, 0, 0.9), (42.2, -1265.9, 1.46, 3.1, 24, -0.5, 0.2, 1.0),
    (42.55, -1274.4, 2.01, 1.95, 24, -1.0, 0.35, 0.95), (43.0, -1274.9, 3.31, 1.4, 28, -1.5, 0.2, 0.85),
    (43.45, -1282.4, 4.60, 1.08, 34, -1.6, 0, 0.72), (43.9, -1294.9, 5.24, 1.1, 37, -1.2, 0, 0.7),
    (44.4, -1310.9, 5.54, 1.12, 41, -0.8, 0, 0.68), (45.0, -1328.6, 6.02, 1.15, 46, -0.3, 0, 0.65),
    (46.3, -1350, 11.0, 1.2, 62, 0, 0, 0.6), (47.3, -1356, 11.5, 1.3, 62, 0, 0, 0.6),
    (48.6, -1410, 18.0, 9.0, 28, 0, 0, 0.6), (50.0, -1420, 26.0, 14.0, 24, 0, 0, 0.6), (52.3, -1418, 9.0, 2.0, 35, 0, 0, 0.6),
    (54.3, -1396.67, 7.145, 1.02, 35, 3.262, 2.610, 0.572), (DUR, -1396.67, 7.12, 1.02, 35, 3.262, 2.610, 0.572),
]
# the year of each car, in the edit only, always lying flat on the ground and never behind the car.
# "corner": on the ground in the near foreground, under the lower-left of the frame, turned to the camera; it stays there
# as the camera moves (the low, close shots show no other ground that the car does not cover).
# "flat": painted on the road at one place, for the shots from above; the car drives past it.
CORNER = dict(nx=-0.42, ny=-0.66, ws=0.36, hs=0.15)
YEARS = [
    (1963, 0.45, 2.45, "corner", dict(CORNER)),          # on the windowsill, before the hand lifts the toy
    (1973, 14.7, 16.9, "corner", dict(CORNER)),
    (1989, 19.0, 21.2, "corner", dict(CORNER)),
    (1993, 26.0, 27.5, "corner", dict(CORNER, nx=-0.5)), # once the camera has settled behind the car and the car has pulled clear of it
    (1997, 29.3, 31.2, "flat", dict(at="tunnel", ds=30.0, lat=0.0, top=0, size=5.6)),
    (2004, 36.0, 38.3, "flat", dict(at=36.75, ds=0.0, lat=0.0, top=180, size=5.6)),
    (2011, 38.9, 40.9, "flat", dict(at="bridge", ds=20.0, lat=-6.5, top=90, size=5.0)),
    (2018, 45.3, 47.4, "corner", dict(CORNER)),            # from the moment the camera has swung out wide enough
]
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "font.otf")   # any font file; only the year numbers of the edit preview use it
TOY_AT = (5.0, 4.6)           # the toy on the wall, in the stopped car's frame (forward, left)
STOP_LAT, WALL_NEAR, WALL_FAR, WALL_H = -9.0, -7.0, -13.5, 0.9

# ------------------------------------------------------------------------------------------- basics


def link(o, parent=None):
    bpy.context.scene.collection.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    OBJ[name] = o
    return link(o, parent)


def mat(name, col, rough=0.6, metal=0.0, emit=None, estr=0.0, alpha=1.0, tex=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def S(k, v):
        if k in p.inputs:
            p.inputs[k].default_value = v
    S("Base Color", (col[0], col[1], col[2], 1)); S("Roughness", rough); S("Metallic", metal)
    if emit is not None:
        S("Emission Color", (emit[0], emit[1], emit[2], 1)); S("Emission Strength", estr)
    if tex:
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        nz = nt.nodes.new("ShaderNodeTexNoise"); cr = nt.nodes.new("ShaderNodeValToRGB")
        mp.inputs["Scale"].default_value = tex[0]
        nz.inputs["Scale"].default_value = tex[1]; nz.inputs["Detail"].default_value = 8
        a = tex[2]
        e = cr.color_ramp.elements
        e[0].position, e[1].position = 0.32, 0.68
        e[0].color = (col[0] * (1 - a), col[1] * (1 - a), col[2] * (1 - a), 1)
        e[1].color = (min(1, col[0] * (1 + a)), min(1, col[1] * (1 + a)), min(1, col[2] * (1 + a)), 1)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
        nt.links.new(nz.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs["Color"], p.inputs["Base Color"])
    if alpha < 1.0:
        S("Alpha", alpha)
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass
    MATS[name] = (m, p)
    return m


class MB:
    """Collects boxes, cylinders, tubes and spheres into one mesh."""

    def __init__(s):
        s.bm = bmesh.new(); s.mi = 0

    def _tag(s, n0):
        s.bm.faces.ensure_lookup_table()
        for f in s.bm.faces[n0:]:
            f.material_index = s.mi

    def box(s, size, loc, rot=(0, 0, 0)):
        n0 = len(s.bm.faces)
        bmesh.ops.create_cube(s.bm, size=1.0, matrix=Matrix.LocRotScale(Vector(loc), Euler(rot), Vector(size)))
        s._tag(n0)

    def cyl(s, r, depth, loc, rot=(0, 0, 0), seg=24, r2=None):
        n0 = len(s.bm.faces)
        bmesh.ops.create_cone(s.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                              depth=depth, matrix=Matrix.LocRotScale(Vector(loc), Euler(rot), None))
        s._tag(n0)

    def tube(s, p1, p2, r, seg=12):
        p1, p2 = Vector(p1), Vector(p2)
        d = p2 - p1
        n0 = len(s.bm.faces)
        bmesh.ops.create_cone(s.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=d.length,
                              matrix=Matrix.LocRotScale((p1 + p2) / 2, d.to_track_quat("Z", "Y"), None))
        s._tag(n0)

    def sphere(s, r, loc, seg=16, scale=(1, 1, 1)):
        n0 = len(s.bm.faces)
        bmesh.ops.create_uvsphere(s.bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r,
                                  matrix=Matrix.LocRotScale(Vector(loc), None, Vector(scale)))
        s._tag(n0)

    def obj(s, name, mats, parent=None, loc=None, smooth=False):
        me = bpy.data.meshes.new(name)
        s.bm.to_mesh(me); s.bm.free()
        for m in mats:
            me.materials.append(m)
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
            try:
                me.set_sharp_from_angle(angle=math.radians(40))
            except Exception:
                pass
        o = bpy.data.objects.new(name, me)
        if loc is not None:
            o.location = loc
        OBJ[name] = o
        return link(o, parent)


def boolean_cut(target, cutter):
    md = target.modifiers.new("cut", "BOOLEAN"); md.object = cutter; md.operation = "DIFFERENCE"
    try:
        md.solver = "EXACT"
    except Exception:
        pass
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = target
    with bpy.context.temp_override(object=target, active_object=target, selected_objects=[target]):
        bpy.ops.object.modifier_apply(modifier="cut")


def n1(t, seed):
    return mnoise.noise(Vector((t, seed * 7.31, seed * 1.7)))


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, a, b):
    return ease((t - a) / (b - a)) if b != a else float(t >= a)


def morph_w(t):
    """Progress of each group of parts at time t (0 = the old car, 1 = the new)."""
    return {k: ramp(t, *MORPH[k]) for k in MGROUPS}


def pchip(xs, ys):
    """Monotone cubic through the keys: continuous speed, no overshoot between keys."""
    x, y = np.asarray(xs, float), np.asarray(ys, float)
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros_like(y)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(t):
        t = min(max(t, x[0]), x[-1])
        i = min(int(np.searchsorted(x, t, side="right")) - 1, len(x) - 2)
        u = (t - x[i]) / h[i]
        return ((2 * u ** 3 - 3 * u ** 2 + 1) * y[i] + (u ** 3 - 2 * u ** 2 + u) * h[i] * m[i]
                + (-2 * u ** 3 + 3 * u ** 2) * y[i + 1] + (u ** 3 - u ** 2) * h[i] * m[i + 1])
    return f

# ------------------------------------------------------------------------------------- time and road


DT = 1 / 240
_ts = np.arange(0, DUR + 1 + DT, DT)
_v = np.interp(_ts, [k[0] for k in VK], [k[1] for k in VK])
_v = np.convolve(np.pad(_v, (30, 30), mode="edge"), np.ones(61) / 61, mode="valid")
_v[_ts >= T_STOP + 0.12] = 0.0
S0 = 14.0
_s = np.concatenate([[0], np.cumsum((_v[1:] + _v[:-1]) / 2 * DT)]) + S0


def s_at(t):
    return float(np.interp(t, _ts, _s))


def v_at(t):
    return float(np.interp(t, _ts, _v))


S_END = s_at(DUR)
DS = 0.5
RS = np.arange(-80, S_END + 140, DS)
_k = np.zeros_like(RS)
for t0, t1, rad in CURVES:
    _k[(RS >= s_at(t0)) & (RS < s_at(t1))] = 1.0 / rad
for _ in range(2):
    _k = np.convolve(np.pad(_k, (20, 20), mode="edge"), np.ones(41) / 41, mode="valid")
RH = np.cumsum(_k * DS); RH -= np.interp(0, RS, RH)
RX = np.cumsum(np.cos(RH) * DS); RX -= np.interp(0, RS, RX)
RY = np.cumsum(np.sin(RH) * DS); RY -= np.interp(0, RS, RY)


def road(s, lat=0.0):
    h = float(np.interp(s, RS, RH))
    return Vector((float(np.interp(s, RS, RX)) - math.sin(h) * lat, float(np.interp(s, RS, RY)) + math.cos(h) * lat, 0.0)), h


def curv(s):
    return float(np.interp(s, RS, _k))


SILL_END = s_at(8.4)
S_TIN, S_TOUT = s_at(T_TUN_IN), s_at(T_TUN_OUT)
TUN_MID, TUN_L = (S_TIN + S_TOUT) / 2, S_TOUT - S_TIN
MOUND = (TUN_L / 2 + 2.0, 70.0, 15.0)
S_BRIDGE, S_FEND = s_at(T_BRIDGE), s_at(T_FOREST_END)


def mound_z(p):
    c, h = road(TUN_MID)
    d = Vector((p.x - c.x, p.y - c.y, 0))
    xl, yl = d.x * math.cos(h) + d.y * math.sin(h), -d.x * math.sin(h) + d.y * math.cos(h)
    q = 1 - (xl / MOUND[0]) ** 2 - (yl / MOUND[1]) ** 2
    return (MOUND[2] * math.sqrt(q) if q > 0 else 0.0), xl, yl


def toy_air(t):
    """Height, pitch, roll, yaw and drift of the toy from the lift until it is still again on the sill.

    Set down like a real die-cast car: it comes in nose low, the front wheels touch, the tail drops a moment later,
    it hops once more on its tyres, rocks and is still. Heights are at 50 times life size (0.15 = 3 mm)."""
    u = (t - T_LIFT) / (T_FLY_END - T_LIFT)
    if t < T_TOUCH:
        z = 11.5 * math.sin(math.pi * u) ** 1.15 * ease((t - T_LIFT) / 0.3)       # the hand picks it up, it does not jump
        pitch = -0.34 * math.sin(2 * math.pi * u) + TOUCH_PITCH * ramp(t, T_TOUCH - 0.35, T_TOUCH)
        roll = 0.26 * math.sin(2 * math.pi * u + 0.9) * math.sin(math.pi * u)
        return z, pitch, roll, 0.16 * math.sin(3 * math.pi * u), -2.2 * math.sin(math.pi * u)
    w = t - T_TOUCH
    if w < REAR_LAG:
        pitch, roll = TOUCH_PITCH * (1 - w / REAR_LAG), 0.0
    else:
        pitch = -0.03 * math.exp(-(w - REAR_LAG) / 0.07) * math.sin(2 * math.pi * (w - REAR_LAG) / 0.16)
        roll = 0.018 * math.exp(-(w - REAR_LAG) / 0.09) * math.sin(2 * math.pi * (w - REAR_LAG) / 0.13)
    z = 0.0
    for s0, ln, hh in HOPS:
        if s0 <= w < s0 + ln:
            x = (w - s0) / ln; z = 4 * hh * x * (1 - x)
    wb2, tk2 = C.SPECS[0]["WB"] / 2, C.SPECS[0]["tf"] / 2
    return z + wb2 * abs(math.sin(pitch)) + tk2 * abs(math.sin(roll)), pitch, roll, 0.0, 0.0


def car_state(t):
    s = s_at(t)
    lat = STOP_LAT * ramp(t, 49.6, T_STOP)
    p, h = road(s, lat)
    v = v_at(t)
    a = (v_at(t + 0.05) - v_at(t - 0.05)) / 0.1
    k = curv(s)
    z = roll = pitch = yaw = sway = 0.0
    if t < T_REL:
        if T_LIFT <= t <= T_TOUCH + 0.6:
            z, pitch, roll, yaw, sway = toy_air(t)
        hold = 1 - ramp(t, T_LIFT - 0.2, T_LIFT) + ramp(t, T_TOUCH + 0.25, T_TOUCH + 0.6)     # the hand's tremble, on the sill only
        yaw += 0.035 * n1(t * 1.6, 21) * hold; roll += 0.02 * n1(t * 2.1, 22) * hold; pitch += 0.012 * n1(t * 2.4, 23) * hold
    else:
        roll = max(-0.05, min(0.05, -0.0125 * v * v * k))
        pitch = max(-0.03, min(0.035, -0.004 * a))
        yaw = -0.16 * math.sin(math.pi * ramp(t, 49.6, T_STOP)) - 0.05 * ramp(t, 50.6, T_STOP)
    n = Vector((-math.sin(h), math.cos(h), 0))
    return dict(s=s, p=p, h=h, v=v, k=k, z=z, roll=roll, pitch=pitch, yaw=yaw, body=p + n * sway + Vector((0, 0, z)),
                rig=1 - ramp(t, T_REL, T_REL + 0.6))

# --------------------------------------------------------------------------------------------- car


def build_hand():
    skin = MATS["skin"][0]
    b = MB()
    b.box((3.0, 3.2, 1.0), (-1.0, 0, 0))
    for y in (-1.2, -0.4, 0.4, 1.2):
        b.box((2.6, 0.62, 0.70), (1.75, y, -0.30), rot=(0, 0.28, 0))
        b.box((1.2, 0.58, 0.62), (3.45, y, -1.05), rot=(0, 0.85, 0))
    b.box((2.0, 0.70, 0.70), (0.3, -2.0, -0.45), rot=(0, 0.3, -0.55))
    b.tube((-2.2, 0, 0.1), (-24, 9.0, 9.5), 1.25, 14)
    h = b.obj("hand", [skin], smooth=False)
    h.rotation_mode = "QUATERNION"
    return h

# ------------------------------------------------------------------------------------------ world


def strip(name, s0, s1, lat0, lat1, z, m, step=2.0):
    bm = bmesh.new(); prev = None
    for s in np.arange(s0, s1 + step, step):
        a, _ = road(s, lat0(s) if callable(lat0) else lat0)
        b, _ = road(s, lat1(s) if callable(lat1) else lat1)
        cur = (bm.verts.new((a.x, a.y, z)), bm.verts.new((b.x, b.y, z)))
        if prev:
            bm.faces.new((prev[0], prev[1], cur[1], cur[0]))
        prev = cur
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = bpy.data.objects.new(name, me); OBJ[name] = o
    return link(o)


def wall_lat(s):
    return WALL_NEAR + (WALL_FAR - WALL_NEAR) * ramp(s, S_END - 48, S_END - 26)


def build_world(cam_pts):
    ground = mat("ground", (0.36, 0.36, 0.35), 0.9, tex=((1, 1, 1), 0.08, 0.10))
    road_m = mat("road", (0.16, 0.16, 0.165), 0.75, tex=((1, 1, 1), 0.6, 0.06))
    line_m = mat("line", (0.55, 0.55, 0.53), 0.7)
    wood = mat("wood", (0.34, 0.32, 0.29), 0.7, tex=((0.03, 1.2, 1), 0.5, 0.10))
    frame_m = mat("frame", (0.66, 0.66, 0.64), 0.6)
    trunk_m = mat("trunk", (0.17, 0.165, 0.16), 0.9)
    leaf_m = mat("leaf", (0.27, 0.29, 0.27), 0.95)
    stone = mat("stone", (0.42, 0.42, 0.41), 0.9, tex=((1, 1, 1), 1.2, 0.12))
    gravel = mat("gravel", (0.45, 0.44, 0.42), 0.95, tex=((1, 1, 1), 3.0, 0.10))
    hill_m = mat("hill", (0.33, 0.34, 0.33), 0.95)

    cx, cy = float(RX.mean()), float(RY.mean())
    g = MB(); g.box((9000, 9000, 0.1), (cx, cy, -0.08)); g.obj("ground", [ground])
    strip("road", SILL_END - 1.0, S_END + 130, -3.2, 3.2, 0.012, road_m)
    strip("edgeL", SILL_END + 6, S_END + 130, 2.95, 3.07, 0.02, line_m)
    strip("edgeR", SILL_END + 6, S_END + 130, -3.07, -2.95, 0.02, line_m)
    strip("apron", S_END - 52, S_END + 34, lambda s: wall_lat(s) + 0.4, -3.2, 0.008, gravel)

    # the windowsill, 50 times life size: plank, bottom rail, mullions, top rail, curtain
    b = MB()
    b.mi = 0; b.box((SILL_END + 70, 13.5, 3.0), ((SILL_END - 70) / 2, -0.25, -1.5))
    for y in (-4.2, -1.3, 2.4):
        b.box((SILL_END + 70, 0.12, 0.05), ((SILL_END - 70) / 2, y, 0.0))
    b.mi = 1
    b.box((SILL_END + 70, 1.4, 2.4), ((SILL_END - 70) / 2, 7.0, 1.2))
    x = -52.0
    while x < SILL_END - 3:
        b.box((1.5, 1.6, 46), (x, 7.0, 23)); x += 14.0
    b.box((SILL_END + 70, 1.2, 1.2), ((SILL_END - 70) / 2, 7.0, 21))
    b.box((SILL_END + 70, 1.6, 2.4), ((SILL_END - 70) / 2, 7.0, 46))
    for i in range(12):
        b.box((2.4, 0.5, 44), (-66 + i * 2.6, 3.6 + 0.9 * math.sin(i * 1.9), 22), rot=(0, 0, 0.5 * math.sin(i * 2.3)))
    b.obj("sill", [wood, frame_m])

    # tunnel hill with a real hole, two stone portals
    c, h = road(TUN_MID)
    mb = MB(); mb.sphere(1.0, (0, 0, 0), 64, scale=MOUND)
    mound = mb.obj("mound", [hill_m], smooth=True); mound.location = (c.x, c.y, -0.3); mound.rotation_euler = (0, 0, h)
    pw = MB()
    for sx in (-1, 1):
        pw.box((1.4, 30, 9.0), (sx * (TUN_L / 2 + 0.2), 0, 4.5))
        pw.box((2.0, 31, 0.7), (sx * (TUN_L / 2 + 0.2), 0, 9.1))
    portals = pw.obj("portals", [stone]); portals.location = (c.x, c.y, 0); portals.rotation_euler = (0, 0, h)
    ct = MB(); ct.cyl(4.6, TUN_L + 60, (0, 0, 0.9), rot=(0, math.pi / 2, 0), seg=40)
    cutter = ct.obj("tuncut", []); cutter.location = (c.x, c.y, 0); cutter.rotation_euler = (0, 0, h)
    for target in (mound, portals):
        try:
            boolean_cut(target, cutter)
        except Exception as ex:
            print("tunnel cut skipped:", ex)
    cutter.hide_render = True; cutter.hide_viewport = True

    # stone bridge over the road
    c, h = road(S_BRIDGE)
    br = MB()
    br.box((7.6, 38, 1.0), (0, 0, 7.3))
    for sy in (-1, 1):
        br.box((7.4, 12.5, 6.9), (0, sy * 12.6, 3.45))
        br.box((0.5, 38, 1.0), (sy * 3.65, 0, 8.3))
    for i in range(13):
        a = math.pi * i / 12
        br.box((7.5, 1.75, 1.1), (0, math.cos(a) * 6.3, math.sin(a) * 6.3), rot=(a - math.pi / 2, 0, 0))
    bo = br.obj("bridge", [stone]); bo.location = (c.x, c.y, 0); bo.rotation_euler = (0, 0, h)

    # ridge wall and the lookout
    wb = MB(); rnd = random.Random(7)
    s = S_FEND + 6
    for ss in np.arange(S_END + 1.5, S_END + 8.6, 1.14):   # a short wall between the road and the lookout: the toy sits on it
        p, hh = road(float(ss), STOP_LAT + TOY_AT[1])
        wb.box((1.16, 0.62 + rnd.uniform(-0.04, 0.04), WALL_H + rnd.uniform(-0.05, 0.0)), (p.x, p.y, WALL_H / 2), rot=(0, 0, hh))
    while s < S_END + 34:
        p, hh = road(s, wall_lat(s))
        wb.box((2.25, 0.62 + rnd.uniform(-0.05, 0.05), WALL_H + rnd.uniform(-0.06, 0.05)), (p.x, p.y, WALL_H / 2),
               rot=(0, 0, hh + rnd.uniform(-0.03, 0.03)))
        s += 2.2
    wb.obj("wall", [stone])
    hb = MB(); rnd = random.Random(11)
    pe, he = road(S_END)
    for i in range(9):
        ang = he - math.pi / 2 + rnd.uniform(-0.9, 0.9)
        dist = rnd.uniform(700, 2600)
        hb.sphere(1.0, (pe.x + math.cos(ang) * dist, pe.y + math.sin(ang) * dist, -40), 20,
                  scale=(rnd.uniform(500, 1100), rnd.uniform(400, 900), rnd.uniform(110, 300)))
    hb.obj("hills", [hill_m], smooth=True)

    # roadside posts for speed
    pb = MB(); s = SILL_END + 20
    while s < S_END + 100:
        z, xl, yl = mound_z(road(s)[0])
        if z <= 0:
            for lat in (-3.9, 3.9):
                if lat < 0 and s_at(22.0) < s < s_at(26.6):       # none between the lens and the car while it changes
                    continue
                p, _ = road(s, lat); pb.box((0.12, 0.12, 0.9), (p.x, p.y, 0.45))
        s += 24.0
    pb.obj("posts", [frame_m])

    # forest
    road_xy = np.stack([RX[::4], RY[::4]], axis=1)
    cam_xy = np.array([[p.x, p.y, p.z] for p in cam_pts])
    rnd = random.Random(3)
    cand = []
    for _ in range(2600):
        s = rnd.uniform(SILL_END + 5, S_FEND + 260)
        lat = (6.6 + 62 * rnd.random() ** 1.7) * rnd.choice((-1, 1))
        cand.append((s, lat, rnd.uniform(0.30, 0.55), rnd.uniform(26, 34), rnd.uniform(3.4, 4.8)))
    s = s_at(17.0)
    while s < s_at(20.7):
        cand.append((s, rnd.uniform(7.7, 9.0), rnd.uniform(0.5, 0.75), 32, 4.0)); s += rnd.uniform(9.5, 13.5)
    s = s_at(45.4)
    while s < s_at(47.3):
        cand.append((s, rnd.uniform(7.4, 8.4), rnd.uniform(0.45, 0.6), 31, 3.8)); s += rnd.uniform(15, 21)
    tb = MB(); n = 0
    for s, lat, r, top, cr in cand:
        p, _ = road(s, lat)
        if s > S_FEND and lat < 45:
            continue
        if s_at(36.3) < s < s_at(41.2) and abs(lat) < 10.5:
            continue
        if abs(s - S_BRIDGE) < 9 and abs(lat) < 22:
            continue
        if float(np.min(np.hypot(road_xy[:, 0] - p.x, road_xy[:, 1] - p.y))) < 6.4:
            continue
        z0, xl, yl = mound_z(p)
        if z0 > 0 and abs(yl) < 14:
            continue
        dxy = np.hypot(cam_xy[:, 0] - p.x, cam_xy[:, 1] - p.y)
        if np.any((dxy < 2.3) & (cam_xy[:, 2] < z0 + top + 1)) or np.any((dxy < cr + 1.2) & (cam_xy[:, 2] > z0 + 10) & (cam_xy[:, 2] < z0 + top + 1)):
            continue
        tb.mi = 0; tb.cyl(r, top, (p.x, p.y, z0 + top / 2 - 0.5), seg=8, r2=r * 0.55)
        tb.mi = 1; tb.cyl(cr, top - 12, (p.x, p.y, z0 + 12 + (top - 12) / 2), seg=8, r2=0.25)
        n += 1
    # T2: one wide trunk close to the lens, exactly between camera and car at the moment of the change
    pc, _tg, _ln, st = cam_base(SWAP[1][0])
    dv = st["p"] - pc; dv.z = 0; dv.normalize(); pt = pc + dv * 2.7
    tb.mi = 0; tb.cyl(1.15, 34, (pt.x, pt.y, 16.5), seg=14, r2=0.9)
    tb.obj("forest", [trunk_m, leaf_m])
    print("trees:", n, flush=True)


def corner_ray(pr, pos, f, r, u, lens):
    """The ground point under the frame position (nx, ny) of a camera, and its right and forward directions on the ground."""
    d = f + r * (pr["nx"] * 18.0 / lens) + u * (pr["ny"] * 10.125 / lens)
    if d.z > -1e-3:
        return None
    c = pos + d * ((0.035 - pos.z) / d.z)
    rr = Vector((r.x, r.y, 0)).normalized(); fwd = Vector((-rr.y, rr.x, 0))
    return c, rr, fwd, (c - pos).dot(f), math.asin(min(1.0, -d.z / d.length))


def cam_axes(t):
    pos, tgt, lens, st = cam_base(t)
    f = (tgt - pos).normalized(); r = f.cross(Vector((0, 0, 1))).normalized()
    return pos, f, r, r.cross(f), lens


def build_years():
    font = bpy.data.fonts.load(FONT) if os.path.exists(FONT) else None
    for year, t0, t1, kind, pr in YEARS:
        name = f"year{year}"
        m = mat(name, (0.93, 0.95, 0.92), 0.6, emit=(0.93, 0.95, 0.92), estr=0.35, alpha=0.0)
        cu = bpy.data.curves.new(name, "FONT")
        cu.body = str(year); cu.align_x = "CENTER"; cu.align_y = "CENTER"
        if font:
            cu.font = font
        cu.materials.append(m)
        o = bpy.data.objects.new(name, cu); link(o); OBJ[name] = o
        try:
            o.visible_shadow = False
        except Exception:
            pass
        if kind == "flat":
            cu.size = pr["size"]; cu.extrude = pr["size"] * 0.03
            s0 = S_TOUT if pr["at"] == "tunnel" else S_BRIDGE if pr["at"] == "bridge" else s_at(pr["at"])
            p, h = road(s0 + pr["ds"], pr["lat"])
            a = h + math.radians(pr["top"])
            yd = Vector((math.cos(a), math.sin(a), 0))
            o.matrix_world = Matrix.Translation(p + Vector((0, 0, 0.06))) @ Matrix(((yd.y, yd.x, 0), (-yd.x, yd.y, 0), (0, 0, 1))).to_4x4()
        else:                                    # sized once, in the middle of its hold, so it does not breathe
            cu.size = 1.0
            bpy.context.view_layer.update()
            pos, f, r, u, lens = cam_axes((t0 + t1) / 2)
            c, r, fwd, zc, dep = corner_ray(pr, pos, f, r, u, lens)
            W = pr["ws"] * 2 * zc * 18.0 / lens
            D = min(pr["hs"] * 2 * zc * 10.125 / lens / max(math.sin(dep), 0.05), 2.4 * W)
            pr.update(sx=W / max(o.dimensions.x, 1e-3), sy=D / max(o.dimensions.y, 1e-3))
            o.parent = OBJ["cam"]; o.rotation_mode = "QUATERNION"      # it rides with the camera, so motion blur leaves it sharp
            print(f"YEAR {year}: {W:.2f} m wide, {D:.2f} m deep on the ground, {zc:.1f} m from the camera", flush=True)


def year_matrix(pr, pos, q, lens):
    """Where a "corner" year lies for the camera as it really is in this frame, shake and bank included."""
    g = corner_ray(pr, pos, q @ Vector((0, 0, -1)), q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0)), lens)
    if g is None:
        return None
    c, r, fwd = g[0], g[1], g[2]
    return Matrix.Translation(c) @ Matrix(((r.x, fwd.x, 0), (r.y, fwd.y, 0), (0, 0, 1))).to_4x4() @ Matrix.Diagonal((pr["sx"], pr["sy"], 1.0, 1.0))


def build_scene_basics():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("world"); w.use_nodes = True; sc.world = w
    OBJ["bg"] = w.node_tree.nodes.get("Background")
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 4.5; sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("sun", sun); link(so); OBJ["sun"] = so
    cd = bpy.data.cameras.new("cam"); cd.sensor_width = 36; cd.clip_start = 0.05; cd.clip_end = 12000
    cam = bpy.data.objects.new("cam", cd); link(cam); cam.rotation_mode = "QUATERNION"; OBJ["cam"] = cam; sc.camera = cam
    mat("skin", (0.74, 0.68, 0.64), 0.7)

# ------------------------------------------------------------------------------------------ camera


_ck = np.array(CK, float)
_cf = [pchip(_ck[:, 0], _ck[:, i]) for i in range(1, 8)]


def cam_base(t):
    az, d, h, lens, tf, tl, tu = (f(t) for f in _cf)
    st = car_state(t)
    g, hd = road(st["s"], STOP_LAT * ramp(t, 49.6, T_STOP))
    a = hd + math.radians(az)
    pos = g + Vector((math.cos(a) * d, math.sin(a) * d, max(0.3, h)))
    tgt = st["body"] + Vector((math.cos(hd) * tf - math.sin(hd) * tl, math.sin(hd) * tf + math.cos(hd) * tl, tu))
    return pos, tgt, lens, st


def shake(t):
    """Handheld at toy scale on the sill, a stabilised chase camera on the road, almost still at the end."""
    k_sill = 1 - ramp(t, 6.0, 8.6)
    k_end = ramp(t, 52.4, 54.4)
    pa = 0.45 * k_sill + 0.035 * (1 - k_sill) * (1 - k_end) + 0.004 * k_end
    ra = 0.52 * k_sill + 0.20 * (1 - k_sill) * (1 - k_end) + 0.05 * k_end
    hi = 0.10 * k_sill + 0.05 * (1 - k_sill) * (1 - k_end)
    p = Vector((n1(t * 0.9, 1), n1(t * 1.1, 2), n1(t * 0.8, 3))) * pa + Vector((n1(t * 5.5, 4), n1(t * 5.1, 5), 0)) * pa * 0.12
    r = (Vector((n1(t * 1.0, 6), n1(t * 0.9, 7), n1(t * 0.7, 8))) * math.radians(ra)
         + Vector((n1(t * 6.5, 9), n1(t * 6.1, 10), 0)) * math.radians(hi))
    return p, r


def tod(t):
    """Light of the one day the film takes: morning mist, noon, a long golden afternoon, and it ends at sunset with the
    sun still on the horizon. It never goes to dusk or night (director's note: "the night is not a great visual"):
    the paint keeps its colour, the picture stays readable on a phone, and the film ends warm."""
    T = [0, 7, 9, 20, 30, 38, 43, 46, 50, DUR]
    el = np.interp(t, T, [28, 28, 34, 30, 20, 14, 9, 7, 5, 4])
    en = np.interp(t, T, [4.6, 4.6, 4.2, 4.2, 4.3, 4.0, 3.6, 3.3, 3.0, 2.9])
    sc = [np.interp(t, T, c) for c in ([1, 1, 1, 1, 1, 1, 1, 1, 1, 1], [.93, .93, .92, .88, .80, .72, .66, .62, .60, .60],
                                       [.82, .82, .80, .72, .55, .42, .34, .30, .28, .28])]
    wc = [np.interp(t, T, c) for c in ([.80, .80, .78, .76, .78, .80, .82, .84, .84, .84], [.77, .77, .76, .70, .66, .64, .62, .62, .61, .61],
                                       [.72, .72, .72, .62, .52, .48, .46, .46, .46, .46])]
    ws = np.interp(t, T, [0.95, 0.95, 0.85, 0.8, 0.75, 0.72, 0.70, 0.68, 0.66, 0.66])
    return el, en, sc, wc, ws

# -------------------------------------------------------------------------------------------- bake


def bank_angles():
    """Roll of the camera into its own turns, like a chase drone: from the curve of its path, small and smoothed."""
    P = [cam_base(max(0.0, (f - 1) / FPS))[0] for f in range(0, NF + 1)]
    n = len(P)
    psi = np.zeros(n); spd = np.zeros(n)
    for i in range(n):
        a, b = P[max(0, i - 3)], P[min(n - 1, i + 3)]
        d = b - a
        psi[i] = math.atan2(d.y, d.x); spd[i] = math.hypot(d.x, d.y) / ((min(n - 1, i + 3) - max(0, i - 3)) / FPS)
    psi = np.unwrap(psi)
    om = np.gradient(psi) * FPS
    om = np.convolve(np.pad(om, (9, 9), mode="edge"), np.ones(19) / 19, mode="valid")
    roll = 0.32 * np.arctan(spd * om / 9.81)
    roll = np.clip(roll, -0.19, 0.19)
    roll = np.convolve(np.pad(roll, (7, 7), mode="edge"), np.ones(15) / 15, mode="valid")
    t = np.maximum(0.0, (np.arange(n) - 1) / FPS)
    env = np.array([ramp(x, 7.6, 9.2) * (1 - ramp(x, 51.0, 53.0)) for x in t])
    return roll * env


def fade_of(k, t):
    """How much of generation k shows at time t: 1 inside its own stretch, blended or switched at each end."""
    a = 1.0
    if k > 0:
        tm, dh = SWAP[k - 1]; a *= float(t >= tm - 1e-6) if dh == 0 else ramp(t, tm - dh, tm)
    if k < len(SWAP):
        tm, dh = SWAP[k]; a *= float(t < tm - 1e-6) if dh == 0 else 1 - ramp(t, tm, tm + dh)
    return a


def window(k):
    a = SWAP[k - 1][0] - SWAP[k - 1][1] - 0.13 if k > 0 else -1.0
    b = SWAP[k][0] + SWAP[k][1] + 0.13 if k < len(SWAP) else DUR + 1
    return a, b


def bake():
    cam, camd, hand = OBJ["cam"], OBJ["cam"].data, OBJ["hand"]
    ROLL = bank_angles()
    _, h_end = road(S_END)
    az0, az1 = math.radians(95), h_end - math.radians(78)
    tgt_f, prevq, prevhq, rel = None, None, None, None
    bg = OBJ["bg"]
    rim = dict(FL=0.0, FR=0.0, RL=0.0, RR=0.0)            # speed of each tyre's tread, m/s
    ang = [dict(FL=0.0, FR=0.0, RL=0.0, RR=0.0) for _ in CARS]
    WIN = [window(k) for k in range(len(CARS))]
    yprev = {}
    if CARS[3].spoiler:
        CARS[3].spoiler.rotation_euler = (0, 0.33, 0)
    for f in range(0, NF + 1):
        t = max(0.0, (f - 1) / FPS)
        pos, tgt, lens, st = cam_base(t)
        pos0 = pos.copy()
        # wheels: driven by the ground while they touch it; in the child's hand they spin on and slow down on their own
        for w in rim:
            down = not (T_LIFT < t < T_TOUCH + (0.0 if w[0] == "F" else REAR_LAG))
            rim[w] = rim[w] + (st["v"] - rim[w]) * (1 - math.exp(-(1 / FPS) / 0.03)) if down else rim[w] * math.exp(-(1 / FPS) / 0.9)
        steer = math.atan(2.3 * st["k"]) if t > T_REL else 0.0
        rig = st["rig"]                                    # 1 = the toy: wheels fixed to the body. 0 = the car: wheels on the road
        Rb = Euler((st["roll"], st["pitch"], 0)).to_matrix()
        for k, car in enumerate(CARS):
            inside = WIN[k][0] <= t <= WIN[k][1]
            shown = inside
            if MORPHS and ((k == MORPH["a"] and f >= MF0) or (k == MORPH["b"] and f <= MF1)):
                shown = False                               # the frames of the change belong to the cars in between
            fd = 1.0 if (MORPHS and k in (MORPH["a"], MORPH["b"])) else fade_of(k, t)
            C.set_group(car.fade, fd if shown else 0.0, f)
            car.park.location = (0, 0, 0.0 if shown else -900.0); car.park.keyframe_insert("location", frame=f)
            if not inside:                                  # (the two cars stay keyed through the change, out of sight:
                continue                                    # a car whose keys stop on its last frame smears in the blur)
            car.root.location = st["body"] - Vector((0, 0, st["z"])); car.root.rotation_euler = (0, 0, st["h"] + st["yaw"])
            car.body.location = (0, 0, st["z"]); car.body.rotation_euler = (st["roll"], st["pitch"], 0)
            for o in (car.root, car.body):
                o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
            for name, w in car.wheels.items():
                ang[k][name] += rim[name] / w["R"] / FPS
                p = w["pos"]
                w["steer"].location = p.lerp(Rb @ p + Vector((0, 0, st["z"])), rig) if rig > 0 else p
                w["steer"].rotation_euler = (st["roll"] * rig, st["pitch"] * rig, steer if w["front"] else 0.0)
                w["steer"].keyframe_insert("location", frame=f); w["steer"].keyframe_insert("rotation_euler", frame=f)
                w["spin"].rotation_euler = (0, w["sign"] * ang[k][name], 0); w["spin"].keyframe_insert("rotation_euler", frame=f)
        for m in MORPHS:                                    # each car in between is keyed on its own frames and three either
            if f < m.fa - 3 or f > m.fb + 3:                # side, so that inside its frames it moves exactly as the others do
                continue                                    # (with fewer keys the curve eases at its ends and the blur doubles)
            m.root.location = st["body"] - Vector((0, 0, st["z"])); m.root.rotation_euler = (0, 0, st["h"] + st["yaw"])
            m.body.location = (0, 0, st["z"]); m.body.rotation_euler = (st["roll"], st["pitch"], 0)
            for o in (m.root, m.body):
                o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
            for name, w in m.wheels.items():
                m.ang[name] = m.ang.get(name, ang[MORPH["a"]][name] + (f - MF0) * rim[name] / w["R"] / FPS) + rim[name] / w["R"] / FPS
                w["steer"].location = w["pos"]; w["steer"].rotation_euler = (0, 0, steer if w["front"] else 0.0)
                w["steer"].keyframe_insert("location", frame=f); w["steer"].keyframe_insert("rotation_euler", frame=f)
                w["spin"].rotation_euler = (0, w["sign"] * m.ang[name], 0); w["spin"].keyframe_insert("rotation_euler", frame=f)
        if CARS[2].spoiler and WIN[2][0] <= t <= WIN[2][1]:  # the 964's spoiler lifts on the road
            CARS[2].spoiler.rotation_euler = (0, 0.33 * ramp(t, 20.3, 21.0), 0); CARS[2].spoiler.keyframe_insert("rotation_euler", frame=f)
        # the 991 keeps its own two tail lights to the end; the 992's light bar comes up as the camera slides off its tail
        C.set_group("g6_joinlim", 0.55, f)
        C.set_group("em_head", 6.0 * ramp(t, 41.0, 42.4), f)
        C.set_group("em_tail", 3.0 * ramp(t, 40.5, 42.0) + 9.0 * ramp(t, SWAP[6][0] + 0.15, SWAP[6][0] + 0.9), f)
        # the child's hand: on the roof until it lets go, then it lifts away
        mb = (Matrix.Translation(st["body"]) @ Euler((0, 0, st["h"] + st["yaw"])).to_matrix().to_4x4()
              @ Euler((st["roll"], st["pitch"], 0)).to_matrix().to_4x4())
        press = 0.08 * n1(t * 2.2, 31)
        mh = mb @ Matrix.Translation((-4.45, 0.3, 4.02 + press)) @ Euler((0, 0.30, 0)).to_matrix().to_4x4()
        if t <= T_REL:
            rel = (mh.copy(), st["h"], st["v"])
        else:
            m0, h0, v0 = rel
            u = t - T_REL
            fwd = Vector((math.cos(h0), math.sin(h0), 0))
            p = m0.to_translation() + fwd * (v0 * 0.22 * (1 - math.exp(-u / 0.22))) + Vector((0, 0, 11.0 * ease(u / 1.0))) - fwd * (16.0 * ease((u - 0.2) / 1.2))
            mh = Matrix.Translation(p) @ m0.to_quaternion().to_matrix().to_4x4() @ Euler((0, -0.55 * ease(u / 0.8), 0)).to_matrix().to_4x4()
        hq = mh.to_quaternion()
        if prevhq is not None and hq.dot(prevhq) < 0:
            hq.negate()
        prevhq = hq.copy()
        hand.location = mh.to_translation(); hand.rotation_quaternion = hq
        hs = 1.0 - ramp(t, T_REL + 1.5, T_REL + 2.0)
        hand.scale = (hs, hs, hs)
        for kk in ("location", "rotation_quaternion", "scale"):
            hand.keyframe_insert(kk, frame=f)
        # camera
        tau = 0.10 * (1 - ramp(t, 6.0, 8.5)) + 0.03
        tgt_f = tgt.copy() if tgt_f is None else tgt_f + (tgt - tgt_f) * (1 - math.exp(-(1 / FPS) / tau))
        q = (tgt_f - pos).to_track_quat("-Z", "Y")
        dp, dr = shake(t)
        pos = pos + q @ dp
        pos.z = max(0.28, pos.z)
        q = q @ Euler((dr.x, dr.y, dr.z + float(ROLL[f]))).to_quaternion()
        if prevq is not None and q.dot(prevq) < 0:
            q.negate()
        prevq = q.copy()
        cam.location = pos; cam.rotation_quaternion = q; camd.lens = lens
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_quaternion", frame=f); camd.keyframe_insert("lens", frame=f)
        # the years (edit preview only): each fades in on the road, holds, fades away
        for year, y0, y1, kind, pr in YEARS:
            o = OBJ[f"year{year}"]
            al = 0.92 * ramp(t, y0, y0 + 0.45) * (1 - ramp(t, y1 - 0.6, y1))
            pa = MATS[f"year{year}"][1].inputs["Alpha"]; pa.default_value = al; pa.keyframe_insert("default_value", frame=f)
            if kind == "corner" and y0 - 0.3 <= t <= y1 + 0.3:
                m = year_matrix(pr, pos, q, lens)
                if m is not None:
                    lc, rq, sc_ = ((Matrix.Translation(pos) @ q.to_matrix().to_4x4()).inverted() @ m).decompose()
                    if year in yprev and rq.dot(yprev[year]) < 0:
                        rq.negate()
                    yprev[year] = rq.copy()
                    o.location, o.rotation_quaternion, o.scale = lc, rq, sc_
                    for kk in ("location", "rotation_quaternion", "scale"):
                        o.keyframe_insert(kk, frame=f)
        # light of the day
        el, en, scol, wcol, ws = tod(t)
        az = az0 + (az1 - az0) * ramp(t, 9.0, 46.0)
        e = math.radians(max(el, 1.5))
        d = Vector((-math.cos(az) * math.cos(e), -math.sin(az) * math.cos(e), -math.sin(e)))
        sun = OBJ["sun"]; sun.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sun.data.energy = en; sun.data.color = scol
        sun.keyframe_insert("rotation_euler", frame=f); sun.data.keyframe_insert("energy", frame=f); sun.data.keyframe_insert("color", frame=f)
        bg.inputs[0].default_value = (wcol[0], wcol[1], wcol[2], 1); bg.inputs[1].default_value = ws
        bg.inputs[0].keyframe_insert("default_value", frame=f); bg.inputs[1].keyframe_insert("default_value", frame=f)
    if MORPHS:
        def step(o, fr, z0, z1):        # a change of place between two frames, never during one: no smear in the motion blur
            o.location = (0, 0, z0); o.keyframe_insert("location", frame=fr - 0.01)
            o.location = (0, 0, z1); o.keyframe_insert("location", frame=fr)
        step(CARS[MORPH["a"]].park, MF0 - 0.5, 0.0, -900.0)
        step(CARS[MORPH["b"]].park, MF1 + 0.5, -900.0, 0.0)
        for m in MORPHS:
            m.park.location = (0, 0, -900.0); m.park.keyframe_insert("location", frame=0)
            step(m.park, m.fa - 0.5, -900.0, 0.0); step(m.park, m.fb + 0.5, 0.0, -900.0)
            m.park.location = (0, 0, -900.0); m.park.keyframe_insert("location", frame=NF + 1)
    bpy.context.scene.frame_set(1)


def place_toy():
    """The first car again at 1:50 on the lookout wall, front three-quarter toward the last camera position."""
    st = car_state(DUR)
    hd = st["h"]
    off = Vector((math.cos(hd) * TOY_AT[0] - math.sin(hd) * TOY_AT[1], math.sin(hd) * TOY_AT[0] + math.cos(hd) * TOY_AT[1], 0))
    r = OBJ["toycar"].root
    r.location = st["p"] + off + Vector((0, 0, WALL_H + 0.002))
    r.rotation_euler = (0, 0, hd + math.radians(22))
    r.scale = (1 / TOY, 1 / TOY, 1 / TOY)


def setup_render(w=1280, h=720, samples=16):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng; break
        except Exception:
            continue
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 90
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    ev = sc.eevee
    for k, v in (("taa_render_samples", samples), ("motion_blur_steps", 3), ("use_shadows", True), ("use_raytracing", False), ("use_gtao", True)):
        if hasattr(ev, k):
            try: setattr(ev, k, v)
            except Exception: pass
    try:
        sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.render.use_overwrite = False


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--export" in argv:                      # camera and car motion per frame, for the sound design
        rows = []
        for f in range(1, NF + 1):
            t = (f - 1) / FPS
            pos, tgt, lens, st = cam_base(t)
            rows.append(dict(t=round(t, 4), cam=[round(v, 3) for v in pos], car=[round(v, 3) for v in st["body"]],
                             h=round(st["h"], 4), v=round(st["v"], 3), k=round(st["k"], 5), lens=round(lens, 1)))
        json.dump(dict(fps=FPS, tunnel_s=[T_TUN_IN, T_TUN_OUT], bridge_s=T_BRIDGE, release_s=T_REL, stop_s=T_STOP,
                       lift_s=T_LIFT, touch_s=T_TOUCH, rear_touch_s=T_TOUCH + REAR_LAG,
                       hops_s=[round(T_TOUCH + a + b, 3) for a, b, _h in HOPS],
                       generations=[dict(year=g[0], from_s=g[1]) for g in GENS],
                       years=[dict(year=y, from_s=a, to_s=b) for y, a, b, _k, _p in YEARS], frames=rows),
                  open(os.path.join(HERE, "motion.json"), "w"))
        print("EXPORT", len(rows), flush=True)
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_scene_basics()
    C.value_group("em_head", 0.0); C.value_group("em_tail", 0.0)
    for k in range(8):
        car = C.build(k, f"g{k}_", f"fade{k}")
        car.park = C.empty(f"g{k}_park"); car.root.parent = car.park
        CARS.append(car)
    want = None                                             # stills: only the cars in between that those frames need
    if "--stills" in argv:
        want = {int(round(float(x) * FPS)) + 1 for x in argv[argv.index("--stills") + 1].split(",")}
    C.value_group("fadem", 1.0)
    Mm = None
    groups = []                                             # frames in a row with the same state share one car
    for f in range(MF0, MF1 + 1):
        w = tuple(round(morph_w((f - 1) / FPS)[k], 4) for k in MGROUPS)
        if groups and groups[-1][2] == w:
            groups[-1][1] = f
        else:
            groups.append([f, f, w])
    for fa, fb, w in groups:
        if "--nomorph" in argv or (want is not None and not any(fa <= x <= fb for x in want)):
            continue
        wd = dict(zip(MGROUPS, w))
        sp = C.spec_from(C.mix_spec(MORPH["a"], MORPH["b"], wd), MORPH["a"])
        Mm = Mm or C.materials("m3_", "fadem", sp)
        car = C.build(MORPH["a"], f"m3_{fa}_", "fadem", sp=sp, M=Mm)
        car.park = C.empty(f"m3_{fa}_park"); car.root.parent = car.park; car.fa, car.fb = fa, fb; car.ang = {}
        if car.spoiler:                                     # the lid folds flat and rises again as the tail changes
            car.spoiler.rotation_euler = (0, 0.33 * (1 - math.sin(math.pi * wd["rear"])), 0)
        MORPHS.append(car)
    print("cars in between:", len(MORPHS), "frames", MF0, "to", MF1, flush=True)
    OBJ["toycar"] = C.build(0, "toy_", "fadetoy", glow=False)
    build_hand(); build_years()
    cam_pts = [cam_base(i / 12.0)[0] for i in range(int(DUR * 12) + 1)]
    build_world(cam_pts)
    place_toy()
    bake()
    clips = [dict(clip=i, start_s=i * 5.0, end_s=i * 5.0 + 5.0) for i in range(11)] + [dict(clip=11, start_s=52.5, end_s=57.5)]
    json.dump(dict(fps=FPS, duration_s=DUR, toy_scale=TOY,
                   generations=[dict(year=g[0], from_s=g[1], model=C.SPECS[i]["name"]) for i, g in enumerate(GENS)],
                   transitions=[dict(name=n, start_s=a, end_s=b) for n, a, b in TRANS],
                   swaps=[dict(at_s=a, blend_s=2 * b) for a, b in SWAP], clips=clips,
                   years=[dict(year=y, from_s=a, to_s=b) for y, a, b, _k, _p in YEARS], road_length_m=round(S_END, 1),
                   tunnel_s=[T_TUN_IN, T_TUN_OUT], bridge_s=T_BRIDGE, stop_s=T_STOP),
              open(os.path.join(HERE, "take.json"), "w"), indent=1)
    sc = bpy.context.scene
    yobjs = [OBJ[f"year{y[0]}"] for y in YEARS]
    if "--stills" in argv:
        setup_render(960, 540, 12)
        if "--noyears" in argv:
            for o in yobjs:
                o.hide_render = True
        os.makedirs(os.path.join(HERE, "stills"), exist_ok=True)
        for tt in [float(x) for x in argv[argv.index("--stills") + 1].split(",")]:
            sc.frame_set(int(round(tt * FPS)) + 1)
            sc.render.filepath = os.path.join(HERE, "stills", f"t_{tt:05.2f}.jpg"); sc.render.use_overwrite = True
            bpy.ops.render.render(write_still=True)
            print("STILL", tt, flush=True)
    if "--blend" in argv:
        setup_render()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "previz911.blend"), copy=True)
    if "--render" in argv:                      # clean frames, no years: these are what the video model gets
        setup_render()
        for o in yobjs:
            o.hide_render = True
        d = os.path.join(HERE, "frames"); os.makedirs(d, exist_ok=True)
        sc.render.filepath = os.path.join(d, "f_"); sc.render.use_overwrite = False
        bpy.ops.render.render(animation=True)
        print("DONE clean", flush=True)
    if "--years" in argv:                       # the same frames with the years on the road, only where one shows
        setup_render()
        for o in yobjs:
            o.hide_render = False
        d = os.path.join(HERE, "frames_years"); os.makedirs(d, exist_ok=True)
        sc.render.use_overwrite = True
        for _y, a, b, _k, _p in YEARS:
            for f in range(int(a * FPS), int(b * FPS) + 3):
                fp = os.path.join(d, f"f_{f:04d}.jpg")
                if os.path.exists(fp):
                    continue
                sc.frame_set(f); sc.render.filepath = fp
                bpy.ops.render.render(write_still=True)
        print("DONE years", flush=True)


if __name__ == "__main__":
    main()
