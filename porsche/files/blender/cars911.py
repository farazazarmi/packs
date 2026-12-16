"""Eight 911 generations as eight separate models for the previz (used by previz911.py and lineup.py).

Every car is built from its own published figures: length, width, height, wheelbase, track and tyre sizes.
The body is a smoothed cage (lower body + cabin), the windows are real openings with a simple interior behind
tinted glass, and each generation has its own lamps, bumpers, mirrors, wheels, tail lights and trim.
Features are placed by eye against the reference sheets in ../02-references/generations: this is a previz model,
dimension-correct and recognisable, not a CAD model. Lettering and the crest are plain placeholders, never drawn.

Car frame: origin on the ground under the middle of the wheelbase, +X forward, +Y left, +Z up, metres.
"""
import bpy, bmesh, math
from types import SimpleNamespace as NS
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

PAINT = (0.205, 0.252, 0.212)        # pale sage-green metallic, upper quartile of the paint in the user's photo
_GROUPS = {}


def value_group(name, val=1.0):
    """A node group that only gives out one number: animate it once and every material that uses it follows."""
    if name in _GROUPS:
        return _GROUPS[name]
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    o = g.nodes.new("NodeGroupOutput"); v = g.nodes.new("ShaderNodeValue"); v.name = "v"
    v.outputs[0].default_value = val
    g.interface.new_socket("a", in_out="OUTPUT", socket_type="NodeSocketFloat")
    g.links.new(v.outputs[0], o.inputs[0])
    _GROUPS[name] = g
    return g


def set_group(name, val, frame=None):
    v = _GROUPS[name].nodes["v"].outputs[0]
    v.default_value = val
    if frame is not None:
        v.keyframe_insert("default_value", frame=frame)


def mk(name, col, rough=0.5, metal=0.0, coat=0.0, alpha=1.0, emit=None, emg=None, ems=1.0, fade=None, inside=None, join=None,
       blend=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def S(k, v):
        if k in p.inputs:
            p.inputs[k].default_value = v
    S("Base Color", (col[0], col[1], col[2], 1)); S("Roughness", rough); S("Metallic", metal)
    if coat:
        S("Coat Weight", coat); S("Coat Roughness", 0.06)
    if inside is not None:
        geo = nt.nodes.new("ShaderNodeNewGeometry"); mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
        mx.inputs[6].default_value = (col[0], col[1], col[2], 1); mx.inputs[7].default_value = (inside[0], inside[1], inside[2], 1)
        nt.links.new(geo.outputs["Backfacing"], mx.inputs[0]); nt.links.new(mx.outputs[2], p.inputs["Base Color"])
    if emit is not None:
        S("Emission Color", (emit[0], emit[1], emit[2], 1))
        if emg:
            gn = nt.nodes.new("ShaderNodeGroup"); gn.node_tree = value_group(emg, 0.0)
            ml = nt.nodes.new("ShaderNodeMath"); ml.operation = "MULTIPLY"; ml.inputs[1].default_value = ems
            nt.links.new(gn.outputs[0], ml.inputs[0]); nt.links.new(ml.outputs[0], p.inputs["Emission Strength"])
        else:
            S("Emission Strength", ems)
    a_out = None
    if fade:
        gn = nt.nodes.new("ShaderNodeGroup"); gn.node_tree = value_group(fade, 1.0)
        a_out = gn.outputs[0]
        if alpha < 1.0:
            ml = nt.nodes.new("ShaderNodeMath"); ml.operation = "MULTIPLY"; ml.inputs[1].default_value = alpha
            nt.links.new(a_out, ml.inputs[0]); a_out = ml.outputs[0]
    if join:                                   # shown only where |y| in the car is beyond a moving limit
        tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ")
        ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
        gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"
        gj = nt.nodes.new("ShaderNodeGroup"); gj.node_tree = value_group(join, 9.0)
        nt.links.new(tc.outputs["Object"], sx.inputs[0]); nt.links.new(sx.outputs["Y"], ab.inputs[0])
        nt.links.new(ab.outputs[0], gt.inputs[0]); nt.links.new(gj.outputs[0], gt.inputs[1])
        if a_out is None:
            a_out = gt.outputs[0]
        else:
            ml = nt.nodes.new("ShaderNodeMath"); ml.operation = "MULTIPLY"
            nt.links.new(a_out, ml.inputs[0]); nt.links.new(gt.outputs[0], ml.inputs[1]); a_out = ml.outputs[0]
    if a_out is not None:
        nt.links.new(a_out, p.inputs["Alpha"])
    elif alpha < 1.0:
        S("Alpha", alpha)
    props = (("surface_render_method", "BLENDED"), ("use_backface_culling", True), ("use_transparency_overlap", False)) if blend \
        else (("surface_render_method", "DITHERED"), ("use_transparent_shadow", True))
    for k, v in props:
        try:
            setattr(m, k, v)
        except Exception:
            pass
    return m


def materials(tag, fade, sp, glow=True):
    f = dict(fade=fade)
    eh, et = ("em_head", "em_tail") if glow else (None, None)
    es = 1.0 if glow else 0.0
    chrome = sp.trim == "chrome"
    return dict(
        paint=mk(tag + "paint", PAINT, 0.30, 0.55, 1.0, inside=(0.03, 0.03, 0.03), **f),
        glass=mk(tag + "glass", (0.01, 0.016, 0.016), 0.03, 0.0, alpha=0.50, blend=True, **f),
        black=mk(tag + "black", (0.012, 0.012, 0.013), 0.55, **f),
        trim=mk(tag + "trim", (0.80, 0.80, 0.82) if chrome else (0.012, 0.012, 0.013), 0.12 if chrome else 0.45, 1.0 if chrome else 0.0, **f),
        chrome=mk(tag + "chrome", (0.82, 0.82, 0.84), 0.10, 1.0, **f),
        tyre=mk(tag + "tyre", (0.014, 0.014, 0.015), 0.88, **f),
        rim=mk(tag + "rim", sp.wheel.get("col", (0.62, 0.63, 0.65)), 0.25, 0.9, **f),
        rimdark=mk(tag + "rimdark", (0.02, 0.02, 0.022), 0.5, 0.3, **f),
        head=mk(tag + "head", (0.80, 0.83, 0.85), 0.06, 0.3, emit=(1.0, 0.96, 0.88), emg=eh, ems=es, **f),
        tail=mk(tag + "tail", (0.32, 0.012, 0.012), 0.25, emit=(1.0, 0.04, 0.02), emg=et, ems=es, **f),
        join=mk(tag + "join", (0.32, 0.012, 0.012), 0.25, emit=(1.0, 0.04, 0.02), emg=et, ems=1.2 * es, join=tag + "joinlim", **f),
        red=mk(tag + "red", (0.20, 0.012, 0.012), 0.3, **f),
        amber=mk(tag + "amber", (0.85, 0.30, 0.02), 0.25, **f),
        white=mk(tag + "white", (0.82, 0.82, 0.80), 0.2, **f),
        gold=mk(tag + "gold", (0.80, 0.58, 0.20), 0.3, 1.0, **f),
        inter=mk(tag + "inter", sp.inter, 0.7, **f),
        disc=mk(tag + "disc", (0.35, 0.35, 0.36), 0.35, 1.0, **f),
        cal=mk(tag + "cal", sp.caliper, 0.4, **f),
    )


ORDER = ["paint", "glass", "black", "trim", "chrome", "tyre", "rim", "rimdark", "head", "tail", "join", "red", "amber",
         "white", "gold", "inter", "disc", "cal"]


class MB:
    """Collects simple solids into one mesh. Materials are picked by name with use()."""

    def __init__(s):
        s.bm = bmesh.new(); s.mi = 0

    def use(s, key):
        s.mi = ORDER.index(key); return s

    def _tag(s, verts):
        for v in verts:
            for f in v.link_faces:
                f.material_index = s.mi; f.smooth = True

    def _face(s, vs):
        f = s.bm.faces.new(vs); f.material_index = s.mi; f.smooth = True
        return f

    def box(s, size, loc, rot=(0, 0, 0)):
        s._tag(bmesh.ops.create_cube(s.bm, size=1.0, matrix=Matrix.LocRotScale(Vector(loc), Euler(rot), Vector(size)))["verts"])

    def cyl(s, r, depth, loc, rot=(0, 0, 0), seg=24, r2=None, caps=True):
        s._tag(bmesh.ops.create_cone(s.bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                                     depth=depth, matrix=Matrix.LocRotScale(Vector(loc), Euler(rot), None))["verts"])

    def tube(s, p1, p2, r, seg=6, caps=True):
        p1, p2 = Vector(p1), Vector(p2)
        d = p2 - p1
        if d.length < 1e-6:
            return
        s._tag(bmesh.ops.create_cone(s.bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=d.length,
                                     matrix=Matrix.LocRotScale((p1 + p2) / 2, d.to_track_quat("Z", "Y"), None))["verts"])

    def sphere(s, r, loc, seg=16, scale=(1, 1, 1), quat=None):
        s._tag(bmesh.ops.create_uvsphere(s.bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r,
                                         matrix=Matrix.LocRotScale(Vector(loc), quat, Vector(scale)))["verts"])

    def lathe(s, prof, seg=40, loc=(0, 0, 0)):
        """Revolve a profile of (radius, y) points about the Y axis."""
        rings = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            rings.append([s.bm.verts.new((loc[0] + r * math.cos(a), loc[1] + y, loc[2] + r * math.sin(a))) for r, y in prof])
        for k in range(seg):
            A, B = rings[k], rings[(k + 1) % seg]
            for i in range(len(prof) - 1):
                s._face((A[i], A[i + 1], B[i + 1], B[i]))

    def wedge(s, r0, r1, w0, w1, y0, y1, ang):
        """A spoke: from radius r0 to r1, width w0 to w1, between the planes y0 and y1, turned by ang about Y."""
        c, sn = math.cos(ang), math.sin(ang)
        vs = []
        for y in (y0, y1):
            for r, w in ((r0, w0), (r1, w1)):
                for sg in (-1, 1):
                    x, z = sg * w / 2, r
                    vs.append(s.bm.verts.new((x * c + z * sn, y, -x * sn + z * c)))
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6)):
            s._face([vs[i] for i in q])

    def sweep(s, path, sect, caps=True):
        """Run a closed section (outward, up) along a path that goes clockwise seen from above."""
        n = len(path); rings = []
        if n < 2:
            return
        for i, p in enumerate(path):
            t = Vector(path[min(i + 1, n - 1)]) - Vector(path[max(i - 1, 0)]); t.z = 0
            if t.length < 1e-6:
                t = Vector((1, 0, 0))
            t.normalize(); o = Vector((-t.y, t.x, 0))
            rings.append([s.bm.verts.new(Vector(p) + o * u + Vector((0, 0, v))) for u, v in sect])
        m = len(sect)
        for i in range(n - 1):
            for j in range(m):
                s._face((rings[i][j], rings[i][(j + 1) % m], rings[i + 1][(j + 1) % m], rings[i + 1][j]))
        if caps:
            s._face(rings[0][::-1]); s._face(rings[-1])

    def ring(s, c, nrm, R, r, seg=20):
        c, nrm = Vector(c), Vector(nrm).normalized()
        q = nrm.to_track_quat("Z", "Y")
        pts = [c + q @ Vector((math.cos(2 * math.pi * k / seg) * R, math.sin(2 * math.pi * k / seg) * R, 0)) for k in range(seg)]
        for k in range(seg):
            s.tube(pts[k], pts[(k + 1) % seg], r, 5, caps=False)

    def obj(s, name, M, parent=None, recalc=True):
        if recalc:
            bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces[:])
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free()
        for k in ORDER:
            me.materials.append(M[k])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        if parent is not None:
            o.parent = parent
        return o


