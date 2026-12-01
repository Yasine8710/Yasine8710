# Renders assets/banner.png. Run: blender -b --python scripts/banner.py -- [out.png] [samples]
import bpy, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(args[0]) if args else os.path.join(ROOT, "assets", "banner.png")
SAMPLES = int(args[1]) if len(args) > 1 else 256
FONT = lambda w: bpy.data.fonts.load(os.path.join(ROOT, "assets", "fonts", f"Figtree-{w}.ttf"))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# --- render ---
sc.render.engine = "CYCLES"
sc.render.resolution_x, sc.render.resolution_y = 2560, 640
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard"  # AgX washes out the accent colors
try:
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = True
    sc.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed, CPU render:", e)

def rgb(h):  # hex sRGB -> linear
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]

def mat(name, color=None, emit=None, strength=0, rough=0.5, glass=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    if color: b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    if glass:
        b.inputs["Transmission Weight"].default_value = 1
        b.inputs["IOR"].default_value = 1.45
    if emit:
        b.inputs["Emission Color"].default_value = rgb(emit)
        b.inputs["Emission Strength"].default_value = strength
    return m

def put(o, m, loc, rot=(0, 0, 0)):
    o.location, o.rotation_euler = loc, [math.radians(a) for a in rot]
    o.data.materials.append(m)
    return o

# --- world + camera ---
w = bpy.data.worlds.new("w"); sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = rgb("05070f")
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam); sc.camera = cam
cam.location, cam.rotation_euler = (0, -20, 0), (math.radians(90), 0, 0)
cam.data.lens = 50  # frame ~14.4 x 3.6 units at y=0

# --- backdrop: catches the orb light so the right side glows ---
bpy.ops.mesh.primitive_plane_add(size=60)
put(bpy.context.object, mat("bg", "0a0f22", rough=0.9), (0, 5, 0), (90, 0, 0))

# --- orbs ---
bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32)
bpy.ops.object.shade_smooth()
put(bpy.context.object, mat("orb", "000000", "4f8cff", 2.6), (4.6, 2.2, 0.05))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45, segments=48, ring_count=24)
bpy.ops.object.shade_smooth()
put(bpy.context.object, mat("orb2", "000000", "a06bff", 2.2), (2.95, 1.0, -0.6))

# --- frosted glass panels (app windows) with glowing UI bars ---
glass = mat("glass", "e8f0ff", rough=0.22, glass=True)
ui = mat("ui", "000000", "dbe6ff", 2.2)
ui_dim = mat("ui_dim", "000000", "7f93c9", 1.2)
accent = mat("accent", "000000", "6fa0ff", 4)

def panel(loc, size, rot, bars):
    bpy.ops.mesh.primitive_cube_add(size=1)
    p = put(bpy.context.object, glass, loc, rot)
    p.scale = (size[0], 0.06, size[1])
    bv = p.modifiers.new("bevel", "BEVEL"); bv.width, bv.segments = 0.05, 6
    bv.affect = "EDGES"; bv.limit_method = "NONE"
    for (x, z, bw, m) in bars:  # bar position/width in panel-relative units
        bpy.ops.mesh.primitive_cube_add(size=1)
        b = bpy.context.object
        b.data.materials.append(m)
        b.parent = p
        b.location = (x, -0.9, z)  # local: in front face (scaled by 0.06)
        b.scale = (bw, 0.4, 0.035 / size[1])
        bm = b.modifiers.new("bevel", "BEVEL"); bm.width, bm.segments = 0.01, 3
    return p

panel((3.55, -0.6, 0.05), (3.1, 2.15), (0, -6, 4), [
    (-0.33, 0.36, 0.22, accent), (-0.2, 0.2, 0.48, ui), (-0.14, 0.08, 0.6, ui_dim),
    (-0.2, -0.04, 0.48, ui_dim), (0.22, -0.32, 0.36, accent)])
panel((5.9, 0.4, 0.55), (2.0, 1.4), (0, 8, -10), [
    (-0.25, 0.3, 0.3, ui), (-0.1, 0.1, 0.6, ui_dim), (-0.1, -0.1, 0.6, ui_dim)])
panel((6.2, -1.6, -1.05), (1.3, 0.75), (0, -4, 12), [
    (-0.18, 0.15, 0.45, accent), (-0.05, -0.15, 0.7, ui_dim)])

# --- lights ---
bpy.ops.object.light_add(type="POINT", location=(4.6, 2.2, 0.25))
bpy.context.object.data.energy, bpy.context.object.data.color = 900, rgb("6f9dff")[:3]
bpy.context.object.data.shadow_soft_size = 1.1
bpy.ops.object.light_add(type="AREA", location=(-4, -10, 6), rotation=(math.radians(55), 0, math.radians(-20)))
bpy.context.object.data.energy, bpy.context.object.data.size = 700, 8

# --- type ---
def text(body, weight, size, loc, m, extrude=0.0):
    t = bpy.data.curves.new("t", "FONT")
    t.body, t.font, t.size, t.extrude = body, FONT(weight), size, extrude
    if extrude: t.bevel_depth, t.bevel_resolution = 0.006, 2
    o = bpy.data.objects.new("t", t)
    sc.collection.objects.link(o)
    return put(o, m, loc, (90, 0, 0))

text("Yacine", 800, 1.75, (-6.3, 0, -0.2), mat("name", "f4f7ff", "f4f7ff", 0.75, 0.35), 0.02)
text("I build desktop apps & AI companions for Windows", 700, 0.36, (-6.27, 0, -0.95), mat("tag", "000000", "93a7d8", 1.0))
text("HELLO, I'M", 700, 0.26, (-6.25, 0, 1.3), mat("kick", "000000", "6fa0ff", 1.6))

sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
