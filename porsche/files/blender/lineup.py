"""Line-up of the eight models: four views each, to check them against the reference sheets.
    Blender -b -P lineup.py -- [indices]      -> lineup/g<i>_<view>.jpg
"""
import bpy, sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cars911 as C
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
which = [int(x) for x in argv[0].split(",")] if argv else list(range(8))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = eng; break
    except Exception:
        continue
sc.render.resolution_x, sc.render.resolution_y = 960, 540
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 90
for k, v in (("taa_render_samples", 24), ("use_shadows", True), ("use_gtao", True), ("use_raytracing", True)):
    if hasattr(sc.eevee, k):
        try: setattr(sc.eevee, k, v)
        except Exception: pass
try:
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
w = bpy.data.worlds.new("w"); w.use_nodes = True; sc.world = w
bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (0.80, 0.80, 0.80, 1); bg.inputs[1].default_value = 1.0
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 3.5; sun.angle = math.radians(8)
so = bpy.data.objects.new("sun", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(35))
bpy.ops.mesh.primitive_plane_add(size=200)
gm = bpy.data.materials.new("floor"); gm.use_nodes = True
gp = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); gp.inputs["Base Color"].default_value = (0.62, 0.62, 0.62, 1); gp.inputs["Roughness"].default_value = 0.7
bpy.context.object.data.materials.append(gm)
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
C.value_group("em_head", 0.0); C.value_group("em_tail", 0.6)
os.makedirs(os.path.join(HERE, "lineup"), exist_ok=True)
VIEWS = dict(side=((0, 14, 0.9), 85, (0, 0, 0.62)), front34=((6.2, 4.2, 1.5), 50, (0.1, 0, 0.6)), rear34=((-6.2, -4.2, 1.6), 50, (-0.1, 0, 0.6)),
             top=((0.01, 0, 14), 85, (0, 0, 0.5)), front=((11, 0, 0.75), 85, (0, 0, 0.65)), rear=((-11, 0, 0.8), 85, (0, 0, 0.65)))
views = argv[1].split(",") if len(argv) > 1 else ["side", "front34", "rear34", "top"]
for i in which:
    car = C.build(i, f"g{i}_", f"fade{i}")
    sp = car.sp
    c = bpy.data.objects.new("x", None)
    for v in views:
        pos, lens, tgt = VIEWS[v]
        cam.location = pos; cd.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(HERE, "lineup", f"g{i}_{v}.jpg")
        bpy.ops.render.render(write_still=True)
    car.root.location = (0, 0, -50)          # out of the way for the next one
    print("DONE", i, sp.year, flush=True)