def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); o.location = loc
    bpy.context.scene.collection.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def bake_mods(o):
    """Replace the object's mesh with the result of its modifiers."""
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data; o.modifiers.clear(); o.data = me
    bpy.data.meshes.remove(old)


def bvh_of(o):
    me = o.data
    return BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])


def cast(bvhs, org, d):
    best = None
    for b in bvhs:
        loc, nrm, _i, dist = b.ray_cast(org, d)
        if loc is not None and (best is None or dist < best[2]):
            best = (loc.copy(), (nrm if nrm.dot(d) < 0 else -nrm).copy(), dist)
    return best


def outline(bvhs, z, pivot_x, a0, a1, nn=44):
    """The body's outline at height z, as seen from above, between two bearings from a point on the centre line."""
    pts = []
    for k in range(nn + 1):
        a = math.radians(a0 + (a1 - a0) * k / nn)
        d = Vector((math.cos(a), math.sin(a), 0))
        h = cast(bvhs, Vector((pivot_x, 0, z)) + d * 4.0, -d)
        if h:
            pts.append(h[0])
    return pts


class Stick:
    """Flat shapes laid onto the body like stickers: drawn in a side, top, front or rear view and projected on."""

    def __init__(s, bvhs, sp):
        s.bm = bmesh.new(); s.bvhs = bvhs; s.sp = sp

    def add(s, pts, view, key, off=0.007, cuts=2, side=1):
        sp = s.sp
        if view == "side":
            P = lambda a, b: Vector((a, side * 2.5, b)); d = Vector((0, -side, 0))
        elif view == "top":
            P = lambda a, b: Vector((a, b, 3.0)); d = Vector((0, 0, -1))
        elif view == "front":
            P = lambda a, b: Vector((sp.n + 1.5, a, b)); d = Vector((-1, 0, 0))
        else:
            P = lambda a, b: Vector((sp.t - 1.5, a, b)); d = Vector((1, 0, 0))
        tb = bmesh.new()
        try:
            f = tb.faces.new([tb.verts.new(P(a, b)) for a, b in pts])
        except ValueError:
            tb.free(); return
        bmesh.ops.triangulate(tb, faces=[f])
        for _ in range(cuts):
            bmesh.ops.subdivide_edges(tb, edges=tb.edges[:], cuts=1, use_grid_fill=True)
        new = {}
        for v in tb.verts:
            h = cast(s.bvhs, v.co, d)
            if h and h[1].dot(d) < -0.16:                    # not on a surface seen nearly edge-on
                new[v] = (s.bm.verts.new(h[0] + h[1] * off), h[1])
        mi = ORDER.index(key)
        for f in tb.faces:
            if all(v in new for v in f.verts):
                ps = [new[v][0].co for v in f.verts]
                if max((ps[i] - ps[(i + 1) % len(ps)]).length for i in range(len(ps))) > 0.25:
                    continue                                 # stretched across a step in the body
                try:
                    nf = s.bm.faces.new([new[v][0] for v in f.verts])
                except ValueError:
                    continue
                nf.material_index = mi; nf.smooth = True; nf.normal_update()
                if nf.normal.dot(new[f.verts[0]][1]) < 0:
                    nf.normal_flip()
        tb.free()

    def both(s, pts, view, key, **kw):
        """The same shape on the left and the right."""
        if view == "side":
            s.add(pts, view, key, side=1, **kw); s.add(pts, view, key, side=-1, **kw)
        elif view == "top":
            s.add(pts, view, key, **kw); s.add([(a, -b) for a, b in pts][::-1], view, key, **kw)
        else:
            s.add(pts, view, key, **kw); s.add([(-a, b) for a, b in pts][::-1], view, key, **kw)

    def path(s, pts, w, view, key, both=False, **kw):
        """A line through the points, as one small four-sided sticker per segment."""
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            tx, ty = x1 - x0, y1 - y0; ln = math.hypot(tx, ty) or 1.0
            nx, ny, ex, ey = -ty / ln * w / 2, tx / ln * w / 2, tx / ln * w / 2, ty / ln * w / 2
            q = [(x0 - ex + nx, y0 - ey + ny), (x1 + ex + nx, y1 + ey + ny), (x1 + ex - nx, y1 + ey - ny), (x0 - ex - nx, y0 - ey - ny)]
            (s.both if both else s.add)(q, view, key, **kw)

    def obj(s, name, M, parent):
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free()
        for k in ORDER:
            me.materials.append(M[k])
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.parent = parent
        try:
            o.visible_shadow = False
        except Exception:
            pass
        return o


def rect(cx, cy, w, h, r=0.0, n=5):
    if r <= 0:
        return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4); pts = []
    for (ox, oy, a0) in ((cx + w / 2 - r, cy - h / 2 + r, -90), (cx + w / 2 - r, cy + h / 2 - r, 0),
                         (cx - w / 2 + r, cy + h / 2 - r, 90), (cx - w / 2 + r, cy - h / 2 + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def ellipse(cx, cy, rx, ry, n=22):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]

# ------------------------------------------------------------------------------------------ the eight cars


def tyre(w, asp, rim):
    """Outer radius, tread width, rim radius, in metres."""
    return (rim * 25.4 / 2 + w * asp / 100.0) / 1000.0, w / 1000.0, rim * 25.4 / 2000.0


BASE = dict(blunt=0.035, sill=0.175, zs=0.60, shoulder=0.93, gap=0.055, dz=0.0, fin=0.0, rin=0.0, trim="black", ring=None,
            inter=(0.02, 0.02, 0.022), caliper=(0.03, 0.03, 0.03), fuel=1, band=None, bumper=None, spoiler=None)
# the body from 1963 to the 993 keeps one roof, one glass and the same doors
CLASSIC = dict(BASE, cowl_x=0.70, cowl_z=0.905, belt_z=0.905, hdr_x=1.16, peak_x=1.47, bp_x=1.80, rwt_x=2.00, rwb_x=2.66,
               rwb_z=0.985, q_x=2.50, q_z=0.975, roof_w=0.52, cab_w=0.695, door_x=0.62, lid_w=0.62, np=(0.62, 0.82, 0.94),
               tp=(0.95, 0.88, 0.70), nose_z=0.56, nz1=0.07, nz2=0.13, wz1=0.125, nb=0.33, tb=0.36, bon_ax=0.735,
               wing_ax=0.805, lamp_top=0.785, lamp_back=0.15, lamp=(0.605, 0.69), lamp_tilt=10, lamp_r=(0.088, 0.088),
               haunch=0.905, tail_z=0.80)
WATER = dict(BASE, cowl_x=0.50, cowl_z=0.93, belt_z=0.935, hdr_x=1.10, peak_x=1.55, bp_x=1.92, rwt_x=2.10, rwb_x=2.76,
             rwb_z=0.99, q_x=2.60, q_z=1.00, roof_w=0.56, cab_w=0.73, door_x=0.56, lid_w=0.66, shoulder=0.92, zs=0.62,
             sill=0.15, np=(0.74, 0.90, 0.97), tp=(0.97, 0.92, 0.78), blunt=0.02, nose_z=0.585, nz1=0.05, nz2=0.115, wz1=0.085, nb=0.21,
             tb=0.30, gap=0.045, fuel=-1, bon_ax=0.745, wing_ax=0.78, haunch=0.94, tail_z=0.85)
LONG = dict(WATER, cowl_x=0.50, cowl_z=0.935, belt_z=0.95, hdr_x=1.12, peak_x=1.60, bp_x=2.00, rwt_x=2.20, rwb_x=2.86,
            rwb_z=1.02, q_x=2.70, q_z=1.02, roof_w=0.57, cab_w=0.74, door_x=0.58, lid_w=0.70, sill=0.135, gap=0.04)

SPECS = [
    dict(CLASSIC, year=1963, name="911 2.0 coupe, as built 1964-65", L=4.163, W=1.610, H=1.320, WB=2.211, FO=0.855, tf=1.337,
         tr=1.317, tyres=((165, 80, 15), (165, 80, 15)), wheel=dict(kind="steel"), fin=0.055, rin=0.05, fw=0.775, waist=0.79,
         hip=0.805, bumper="chrome", trim="chrome", ring="chrome", lights="round", tailk="early", mirror="round", seats="low",
         exhaust=[(0.45, 0.035)]),
    dict(CLASSIC, year=1974, name="911 2.7 coupe, model year 1974", L=4.291, W=1.610, H=1.320, WB=2.271, FO=0.93, tf=1.372,
         tr=1.354, tyres=((185, 70, 15), (185, 70, 15)), wheel=dict(kind="fuchs"), fin=0.085, rin=0.085, fw=0.775, waist=0.79,
         hip=0.805, bumper="impact", trim="chrome", ring="chrome", lights="round", tailk="g", mirror="flag1", seats="tomb",
         exhaust=[(0.45, 0.04)]),
    dict(CLASSIC, year=1988, name="964 Carrera 4 coupe", L=4.250, W=1.652, H=1.310, WB=2.272, FO=0.90, tf=1.380, tr=1.374,
         tyres=((205, 55, 16), (225, 50, 16)), wheel=dict(kind="spoke", n=7, w0=0.045, w1=0.07), dz=-0.01, ring="paint",
         np=(0.68, 0.86, 0.95), nb=0.20, tb=0.27, lamp_back=0.20, fw=0.79, waist=0.795, hip=0.826, tail_z=0.81, sill=0.16,
         lights="round", tailk="band", mirror="flag2", spoiler="lift", seats="head", exhaust=[(-0.47, 0.045)]),
    dict(CLASSIC, year=1993, name="993 Carrera coupe", L=4.245, W=1.735, H=1.300, WB=2.272, FO=0.90, tf=1.405, tr=1.444,
         tyres=((205, 55, 16), (245, 45, 16)), wheel=dict(kind="spoke", n=5, w0=0.06, w1=0.085), dz=-0.02,
         np=(0.70, 0.88, 0.96), tp=(0.96, 0.90, 0.74), nose_z=0.55, nz1=0.06, nz2=0.12, wz1=0.09, lamp_top=0.73, lamp_back=0.30,
         lamp=(0.625, 0.66), lamp_tilt=36, lamp_r=(0.10, 0.085), wing_ax=0.785, bon_ax=0.74, nb=0.19, tb=0.26, haunch=0.915,
         tail_z=0.84, sill=0.155, fw=0.80, waist=0.805, hip=0.8675, lights="flush", tailk="band", mirror="tear", spoiler="up",
         seats="head", exhaust=[(0.50, 0.04), (-0.50, 0.04)]),
    dict(WATER, year=1997, name="996 Carrera coupe", L=4.430, W=1.765, H=1.305, WB=2.350, FO=0.985, tf=1.455, tr=1.500,
         tyres=((205, 50, 17), (255, 40, 17)), wheel=dict(kind="spoke", n=5, w0=0.05, w1=0.075), lamp_top=0.705, lamp_back=0.40,
         lamp=(0.63, 0.65), lamp_tilt=50, lamp_r=(0.175, 0.10), wing_ax=0.775, fw=0.835, waist=0.845, hip=0.8825, haunch=0.935,
         lights="egg", tailk="wedge", mirror="door", seats="sport", exhaust=[(0.50, 0.045), (-0.50, 0.045)]),
    dict(WATER, year=2004, name="997 Carrera S coupe", L=4.427, W=1.808, H=1.300, WB=2.350, FO=0.98, tf=1.486, tr=1.516,
         tyres=((235, 35, 19), (295, 30, 19)), wheel=dict(kind="spoke", n=5, w0=0.03, w1=0.04, pair=9),
         caliper=(0.55, 0.02, 0.02), lamp_top=0.725, lamp_back=0.36, lamp=(0.65, 0.665), lamp_tilt=42, lamp_r=(0.135, 0.105),
         wing_ax=0.785, fw=0.85, waist=0.855, hip=0.904, lights="oval", tailk="slim6", mirror="door", seats="sport",
         exhaust=[(0.42, 0.036), (0.52, 0.036), (-0.42, 0.036), (-0.52, 0.036)]),
    dict(LONG, year=2011, name="991 Carrera S coupe", L=4.491, W=1.808, H=1.295, WB=2.450, FO=0.98, tf=1.538, tr=1.516,
         tyres=((245, 35, 20), (295, 30, 20)), wheel=dict(kind="spoke", n=5, w0=0.025, w1=0.034, pair=13),
         caliper=(0.55, 0.02, 0.02), lamp_top=0.715, lamp_back=0.38, lamp=(0.67, 0.66), lamp_tilt=45, lamp_r=(0.135, 0.10),
         bon_ax=0.74, wing_ax=0.78, fw=0.87, waist=0.865, hip=0.904, haunch=0.955, tail_z=0.87, lights="oval", tailk="slim7",
         mirror="skin", seats="sport", exhaust=[(0.40, 0.038), (0.50, 0.038), (-0.40, 0.038), (-0.50, 0.038)]),
    dict(LONG, year=2018, name="992 Carrera S coupe", L=4.519, W=1.852, H=1.300, WB=2.450, FO=1.00, tf=1.589, tr=1.557,
         tyres=((245, 35, 20), (305, 30, 21)), wheel=dict(kind="spoke", n=5, w0=0.022, w1=0.03, pair=10),
         caliper=(0.55, 0.02, 0.02), lamp_top=0.735, lamp_back=0.34, lamp=(0.69, 0.675), lamp_tilt=38, lamp_r=(0.13, 0.11),
         wing_ax=0.795, fw=0.895, waist=0.885, hip=0.926, haunch=0.975, tail_z=0.90, rwb_z=1.03, lights="led", tailk="bar",
         mirror="skin", seats="sport", exhaust=[(0.47, 0.05), (-0.47, 0.05)]),
]


def spec_from(d, i=-1):
    sp = NS(**d); sp.i = i
    sp.a, sp.b = sp.WB / 2, -sp.WB / 2
    sp.n = sp.a + sp.FO; sp.t = sp.n - sp.L
    sp.tf_, sp.tr_ = tyre(*sp.tyres[0]), tyre(*sp.tyres[1])
    return sp


def spec(i):
    return spec_from(SPECS[i], i)


# which figures belong to the nose and which to the tail: a change of generation can then run along the car
FRONT_KEYS = {"np", "nose_z", "nz1", "nz2", "wz1", "lamp_top", "lamp_back", "lamp", "lamp_tilt", "lamp_r", "wing_ax", "bon_ax",
              "nb", "fw", "tf", "FO", "fin"}
REAR_KEYS = {"hip", "haunch", "tail_z", "tb", "tp", "tr", "rin", "W", "L"}


def _lerp(a, b, w):
    if isinstance(a, (tuple, list)):
        return tuple(_lerp(x, y, w) for x, y in zip(a, b))
    return a + (b - a) * w


def _num(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)) or \
        (isinstance(v, tuple) and len(v) > 0 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v))


LAMP_KEYS = {"lamp_top", "lamp_back", "lamp", "lamp_tilt", "lamp_r"}


def mix_spec(ia, ib, w):
    """The car part-way from generation ia to ib. w gives the progress (0 = the old car, 1 = the new) of each group of
    parts: lamp (the headlamps), nose (wings, bonnet, bumper shape), face (the lamps and openings in the bumper),
    mirror, mid (sill, waist, roof) and rear (hips, tail, band, pipes). Every measured figure moves between the two
    cars' own values. Nothing is invented: a part is the old one, the new one, or between them. While a group is on
    its way its shut lines stand open a little and close again (seam_f, seam_m), and the mirror draws in to the door
    and comes out again (mirror_in), the way those parts really move."""
    A, B = SPECS[ia], SPECS[ib]; d = {}
    wl, wn, wm, wr, wmir = w["lamp"], w["nose"], w["mid"], w["rear"], w["mirror"]
    for k, a in A.items():
        b = B.get(k, a)
        ww = wl if k in LAMP_KEYS else (wn if k in FRONT_KEYS else (wr if k in REAR_KEYS else wm))
        if k == "tyres":
            d[k] = (_lerp(a[0], b[0], wn), _lerp(a[1], b[1], wr))
        elif _num(a) and _num(b) and type(a) is type(b) or (isinstance(a, (int, float)) and isinstance(b, (int, float))
                                                              and not isinstance(a, bool)):
            d[k] = _lerp(a, b, ww)
        else:
            d[k] = a if ww < 0.5 else b
    d["name"] = f"between {A['name']} and {B['name']}"; d["year"] = (A["year"] + B["year"]) / 2.0; d["fuel"] = A["fuel"]
    d["band_z"] = _lerp(0.70, 0.745, wr) if (A["tailk"], B["tailk"]) == ("band", "band") else None
    d["mix_front"] = w["face"] if (A["year"], B["year"]) == (1988, 1993) else None
    d["lights"] = B["lights"] if wl >= 1.0 else A["lights"]; d["ring"] = B["ring"] if wl >= 1.0 else A["ring"]
    d["lights_b"] = B["lights"]; d["lampmix"] = wl
    d["mirror"] = B["mirror"] if wmir >= 1.0 else A["mirror"]; d["mirror_b"] = B["mirror"]; d["mirrormix"] = wmir
    d["wheel"] = A["wheel"] if wn < 0.5 else B["wheel"]; d["wheel_r"] = A["wheel"] if wr < 0.5 else B["wheel"]
    d["seam_f"] = math.sin(math.pi * wn); d["seam_m"] = math.sin(math.pi * wm); d["mirror_in"] = math.sin(math.pi * wmir)
    ex, used = [], set()                                   # tail pipes: one slides and narrows, a second one grows out
    for ya, ra in A["exhaust"]:
        cand = [j for j, (yb, rb) in enumerate(B["exhaust"]) if (yb > 0) == (ya > 0) and j not in used]
        if cand:
            j = min(cand, key=lambda j: abs(B["exhaust"][j][0] - ya)); used.add(j); yb, rb = B["exhaust"][j]
            ex.append((ya + (yb - ya) * wr, ra + (rb - ra) * wr))
        elif wr < 0.97:
            ex.append((ya, ra * (1 - wr)))
    for j, (yb, rb) in enumerate(B["exhaust"]):
        if j not in used and wr > 0.03:
            ex.append((yb, rb * wr))
    d["exhaust"] = ex
    return d

# --------------------------------------------------------------------------------------------- the body


def tub_rings(sp):
    n, t, a, b = sp.n - sp.fin, sp.t + sp.rin, sp.a, sp.b
    xc = a - sp.cowl_x
    X = [n, n - 0.06, n - sp.lamp_back, a + 0.42, a, a - 0.42, xc, xc - 0.42, (xc + b) / 2 - 0.05, b + 0.45, b, b - 0.42,
         t + 0.24, t + 0.07, t]
    fw, ww, hw = sp.fw, sp.waist, sp.hip
    W = [fw * sp.np[0], fw * sp.np[1], fw * sp.np[2], fw - 0.012, fw, fw - 0.004, ww, ww, ww + 0.004, hw - 0.012, hw, hw - 0.015,
         hw * sp.tp[0], hw * sp.tp[1], hw * sp.tp[2]]
    bz, wz, cz, tz, hz = sp.bon_ax, sp.wing_ax, sp.cowl_z, sp.tail_z, sp.haunch
    fl = sp.belt_z - 0.30
    ZC = [sp.nose_z, sp.nose_z + sp.nz1, sp.nose_z + sp.nz2, bz - 0.03, bz, (bz + cz) / 2 + 0.012, cz, fl, fl, fl, fl, fl + 0.05,
          tz - 0.03, tz - 0.03, tz - 0.035]
    ZW = [sp.nose_z + 0.01, sp.lamp_top - sp.wz1, sp.lamp_top, wz - 0.012, wz, (wz + cz) / 2 + 0.006, cz + 0.003, sp.belt_z,
          sp.belt_z + 0.004, hz, hz - 0.012, hz - 0.045, tz + 0.005, tz - 0.015, tz - 0.05]
    zs, sl = sp.zs, sp.sill
    ZS = [zs - 0.12, zs - 0.07, zs - 0.03, zs, zs, zs, zs, zs, zs, zs, zs, zs, zs - 0.02, zs - 0.04, zs - 0.06]
    ZL = [0.44, 0.41, 0.38, 0.36, 0.35, 0.34, 0.34, 0.34, 0.34, 0.34, 0.35, 0.36, 0.39, 0.42, 0.45]
    ZB = [sp.nb, sp.nb - 0.03, sp.nb - 0.05, sl + 0.04, sl + 0.02, sl + 0.005, sl, sl, sl, sl + 0.01, sl + 0.02, sl + 0.05,
          sp.tb - 0.04, sp.tb - 0.02, sp.tb]
    cy = sp.cab_w + 0.012
    Y1 = [0.45 * W[0], 0.45 * W[1], 0.42 * W[2], 0.42 * W[3], 0.42 * W[4], 0.48 * W[5], 0.62 * W[6], cy - 0.07, cy - 0.07,
          cy - 0.10, 0.56 * W[10], 0.50 * W[11], 0.5 * W[12], 0.5 * W[13], 0.5 * W[14]]
    Y2 = [0.80 * W[0], 0.78 * W[1], 0.75 * W[2], 0.75 * W[3], 0.75 * W[4], 0.78 * W[5], cy - 0.01, cy, cy, cy + 0.01, 0.82 * W[10],
          0.81 * W[11], 0.8 * W[12], 0.8 * W[13], 0.8 * W[14]]
    F1 = [0.3, 0.3, 0.25, 0.22, 0.22, 0.3, 0.6, 0, 0, 0, 0, 0.2, 0.5, 0.5, 0.5]
    sh = sp.shoulder
    rings = []
    for i in range(15):
        w = W[i]; y3 = max(sh * w, Y2[i] + 0.012)
        z1 = ZC[i] + F1[i] * (ZW[i] - ZC[i])
        half = [(0, ZC[i]), (Y1[i], z1), (Y2[i], ZW[i]), (y3, ZW[i] - 0.03), (w, ZS[i]), (0.995 * w, ZL[i]), (0.95 * w, ZB[i] + 0.07),
                (0.78 * w, ZB[i]), (0, ZB[i])]
        ring = [Vector((X[i], y, z + sp.dz)) for y, z in half] + [Vector((X[i], -y, z + sp.dz)) for y, z in half[-2:0:-1]]
        rings.append(ring)
    # one more ring close to each end keeps the nose and the tail upright instead of drawn out to a point
    rings.insert(1, [Vector((v.x - sp.blunt, v.y, v.z)) for v in rings[0]])
    rings.insert(len(rings) - 1, [Vector((v.x + 0.025, v.y, v.z)) for v in rings[-1]])
    return rings


def cabin_rings(sp):
    a = sp.a
    d = lambda q: a - q
    cx, cz, bl, hx, px, bp = sp.cowl_x, sp.cowl_z, sp.belt_z, sp.hdr_x, sp.peak_x, sp.bp_x
    H = sp.H - sp.dz + 0.012
    hz, bz = H - 0.075, H - 0.032
    wr, wb = sp.roof_w, sp.cab_w
    rt, rb, qx, qz = (sp.rwt_x, H - 0.09), (sp.rwb_x, sp.rwb_z), sp.q_x, sp.q_z
    zm = (rt[1] + rb[1]) / 2 + 0.025
    dt = a - (sp.t + sp.rin)                       # distance from the front axle to the end of the body
    hn, lw, tz = sp.haunch, sp.lid_w, sp.tail_z
    xm = (rb[0] + dt) / 2
    R = [
        [(d(cx) + 0.03, 0, cz - 0.012), (d(cx + 0.03), 0.60 * wb, cz - 0.008), (d(cx + 0.14), wb - 0.012, bl + 0.004), (d(cx + 0.14), wb, bl - 0.03)],
        [(d(hx), 0, hz), (d(hx + 0.02), 0.85 * wr, hz - 0.012), (d(hx + 0.11), wr, hz - 0.055), (d(cx + 0.17), wb, bl)],
        [(d(hx + 0.10), 0, hz + 0.025), (d(hx + 0.12), 0.85 * wr, hz + 0.013), (d(hx + 0.19), wr + 0.004, hz - 0.035), (d(cx + 0.25), wb, bl)],
        [(d(px), 0, H), (d(px), 0.86 * wr, H - 0.012), (d(px), wr + 0.012, H - 0.058), (d((cx + 0.25 + bp) / 2), wb + 0.006, bl + 0.003)],
        [(d(bp - 0.02), 0, bz), (d(bp - 0.02), 0.87 * wr, bz - 0.012), (d(bp - 0.02), wr + 0.012, bz - 0.062), (d(bp - 0.02), wb + 0.006, bl + 0.006)],
        [(d(bp + 0.02), 0, bz - 0.008), (d(bp + 0.02), 0.87 * wr, bz - 0.02), (d(bp + 0.02), wr + 0.012, bz - 0.07), (d(bp + 0.02), wb + 0.006, bl + 0.007)],
        [(d(rt[0]), 0, rt[1]), (d(rt[0]), 0.88 * wr, rt[1] - 0.012), (d(rt[0] + 0.03), wr + 0.012, rt[1] - 0.085), (d((bp + qx) / 2 + 0.03), wb + 0.004, bl + 0.014)],
        [(d((rt[0] + rb[0]) / 2), 0, zm), (d((rt[0] + rb[0]) / 2), 0.96 * wr, zm - 0.012), (d(qx - 0.07), wb - 0.004, qz + 0.04), (d(qx), wb, qz)],
        [(d(rb[0]), 0, rb[1]), (d(rb[0]), 1.04 * wr, rb[1] - 0.01), (d(rb[0] + 0.02), lw + 0.03, hn - 0.005), (d(rb[0] + 0.02), lw + 0.04, hn - 0.07)],
        [(d(xm), 0, (rb[1] + tz) / 2 + 0.02), (d(xm), 0.50, (rb[1] + tz) / 2 + 0.008), (d(xm), lw, (hn + tz) / 2 - 0.015), (d(xm), lw + 0.01, (hn + tz) / 2 - 0.09)],
        [(d(dt - 0.10), 0, tz + 0.005), (d(dt - 0.11), 0.45, tz - 0.005), (d(dt - 0.14), 0.58, tz - 0.04), (d(dt - 0.15), 0.59, tz - 0.12)],
    ]
    rings = []
    for r in R:
        low = (r[3][0], r[3][1] - 0.02, r[3][2] - 0.14)
        half = [r[0], r[1], r[2], r[3], low]
        left = [Vector((x, y, z + sp.dz)) for x, y, z in half]
        right = [Vector((x, -y, z + sp.dz)) for x, y, z in half]
        rings.append(left[::-1] + right[1:])
    return rings


def cage(name, rings, closed, mat_of, M, parent):
    bm = bmesh.new()
    V = [[bm.verts.new(p) for p in ring] for ring in rings]
    m = len(rings[0])
    for i in range(len(rings) - 1):
        for j in range(m if closed else m - 1):
            f = bm.faces.new((V[i][j], V[i][(j + 1) % m], V[i + 1][(j + 1) % m], V[i + 1][j]))
            f.material_index = ORDER.index(mat_of(i, j)); f.smooth = True
    if closed:
        bm.faces.new(V[0][::-1]).smooth = True; bm.faces.new(V[-1]).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for k in ORDER:
        me.materials.append(M[k])
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.parent = parent
    md = o.modifiers.new("ss", "SUBSURF"); md.levels = 2; md.render_levels = 2
    bake_mods(o)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def co_get(o):
    a = np.zeros(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", a); return a.reshape(-1, 3)


def co_set(o, a):
    o.data.vertices.foreach_set("co", a.reshape(-1)); o.data.update()


def build_body(sp, tag, M, body):
    def tub_mat(i, j):
        if 7 <= i <= 11 and j in (0, 1, 14, 15):
            return "inter"
        if j in (6, 7, 8, 9):
            return "black"
        return "paint"

    def cab_mat(i, j):
        if i == 0 and j in (2, 3, 4, 5): return "glass"
        if i in (2, 3) and j in (1, 6): return "glass"
        if i in (5, 6) and j in (1, 6): return "glass"
        if i in (6, 7) and j in (3, 4): return "glass"
        if i == 4 and j in (1, 6): return "black"
        return "paint"

    tub = cage(tag + "tub", tub_rings(sp), True, tub_mat, M, body)
    cab = cage(tag + "cabin", cabin_rings(sp), False, cab_mat, M, body)
    # smoothing pulls the surface inside its cage: bring length, width and height back to the published figures
    c = co_get(tub); n, t = sp.n - sp.fin, sp.t + sp.rin
    x0, x1 = c[:, 0].min(), c[:, 0].max(); kx = (n - t) / (x1 - x0)
    ky = (sp.W / 2) / np.abs(c[:, 1]).max()
    c[:, 0] = t + (c[:, 0] - x0) * kx; c[:, 1] *= ky; co_set(tub, c)
    c = co_get(cab); c[:, 0] = t + (c[:, 0] - x0) * kx; c[:, 1] *= ky
    belt = sp.belt_z + sp.dz
    kz = (sp.H - belt) / (c[:, 2].max() - belt)
    c[:, 2] = np.where(c[:, 2] > belt, belt + (c[:, 2] - belt) * kz, c[:, 2]); co_set(cab, c)
    top = max(cab.data.polygons, key=lambda p: p.center.z)
    if top.normal.z < 0:
        cab.data.flip_normals()
    return tub, cab


def glass_trim(cab, M, body, tag, r=0.008):
    """A thin frame along every edge where glass meets the body: chrome on the early cars, black later."""
    b = MB().use("trim")
    bm = bmesh.new(); bm.from_mesh(cab.data); gi = ORDER.index("glass")
    for e in bm.edges:
        if len(e.link_faces) == 2 and (e.link_faces[0].material_index == gi) != (e.link_faces[1].material_index == gi):
            nrm = (e.verts[0].normal + e.verts[1].normal).normalized() * 0.003
            b.tube(e.verts[0].co + nrm, e.verts[1].co + nrm, r, 4, caps=False)
    bm.free()
    return b.obj(tag + "glasstrim", M, body, recalc=False)


def arches(sp, tub, tag, M, body):
    """Wheel arches cut out of the lower body; the cut faces become the black wheel housings."""
    b = MB().use("black")
    for x, tk, ty in ((sp.a, sp.tf, sp.tf_), (sp.b, sp.tr, sp.tr_)):
        for sy in (1, -1):
            b.cyl(ty[0] + sp.gap, 0.8, (x, sy * (tk / 2 + 0.16), ty[0]), rot=(math.pi / 2, 0, 0), seg=40)
    cut = b.obj(tag + "archcut", M, body)
    md = tub.modifiers.new("cut", "BOOLEAN"); md.object = cut; md.operation = "DIFFERENCE"
    for k, v in (("solver", "EXACT"), ("material_mode", "INDEX")):
        try:
            setattr(md, k, v)
        except Exception:
            pass
    try:
        bake_mods(tub)
    except Exception as ex:
        print("arches skipped:", ex)
    bpy.data.objects.remove(cut)
    for p in tub.data.polygons:
        p.use_smooth = True

# ------------------------------------------------------------------------------------------- wheels


def wheel_mesh(sp, ty, tag, M, k=None):
    R, w, rr = ty; hw = w / 2; k = k or sp.wheel
    b = MB().use("tyre")
    b.lathe([(rr, -hw * 0.90), (R - 0.045, -hw), (R - 0.012, -hw * 0.86), (R, -hw * 0.6), (R, hw * 0.6), (R - 0.012, hw * 0.86),
             (R - 0.045, hw), (rr, hw * 0.90)], seg=44)
    yo = hw * 0.90                              # the outer face of the wheel is on +Y
    b.use("rim")
    b.lathe([(rr, yo), (rr + 0.008, yo + 0.004), (rr + 0.004, yo + 0.012), (rr - 0.012, yo + 0.006), (rr - 0.022, yo - 0.02)], seg=44)
    b.use("rimdark")
    b.lathe([(rr - 0.022, yo - 0.02), (rr - 0.03, -hw * 0.85), (rr, -hw * 0.9)], seg=36)
    yf = yo - 0.025
    if k["kind"] == "steel":
        b.use("rim"); b.lathe([(rr - 0.022, yf), (rr - 0.07, yf + 0.012), (0.11, yf + 0.004), (0.0, yf + 0.004)], seg=36)
        b.use("rimdark")
        for i in range(10):
            b.wedge(rr - 0.065, rr - 0.04, 0.035, 0.045, yf + 0.004, yf + 0.014, 2 * math.pi * i / 10)
        b.use("chrome"); b.sphere(0.105, (0, yf + 0.006, 0), 20, scale=(1, 0.32, 1))
    elif k["kind"] == "fuchs":
        b.use("rimdark"); b.lathe([(rr - 0.022, yf - 0.012), (0.0, yf - 0.012)], seg=36)
        b.use("rim")
        for i in range(5):
            b.wedge(0.04, rr - 0.02, 0.075, 0.125, yf - 0.012, yf + 0.006, 2 * math.pi * i / 5)
        b.cyl(0.075, 0.03, (0, yf, 0), rot=(math.pi / 2, 0, 0), seg=20)
        b.use("rimdark"); b.cyl(0.04, 0.034, (0, yf, 0), rot=(math.pi / 2, 0, 0), seg=16)
    else:
        n = k["n"]; pair = math.radians(k.get("pair", 0))
        b.use("rim")
        for i in range(n):
            a0 = 2 * math.pi * i / n
            for da in ((-pair, pair) if pair else (0.0,)):
                b.wedge(0.045, rr - 0.018, k["w0"], k["w1"], yf - 0.02, yf + 0.004, a0 + da)
        b.cyl(0.07, 0.035, (0, yf - 0.006, 0), rot=(math.pi / 2, 0, 0), seg=20)
        b.use("rimdark"); b.cyl(0.032, 0.04, (0, yf - 0.006, 0), rot=(math.pi / 2, 0, 0), seg=16)
        b.use("gold"); b.cyl(0.012, 0.042, (0, yf - 0.006, 0), rot=(math.pi / 2, 0, 0), seg=10)
    o = b.obj(tag + "wheelmesh", M)
    o.hide_render = True; o.hide_viewport = True
    return o.data


def brake_mesh(sp, ty, tag, M, front):
    R, w, rr = ty
    b = MB().use("disc"); y = w * 0.45 - 0.07
    b.cyl(rr - 0.045, 0.024, (0, y, 0), rot=(math.pi / 2, 0, 0), seg=32)
    b.use("cal"); ang = math.radians(200 if front else -20)
    b.box((0.14, 0.07, 0.075), (math.cos(ang) * (rr - 0.085), y, math.sin(ang) * (rr - 0.085)), rot=(0, -ang + math.pi / 2, 0))
    o = b.obj(tag + "brakemesh", M)
    o.hide_render = True; o.hide_viewport = True
    return o.data

# ------------------------------------------------------------------------------------------ details


def build_details(sp, tag, M, body, bvhs):
    n, t, a, bx = sp.n, sp.t, sp.a, sp.b
    dz = sp.dz
    d = lambda q: a - q
    b = MB(); st = Stick(bvhs, sp)
    L = sp.lights; yr = sp.year
    mixl = getattr(sp, "lampmix", None)

    def Z(v):
        return v + dz
    # ---- headlamps: found on the wing by aiming at it along the direction the lens faces
    tl = math.radians(sp.lamp_tilt)
    N = Vector((math.cos(tl), 0, math.sin(tl)))
    q, qz = N.to_track_quat("X", "Z"), N.to_track_quat("Z", "Y")
    ly, lz = sp.lamp; ru, rv = sp.lamp_r
    for sy in (1, -1):
        g = Vector((n - sp.fin - sp.lamp_back + 0.03, sy * ly, Z(lz)))
        h = cast(bvhs, g + N * 1.0, -N)
        c = h[0] if h else g
        hyb = mixl is not None and 0.0 < mixl < 1.0 and L == "round"
        Lc = L                                               # what is drawn inside the glass
        if hyb:
            # the lens turns from its own upright tilt toward the surface of the wing, the proud ring sinks until it
            # is flush, and its painted rim becomes the dark bezel of the later lamp
            w = mixl
            N2 = (h[1] * 0.75 + N * 0.25).normalized() if h else N
            Nk = N; N = (Nk * (1 - w) + N2 * w).normalized()
            q = N.to_track_quat("X", "Z"); qzm = N.to_track_quat("Z", "Y")
            rvm = ru + (rv - ru) * w
            if w < 0.5:                                      # the proud painted ring draws in under the edge of the lens ...
                dep = 0.06 * (1 - w) + 0.012 * w
                b.use("trim" if sp.ring == "chrome" else "paint")
                b.cyl(ru + 0.017 * (1 - 2 * w), dep, c - N * (dep / 2 - 0.002), rot=qzm.to_euler(), seg=28)
            else:                                            # ... and the dark bezel of the later lamp opens round it
                e = 0.012 * (2 * w - 1)
                b.use("black"); b.sphere(1.0, c - N * 0.004, 20, scale=(0.03, rvm + e, ru + e), quat=q)
            b.use("head"); b.sphere(1.0, c + N * 0.004, 20, scale=(0.04 - 0.006 * w, rvm, ru), quat=q)
            Lc = "round" if w < 0.5 else sp.lights_b
        elif L == "round":
            b.use("trim" if sp.ring == "chrome" else "paint"); b.cyl(ru + 0.017, 0.06, c - N * 0.028, rot=qz.to_euler(), seg=28)
            b.use("head"); b.sphere(1.0, c + N * 0.004, 20, scale=(0.04, ru, ru), quat=q)
        else:
            if h:                                            # these lamps lie in the wing: turn the lens to the surface
                N2 = (h[1] * 0.75 + N * 0.25).normalized(); q = N2.to_track_quat("X", "Z")
            else:
                N2 = N
            N, Nk = N2, N
            b.use("black"); b.sphere(1.0, c - N * 0.004, 20, scale=(0.03, rv + 0.012, ru + 0.012), quat=q)
            b.use("head"); b.sphere(1.0, c + N * 0.004, 20, scale=(0.034, rv, ru), quat=q)
            if L == "egg":
                up = q @ Vector((0, 0, 1))
                b.use("amber"); b.sphere(1.0, c - up * 0.12 + N * 0.006 - Vector((0, sy * 0.035, 0)), 14, scale=(0.034, 0.06, 0.055), quat=q)
            if L == "led":
                b.use("white")
                for du, dv in ((0.05, 0.042), (0.05, -0.042), (-0.05, 0.042), (-0.05, -0.042)):
                    b.sphere(0.015, c + (q @ Vector((0.036, dv, du))), 8)
        # what is inside the glass, so a lamp seen from a hand's width away is a lamp and not a blank disc:
        # round lamps get an inner and an outer ring, five flutes and the bulb's cap; the later ones a projector ring
        ae = 0.04 if Lc == "round" else 0.034
        ry_, rz_ = (ru, ru) if Lc == "round" else (rv, ru)
        cl = c + N * 0.004

        def LP(ky, kz, lift=0.003):
            return cl + (q @ Vector((ae * math.sqrt(max(0.0, 1 - ky * ky - kz * kz)) + lift, ry_ * ky, rz_ * kz)))
        for k in ((0.42, 0.86) if Lc == "round" else (0.5,)):
            b.use("chrome" if k > 0.8 else "rimdark")
            pts = [LP(k * math.cos(2 * math.pi * i / 20), k * math.sin(2 * math.pi * i / 20)) for i in range(20)]
            for i in range(20):
                b.tube(pts[i], pts[(i + 1) % 20], 0.0028, 4, caps=False)
        if Lc == "round":
            b.use("rimdark")
            for fy in (-0.62, -0.31, 0.0, 0.31, 0.62):
                zz = math.sqrt(1 - fy * fy) * 0.93
                pts = [LP(fy, zz * (i / 3 - 1), 0.002) for i in range(7)]
                for i in range(6):
                    b.tube(pts[i], pts[i + 1], 0.0015, 4, caps=False)
            b.use("chrome"); b.sphere(0.016, LP(0, 0, 0.004), 10)
        elif Lc != "led":
            b.use("white"); b.sphere(0.022, LP(0, 0, 0.002), 10)
        if hyb or L != "round":
            N = Nk
    # ---- bumpers that stand off the body: chrome blades in 1963, impact bumpers with bellows from the G series
    rf = sp.tf_[0] + sp.gap + 0.07
    af = math.degrees(math.atan2(sp.fw, 0.85 - (sp.FO - rf)))            # where the front bumper has to stop
    ar = math.degrees(math.atan2(sp.hip, 0.85 - (sp.L - sp.WB - sp.FO - rf)))
    if sp.bumper == "chrome":
        sec = [(-0.012, -0.034), (0.026, -0.03), (0.04, 0), (0.026, 0.03), (-0.012, 0.034)]
        b.use("chrome"); b.sweep(outline(bvhs, Z(0.455), n - 0.85, af, -af), sec)
        b.sweep(outline(bvhs, Z(0.475), t + 0.85, 180 + ar, 180 - ar), sec)
        for sy in (1, -1):
            b.use("chrome"); b.box((0.05, 0.05, 0.16), (n - 0.03, sy * 0.33, Z(0.47))); b.box((0.05, 0.05, 0.17), (t + 0.03, sy * 0.36, Z(0.49)))
            b.use("black"); b.box((0.02, 0.035, 0.11), (n - 0.002, sy * 0.33, Z(0.47))); b.box((0.02, 0.035, 0.12), (t + 0.002, sy * 0.36, Z(0.49)))
    if sp.bumper == "impact":
        sec = [(-0.03, -0.07), (0.06, -0.07), (0.082, -0.035), (0.082, 0.035), (0.06, 0.07), (-0.03, 0.07)]
        strip = [(0.08, -0.022), (0.092, -0.022), (0.092, 0.022), (0.08, 0.022)]
        bel = [(-0.03, -0.058), (0.045, -0.058), (0.056, 0), (0.045, 0.058), (-0.03, 0.058)]
        for piv, z, mid, ang in ((n - 0.85, Z(0.475), 0, af), (t + 0.85, Z(0.50), 180, ar)):
            e = ang - 9
            b.use("paint"); b.sweep(outline(bvhs, z, piv, mid + e, mid - e), sec)
            b.use("black"); b.sweep(outline(bvhs, z, piv, mid + e + 1, mid - e - 1), strip)
            b.sweep(outline(bvhs, z, piv, mid + ang + 2, mid + e, 8), bel); b.sweep(outline(bvhs, z, piv, mid - e, mid - ang - 2, 8), bel)
        for sy in (1, -1):
            b.use("amber"); b.box((0.03, 0.17, 0.05), (n - 0.012, sy * 0.50, Z(0.475)))
            b.use("black"); b.box((0.06, 0.07, 0.15), (t + 0.02, sy * 0.30, Z(0.50)))
    # ---- mirrors
    mz = Z(sp.belt_z); mx = d(sp.cowl_x + 0.32)
    for sy in (1, -1):
        y0 = sy * (sp.cab_w + 0.03)
        mm = getattr(sp, "mirrormix", None)
        if mm is not None and 0.0 < mm < 1.0 and sp.mirror == "flag2" and getattr(sp, "mirror_b", "") == "tear":
            w = mm; k = 1 - w                                 # the box draws in while a rounded shell grows round it,
            yy = y0 + sy * 0.13 * (1 - 0.5 * getattr(sp, "mirror_in", 0.0))   # and the head folds to the door and out again
            b.use("paint"); b.box((0.05 + 0.01 * w, 0.07, 0.03 - 0.005 * w), (mx, y0 + sy * 0.03, mz + 0.03 + 0.005 * w))
            if w < 0.9:
                b.box((0.055 * (0.6 + 0.4 * k), 0.18 * (0.55 + 0.45 * k), 0.11 * (0.5 + 0.5 * k)), (mx + 0.01 * k, yy, mz + 0.07))
            if w > 0.1:
                b.sphere(1.0, (mx, yy, mz + 0.07), 14, scale=(0.08 * (0.35 + 0.65 * w), 0.095 * (0.45 + 0.55 * w), 0.058 * (0.5 + 0.5 * w)))
            continue
        if sp.mirror == "round" and sy == 1:
            b.use("chrome"); b.tube((mx, y0, mz), (mx + 0.02, y0 + 0.09, mz + 0.06), 0.008)
            b.sphere(1.0, (mx + 0.02, y0 + 0.10, mz + 0.075), 14, scale=(0.022, 0.055, 0.055))
        if sp.mirror == "flag1" and sy == 1:
            b.use("chrome"); b.tube((mx, y0, mz), (mx + 0.02, y0 + 0.08, mz + 0.045), 0.01)
            b.box((0.03, 0.15, 0.095), (mx + 0.02, y0 + 0.13, mz + 0.07))
        if sp.mirror == "flag2":
            b.use("paint"); b.box((0.05, 0.07, 0.03), (mx, y0 + sy * 0.03, mz + 0.03))
            b.box((0.055, 0.18, 0.11), (mx + 0.01, y0 + sy * 0.13, mz + 0.07))
        if sp.mirror == "tear":
            b.use("paint"); b.box((0.06, 0.07, 0.025), (mx, y0 + sy * 0.03, mz + 0.035))
            b.sphere(1.0, (mx, y0 + sy * 0.13, mz + 0.07), 14, scale=(0.08, 0.095, 0.058))
        if sp.mirror == "door":
            b.use("paint"); b.box((0.07, 0.08, 0.03), (mx + 0.02, y0 + sy * 0.03, mz + 0.045))
            b.sphere(1.0, (mx + 0.02, y0 + sy * 0.13, mz + 0.075), 14, scale=(0.08, 0.095, 0.058))
        if sp.mirror == "skin":
            b.use("black" if yr == 2011 else "paint"); b.box((0.05, 0.10, 0.022), (mx - 0.08, y0 + sy * 0.06, mz - 0.005))
            b.use("paint"); b.sphere(1.0, (mx - 0.08, y0 + sy * 0.155, mz + 0.035), 14, scale=(0.078, 0.095, 0.056))
    # ---- exhaust
    for ey, er in sp.exhaust:
        b.use("chrome"); b.cyl(er, 0.14, (t + 0.05, ey, Z(sp.tb) - 0.035), rot=(0, math.pi / 2, 0), seg=16, caps=False)
        b.use("black"); b.cyl(er * 0.85, 0.12, (t + 0.06, ey, Z(sp.tb) - 0.035), rot=(0, math.pi / 2, 0), seg=12)
    # ---- wipers
    b.use("black")
    for y0, y1 in ((0.10, 0.46), (-0.32, 0.04)):
        b.tube((d(sp.cowl_x) + 0.02, y0, Z(sp.cowl_z) + 0.012), (d(sp.cowl_x) - 0.02, y1, Z(sp.cowl_z) + 0.03), 0.007, 5)
    # ---- interior: dash, wheel on the left, two seats, the rear seat backs and shelf
    b.use("inter")
    iz = Z(sp.belt_z)
    b.box((0.36, 2 * sp.cab_w - 0.12, 0.20), (d(sp.cowl_x + 0.18), 0, iz - 0.11))
    b.ring((d(sp.cowl_x + 0.43), 0.36, iz - 0.03), (0.92, 0, 0.38), 0.185, 0.014)
    b.tube((d(sp.cowl_x + 0.43), 0.36, iz - 0.03), (d(sp.cowl_x + 0.25), 0.36, iz - 0.11), 0.022)
    hb = {"low": 0.54, "tomb": 0.74, "head": 0.58, "sport": 0.62}[sp.seats]
    for sy in (1, -1):
        xs = d(sp.cowl_x + 0.98)
        b.box((0.50, 0.46, 0.13), (xs + 0.24, sy * 0.36, iz - 0.50))
        b.box((0.13, 0.46, hb), (xs - 0.02 - hb * 0.10, sy * 0.36, iz - 0.50 + hb / 2), rot=(0, -0.30, 0))
        if sp.seats in ("head", "sport"):
            b.box((0.10, 0.26, 0.15), (xs - 0.19, sy * 0.36, iz - 0.50 + hb + 0.06), rot=(0, -0.25, 0))
        b.box((0.12, 0.42, 0.34), (d(sp.bp_x + 0.42), sy * 0.30, iz - 0.19), rot=(0, -0.35, 0))
    b.box((0.50, 2 * sp.cab_w - 0.18, 0.05), (d(sp.bp_x + 0.72), 0, iz - 0.05))
    # ---- tail lamps wrap round the corners: thin strips that follow the body's own outline
    def lamp(z, a0, a1, hh, key):
        sec = [(-0.012, -hh / 2), (0.007, -hh / 2), (0.011, 0), (0.007, hh / 2), (-0.012, hh / 2)]
        b.use(key)
        if a0 < 0:
            b.sweep(outline(bvhs, Z(z), t + 0.85, 180 - a0, 180 + a0, 36), sec); return
        b.sweep(outline(bvhs, Z(z), t + 0.85, 180 - a0, 180 - a1, 14), sec)
        b.sweep(outline(bvhs, Z(z), t + 0.85, 180 + a1, 180 + a0, 14), sec)
    tkk = sp.tailk
    if tkk == "early":
        lamp(0.655, 31, 47, 0.075, "tail"); lamp(0.655, 47, 54, 0.075, "amber")
    if tkk == "g":
        lamp(0.665, 31, 49, 0.10, "tail"); lamp(0.665, 49, 56, 0.10, "amber")
    if tkk == "band":
        lamp(getattr(sp, "band_z", None) or (0.70 if yr == 1988 else 0.745), 31, 54, 0.092, "tail")
    if tkk == "wedge":
        lamp(0.775, 27, 54, 0.10, "tail"); lamp(0.722, 29, 51, 0.018, "white")
    if tkk == "slim6":
        lamp(0.785, 28, 55, 0.075, "tail")
    if tkk == "slim7":
        lamp(sp.tail_z - 0.07, 29, 58, 0.034, "tail"); lamp(sp.tail_z - 0.07, -29, 0, 0.028, "join")
    if tkk == "bar":
        lamp(sp.tail_z - 0.075, -60, 0, 0.026, "tail")
    b.obj(tag + "details", M, body)

    # ---- stickers: door, handle, filler flap, sill strip
    bl = sp.belt_z
    xd0, xd1 = d(sp.door_x), d(sp.bp_x - 0.03)
    st.path([(xd0 - 0.01, Z(bl - 0.03)), (xd0 - 0.02, Z(0.55)), (xd0 + 0.03, Z(sp.sill + 0.10)), (xd1 + 0.05, Z(sp.sill + 0.10)),
             (xd1, Z(0.52)), (xd1, Z(bl - 0.02))], 0.009 * (1 + 2.2 * getattr(sp, "seam_m", 0.0)), "side", "black", both=True, cuts=3)
    hk = "chrome" if sp.trim == "chrome" else ("black" if yr < 2018 else "paint")
    st.both(rect(xd1 + 0.14, Z(bl - 0.085), 0.13, 0.024, 0.01), "side", hk, off=0.014)
    fp = ellipse(a - 0.42, Z(sp.wing_ax - 0.115), 0.068, 0.058, 16)
    st.path(fp + [fp[0]], 0.006, "side", "black", side=sp.fuel, cuts=0)
    if sp.trim == "chrome":
        st.both(rect((a + bx) / 2, Z(sp.sill + 0.05), sp.WB - 0.95, 0.028), "side", "chrome", cuts=3)
    # bonnet shut line and the crest placeholder
    xb0 = d(sp.cowl_x) + 0.04; by = 0.46 if yr < 1997 else 0.55
    xb1 = n - sp.fin - (0.10 if yr < 1997 else 0.20)
    st.path([(xb0, by), (a + 0.2, by - 0.01), (xb1 + 0.13, by - 0.09), (xb1 + 0.02, by - 0.24), (xb1, 0), (xb1 + 0.02, -by + 0.24),
             (xb1 + 0.13, -by + 0.09), (a + 0.2, -by + 0.01), (xb0, -by)], 0.008 * (1 + 2.2 * getattr(sp, "seam_f", 0.0)), "top", "black", cuts=3)
    st.add([(xb1 + 0.17, 0), (xb1 + 0.19, 0.028), (xb1 + 0.245, 0.032), (xb1 + 0.245, -0.032), (xb1 + 0.19, -0.028)], "top", "gold", off=0.012, cuts=1)
    # ---- front
    if yr == 1963:
        st.both(rect(0.44, Z(0.535), 0.19, 0.04, 0.01), "front", "chrome"); st.both(rect(0.61, Z(0.535), 0.12, 0.05, 0.015), "front", "amber")
    if yr == 1988:
        st.add(rect(0, Z(0.29), 0.80, 0.065, 0.02), "front", "black")
        st.both(rect(0.47, Z(0.415), 0.20, 0.07, 0.015), "front", "white"); st.both(rect(0.64, Z(0.415), 0.11, 0.07, 0.015), "front", "amber")
    if yr == 1993:
        st.add(rect(0, Z(0.27), 0.56, 0.085, 0.03), "front", "black"); st.both(rect(0.56, Z(0.30), 0.27, 0.09, 0.03), "front", "black")
        st.both(rect(0.60, Z(0.43), 0.24, 0.04, 0.015), "front", "amber")
    mf = getattr(sp, "mix_front", None)
    if mf is not None and yr not in (1988, 1993):
        # 964 into 993: the wide slot under the bumper narrows and deepens, the driving lamp slides under the indicator
        # and closes, the indicator stretches into the slim one, and an intake opens at each side
        w = mf; L2 = lambda u, v: u + (v - u) * w
        st.add(rect(0, Z(L2(0.29, 0.27)), L2(0.80, 0.56), L2(0.065, 0.085), L2(0.02, 0.03)), "front", "black")
        if w > 0.06:
            st.both(rect(0.56, Z(0.30), 0.27, 0.09 * w, 0.03 * w), "front", "black")
        if w < 0.94:
            st.both(rect(L2(0.47, 0.56), Z(L2(0.415, 0.43)), 0.20 * (1 - w), L2(0.07, 0.04), 0.004 + 0.011 * (1 - w)), "front", "white")
        st.both(rect(L2(0.64, 0.60), Z(L2(0.415, 0.43)), L2(0.11, 0.24), L2(0.07, 0.04), 0.015), "front", "amber")
    if yr == 1997:
        st.add(rect(0, Z(0.29), 0.52, 0.10, 0.03), "front", "black"); st.both(rect(0.57, Z(0.31), 0.30, 0.11, 0.03), "front", "black")
    if yr == 2004:
        st.add(rect(0, Z(0.29), 0.50, 0.10, 0.03), "front", "black"); st.both(rect(0.58, Z(0.32), 0.30, 0.12, 0.03), "front", "black")
        st.both(rect(0.56, Z(0.43), 0.30, 0.032, 0.012), "front", "white", off=0.011)
    if yr == 2011:
        st.add(rect(0, Z(0.28), 0.56, 0.09, 0.03), "front", "black"); st.both(rect(0.60, Z(0.31), 0.34, 0.12, 0.03), "front", "black")
        st.both(rect(0.59, Z(0.41), 0.33, 0.022, 0.008), "front", "white", off=0.011)
    if yr == 2018:
        st.add(rect(0, Z(0.31), 0.42, 0.14, 0.02), "front", "black"); st.both(rect(0.57, Z(0.33), 0.44, 0.16, 0.03), "front", "black")
        st.both(rect(0.57, Z(0.435), 0.38, 0.016, 0.005), "front", "white", off=0.012)
    # ---- rear
    tk = sp.tailk; tz = sp.tail_z

    def letters(z, key, pitch=0.06):
        for i in range(7):                                   # seven plain blocks stand in for the lettering
            st.add(rect((i - 3) * pitch, Z(z), pitch * 0.62, 0.028), "rear", key, off=0.012, cuts=1)
    if tk == "early":
        letters(0.715, "gold", 0.056)
        st.add(rect(d(sp.rwb_x + 0.21), 0, 0.20, 0.66, 0.03), "top", "black")
        for i in range(5):
            st.add(rect(d(sp.rwb_x + 0.13 + i * 0.04), 0, 0.012, 0.64), "top", "chrome", off=0.011, cuts=2)
    if tk == "g":
        st.add(rect(0, Z(0.665), 0.86, 0.09, 0.01), "rear", "red")
        letters(0.665, "black", 0.062)
        st.add(rect(d(sp.rwb_x + 0.21), 0, 0.20, 0.66, 0.03), "top", "black")
    if tk == "band":
        zb = getattr(sp, "band_z", None) or (0.70 if yr == 1988 else 0.745)
        st.add(rect(0, Z(zb), 0.92, 0.085, 0.01), "rear", "red")
        letters(zb, "black", 0.062)
    if tk == "wedge":
        letters(0.775, "black")
    if tk == "slim6":
        letters(0.785, "chrome")
    if tk == "slim7":
        letters(0.755, "chrome")
        st.add(rect(d(sp.rwb_x + 0.17), 0, 0.22, 0.80, 0.03), "top", "black")
    if tk == "bar":
        letters(0.785, "black")
        st.add(rect(0, Z(0.42), 1.36, 0.24, 0.05), "rear", "black", cuts=3)
        st.add(rect(d(sp.rwb_x + 0.17), 0, 0.24, 0.86, 0.03), "top", "black")
        for i in range(9):
            st.add(rect(d(sp.rwb_x + 0.17), (i - 4) * 0.09, 0.22, 0.02), "top", "rimdark", off=0.011, cuts=1)
        st.add(rect(d(sp.rwb_x + 0.17), 0, 0.20, 0.03), "top", "tail", off=0.013, cuts=1)
    if tk in ("wedge", "slim6", "slim7"):
        st.add(rect(0, Z(0.37), 1.10, 0.13, 0.04), "rear", "black", cuts=3)
        if tk != "slim7":
            st.add(rect(d(sp.rwb_x + 0.16), 0, 0.16, 0.70, 0.03), "top", "black")
    st.add(rect(0, Z(0.565 if yr < 1997 else (0.60 if yr < 2018 else 0.66)), 0.50, 0.11, 0.01), "rear", "white", off=0.006)
    st.obj(tag + "stickers", M, body)


def build_spoiler(sp, tag, M, body):
    """The lid that lifts at speed on the 964 and 993: hinged at its front edge, flat when down."""
    if not sp.spoiler:
        return None
    x1 = sp.t + sp.rin + 0.13
    h = empty(tag + "spoiler", body, (x1 + 0.36, 0, sp.tail_z + sp.dz + 0.028))
    b = MB().use("black"); b.box((0.36, 1.06, 0.03), (-0.18, 0, 0))
    b.use("paint"); b.box((0.05, 1.08, 0.034), (-0.36, 0, 0.002))
    b.obj(tag + "spoilermesh", M, h)
    return h


def build(i, tag, fade, parent=None, glow=True, sp=None, M=None):
    """One generation. Returns its empties: root (road position), body (pitch, roll, bounce), wheels, spoiler.
    sp: a prepared spec (a car part-way between two generations); M: materials to share between such cars."""
    sp = sp or spec(i)
    M = M or materials(tag, fade, sp, glow)
    value_group(tag + "joinlim", 9.0)
    root = empty(tag + "root", parent)
    body = empty(tag + "body", root)
    tub, cab = build_body(sp, tag, M, body)
    bvhs = [bvh_of(tub), bvh_of(cab)]
    build_details(sp, tag, M, body, bvhs)
    glass_trim(cab, M, body, tag)
    arches(sp, tub, tag, M, body)
    spo = build_spoiler(sp, tag, M, body)
    wheels = {}
    wm = {True: wheel_mesh(sp, sp.tf_, tag + "f", M), False: wheel_mesh(sp, sp.tr_, tag + "r", M, getattr(sp, "wheel_r", None))}
    bk = {True: brake_mesh(sp, sp.tf_, tag + "f", M, True), False: brake_mesh(sp, sp.tr_, tag + "r", M, False)}
    for name, fr, sy in (("FL", True, 1), ("FR", True, -1), ("RL", False, 1), ("RR", False, -1)):
        ty = sp.tf_ if fr else sp.tr_; tk = sp.tf if fr else sp.tr
        pos = Vector(((sp.a if fr else sp.b), sy * tk / 2, ty[0]))
        steer = empty(tag + name + "_steer", root, pos)
        side = empty(tag + name + "_side", steer); side.rotation_euler = (0, 0, 0 if sy > 0 else math.pi)
        spin = bpy.data.objects.new(tag + name + "_spin", wm[fr]); bpy.context.scene.collection.objects.link(spin); spin.parent = side
        if sp.wheel["kind"] != "steel":
            br = bpy.data.objects.new(tag + name + "_brake", bk[fr]); bpy.context.scene.collection.objects.link(br); br.parent = side
        wheels[name] = dict(steer=steer, spin=spin, pos=pos, R=ty[0], sign=1 if sy > 0 else -1, front=fr)
    return NS(sp=sp, root=root, body=body, wheels=wheels, spoiler=spo, tag=tag, fade=fade, M=M)
