# Profile banner: isometric diorama. Run: blender -b --python scripts/diorama.py -- <out.png> [scale] [samples]
# scale 1 = 1584x396 (LinkedIn size), 2 = 3168x792. LinkedIn's photo covers the bottom-left ~24% x 40%.
import bpy, math, os, random, sys
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(A[0]) if A else os.path.join(ROOT, "assets", "banner.png")
SCALE = float(A[1]) if len(A) > 1 else 2.0
SAMPLES = int(A[2]) if len(A) > 2 else 192
FONT = os.path.join(ROOT, "assets/fonts/Figtree-800.ttf")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
R = sc.render
R.engine = "CYCLES"
R.resolution_x, R.resolution_y = int(1584 * SCALE), int(396 * SCALE)
sc.cycles.samples, sc.cycles.use_denoising = SAMPLES, True
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 0.35
try:
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "CUDA"; p.get_devices()
    for d in p.devices: d.use = d.type == "CUDA"
    sc.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed:", e)
random.seed(8710)

# ---------- helpers ----------
def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]

_m = {}
def mat(color, rough=0.6, emit=0.0, metal=0.0, coat=0.0):
    key = (color, rough, emit, metal, coat)
    if key in _m: return _m[key]
    m = bpy.data.materials.new(color); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = rgb(color)
        b.inputs["Emission Strength"].default_value = emit
    _m[key] = m
    return m

def checker(c1, c2, scale):
    m = bpy.data.materials.new("checker"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.7
    ch = nt.nodes.new("ShaderNodeTexChecker"); ch.inputs["Scale"].default_value = scale
    ch.inputs["Color1"].default_value = rgb(c1); ch.inputs["Color2"].default_value = rgb(c2)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], ch.inputs["Vector"]); nt.links.new(ch.outputs["Color"], b.inputs["Base Color"])
    return m

def planks(c1, c2):
    m = bpy.data.materials.new("planks"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.55
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = rgb(c1); br.inputs["Color2"].default_value = rgb(c2)
    br.inputs["Mortar"].default_value = rgb("4a2e1f"); br.inputs["Scale"].default_value = 1.6
    br.inputs["Mortar Size"].default_value = 0.008; br.inputs["Brick Width"].default_value = 2.4; br.inputs["Row Height"].default_value = 0.3
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"]); nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    return m

def link(o, parent=None):
    sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o

def _finish(o, m, bevel, parent, smooth=False):
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width, b.segments, b.limit_method = bevel, 3, "NONE"
    if smooth:
        for poly in o.data.polygons: poly.use_smooth = True
    o.data.materials.append(m)
    if parent: o.parent = parent
    return o

def box(loc, size, m, bevel=0.02, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _finish(o, m, bevel, parent)

def ball(loc, r, m, scale=(1, 1, 1), parent=None, seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.scale = scale
    return _finish(o, m, 0, parent, smooth=True)

def cyl(loc, r, depth, m, rot=(0, 0, 0), parent=None, r2=None, verts=32, bevel=0.0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, vertices=verts, rotation=[math.radians(a) for a in rot])
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=depth, location=loc, vertices=verts, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))  # smooth sides, flat caps
    return _finish(o, m, bevel, parent)

def limb(a, b, r, m, parent=None):
    a, b = Vector(a), Vector(b); d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=(a + b) / 2, vertices=20)
    o = bpy.context.object; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    _finish(o, m, 0, parent, smooth=True)
    ball(a, r, m, parent=parent, seg=16); ball(b, r, m, parent=parent, seg=16)
    return o

def empty(loc, rotz=0.0):
    e = link(bpy.data.objects.new("e", None)); e.location = loc; e.rotation_euler.z = math.radians(rotz)
    return e

def text(body, size, loc, rot, m, extrude=0.0, bevel=0.0, tube=False, align="CENTER", parent=None):
    t = bpy.data.curves.new("t", "FONT")
    t.body, t.font, t.size, t.extrude = body, bpy.data.fonts.load(FONT), size, extrude
    t.align_x, t.align_y = align, "CENTER"
    if bevel: t.bevel_depth, t.bevel_resolution = bevel, 3
    if tube: t.fill_mode = "NONE"
    o = link(bpy.data.objects.new("t", t), parent)
    o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]
    o.data.materials.append(m)
    return o

def point(loc, energy, color, radius=0.1):
    bpy.ops.object.light_add(type="POINT", location=loc)
    l = bpy.context.object; l.data.energy, l.data.color, l.data.shadow_soft_size = energy, rgb(color)[:3], radius
    return l

# ---------- palette ----------
WHITE = mat("f1ede4", 0.8)
SIDI = mat("1f5fb8", 0.45, coat=0.3)          # Sidi Bou Said blue
NAIL = mat("1b1d22", 0.35, metal=0.8)
WALL_IN = mat("33415a", 0.85)
WOOD = mat("8a5a3c", 0.5)
DARK = mat("23262d", 0.45)
METAL = mat("b9bec7", 0.3, metal=1.0)
FUR = mat("8b6a4e", 0.9)
SKIN = mat("e3b49a", 0.6)
SHIRT = mat("f4f4f1", 0.7)
TIE = mat("15171c", 0.4)
PINK = mat("d9407f", 0.6)

# ---------- world + camera ----------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = rgb("111933")
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5

cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
sc.camera = cam
target = Vector((0.2, 0.5, 1.45))
cam.location = target + Vector((-0.5, -1.0, 0.58)).normalized() * 40
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", 23.5, 200
cam.data.sensor_fit = "HORIZONTAL"

# sky pinned to the camera: stars, crescent moon, Kumo the cloud
W = cam.data.ortho_scale; H = W * R.resolution_y / R.resolution_x
def sky(loc_uv, depth, r, m, scale=(1, 1, 1)):
    return ball(((loc_uv[0] - 0.5) * W, (loc_uv[1] - 0.5) * H, -depth), r, m, scale=scale, parent=cam, seg=16)
for i in range(160):
    sky((random.random(), random.random()), 75, random.choice((0.014, 0.02, 0.03)), mat("dfe6ff", emit=random.choice((1.5, 3, 6))))
moon = sky((0.075, 0.78), 70, 0.62, mat("f3ecd2", emit=4))
bite = sky((0.087, 0.80), 70, 0.56, mat("111933", 1.0))  # cut out of the moon: crescent
bite.scale = (1, 1, 2)
cut = moon.modifiers.new("cut", "BOOLEAN"); cut.operation, cut.object = "DIFFERENCE", bite
bite.hide_render = True
kumo = empty((0, 0, 0)); kumo.parent = cam
kumo.location = (0.43 * W, 0.3 * H, -38)
for (dx, dy, r) in ((0, 0, 0.45), (-0.45, -0.1, 0.33), (0.45, -0.1, 0.35), (0.2, 0.25, 0.32), (-0.2, 0.22, 0.3)):
    ball((dx, dy, 0), r, mat("f7f8ff", 0.8), parent=kumo)
for sx in (-1, 1):
    ball((sx * 0.14, 0.02, 0.44), 0.045, mat("15171c", 0.4), parent=kumo, seg=16)
    ball((sx * 0.27, -0.08, 0.4), 0.06, mat("ffb3c7", 0.7), scale=(1, 0.6, 0.4), parent=kumo)

# ---------- base slab ----------
box((0, 0.3, -0.25), (14.4, 3.8, 0.5), mat("2a2f3d", 0.7), bevel=0.06)
box((-5.25, 0.3, 0.02), (3.9, 3.6, 0.04), checker("c46a45", "e2d6c2", 7.0), bevel=0)      # terrace tiles
box((1.85, 0.3, 0.02), (10.3, 3.6, 0.04), planks("94603f", "7f5034"), bevel=0)            # wooden floor

# back walls: white outside, dusk blue inside
box((-5.25, 2.0, 1.45), (3.9, 0.3, 2.9), WHITE, bevel=0.04)
box((1.85, 2.0, 1.45), (10.3, 0.3, 2.9), WALL_IN, bevel=0.04)
box((7.05, 0.45, 1.45), (0.3, 3.3, 2.9), WALL_IN, bevel=0.04)                             # right side wall
box((-3.3, 1.25, 1.45), (0.3, 1.2, 2.9), WHITE, bevel=0.04)                                # stub between inside/outside
box((-5.25, 2.0, 2.95), (3.95, 0.36, 0.12), WHITE, bevel=0.03)                             # parapet

# ---------- exterior: Sidi Bou Said ----------
door = empty((-5.4, 1.84, 0))
box((0, 0, 0.95), (1.05, 0.08, 1.9), SIDI, parent=door)
cyl((0, 0, 1.9), 0.525, 0.07, SIDI, rot=(90, 0, 0), parent=door)
box((0, -0.02, 2.0), (1.25, 0.06, 0.06), mat("f6d36b", 0.4), parent=door)                 # yellow trim
for row in range(7):                                                                         # nail studs
    for col in range(4):
        if (row + col) % 2 == 0:
            ball((-0.33 + col * 0.22, -0.06, 0.35 + row * 0.22), 0.028, NAIL, parent=door, seg=12)
ball((0.36, -0.07, 0.95), 0.05, mat("c9a14a", 0.3, metal=1), parent=door)                 # knocker
win = empty((-4.05, 1.84, 1.55))
box((0, 0, 0), (0.75, 0.1, 0.85), mat("0f2b52", 0.5), parent=win)
for i in range(5): box((-0.3 + i * 0.15, -0.07, 0), (0.035, 0.05, 0.85), SIDI, 0.005, parent=win)
for i in range(3): box((0, -0.08, -0.3 + i * 0.3), (0.75, 0.05, 0.035), SIDI, 0.005, parent=win)
cyl((0, -0.07, 0.43), 0.375, 0.06, SIDI, rot=(90, 0, 0), parent=win)
lan = point((-4.75, 1.55, 2.05), 25, "ffb35c", 0.08)                                       # lantern
box((-4.75, 1.62, 2.1), (0.16, 0.16, 0.26), mat("ffcf7a", emit=6), bevel=0.02)
for i in range(70):                                                                         # bougainvillea
    a = random.random()
    ball((-7.1 + a * 1.9 + random.uniform(-.1, .1), 1.8 + random.uniform(-0.25, 0.1), 2.95 - (1 - a) ** 2 * 1.9 + random.uniform(-.15, .15)),
         random.uniform(0.07, 0.13), random.choice((PINK, mat("b5306a", 0.6), mat("3f7a3a", 0.7))), seg=12)
# cafe table with mint tea
cyl((-5.0, -0.2, 0.33), 0.06, 0.66, SIDI)
cyl((-5.0, -0.2, 0.68), 0.42, 0.05, SIDI, bevel=0.01)
cyl((-5.0, -0.2, 0.705), 0.43, 0.012, mat("e8eef7", 0.3))
for dx in (-0.12, 0.14):
    cyl((-5.0 + dx, -0.25, 0.79), 0.055, 0.17, mat("e6a33d", 0.05, coat=1), r2=0.065)
    for k in range(4): ball((-5.0 + dx + random.uniform(-.03, .03), -0.25 + random.uniform(-.03, .03), 0.875), 0.012, mat("efe4c8"), seg=8)
cyl((-4.85, -0.05, 0.8), 0.12, 0.2, mat("c9ccd2", 0.25, metal=1), r2=0.08)                 # teapot body
limb((-4.73, -0.05, 0.78), (-4.62, -0.08, 0.9), 0.015, mat("c9ccd2", 0.25, metal=1))
for (x, y) in ((-5.6, -0.6), (-4.4, 0.35)):                                               # chairs
    box((x, y, 0.42), (0.42, 0.42, 0.05), SIDI)
    for dx in (-0.17, 0.17):
        for dy in (-0.17, 0.17): box((x + dx, y + dy, 0.2), (0.04, 0.04, 0.4), SIDI, 0.005)
# prickly pear in a pot
cyl((-6.6, -0.9, 0.22), 0.3, 0.44, mat("b8623c", 0.8), r2=0.24)
def paddle(loc, rot, s):
    o = ball(loc, 0.22 * s, mat("5d8b46", 0.7), scale=(1, 0.32, 1.25))
    o.rotation_euler = [math.radians(a) for a in rot]
    for k in range(3): ball((loc[0] + random.uniform(-.1, .1) * s, loc[1], loc[2] + 0.26 * s), 0.035, mat("e0485a", 0.6), seg=12)
paddle((-6.6, -0.9, 0.75), (0, 0, 20), 1.1)
paddle((-6.82, -0.9, 1.15), (0, -30, 30), 0.85)
paddle((-6.38, -0.85, 1.12), (0, 25, -15), 0.8)

# ---------- interior: desk + monkey ----------
box((-1.1, 1.45, 0.74), (3.0, 0.95, 0.07), WOOD)
for dx in (-1.45, 1.25): box((-1.1 + dx, 1.45, 0.36), (0.07, 0.85, 0.72), DARK, 0.01)
def monitor(x, y, rotz, w, h):
    e = empty((x, y, 0.78), rotz)
    box((0, 0.05, 0.03), (0.3, 0.2, 0.03), DARK, parent=e); box((0, 0.08, 0.2), (0.05, 0.04, 0.35), DARK, 0.01, parent=e)
    box((0, 0, 0.25 + h / 2), (w + 0.06, 0.05, h + 0.06), DARK, 0.015, parent=e)
    box((0, -0.03, 0.25 + h / 2), (w, 0.01, h), mat("0d1322", emit=1.0), 0, parent=e)
    return e, 0.25 + h / 2
m1, mz = monitor(-1.7, 1.6, 8, 1.15, 0.68)                                                  # Teko chat on screen
box((0, -0.045, mz + 0.27), (1.15, 0.01, 0.12), mat("1c2a4a", emit=1.5), 0, parent=m1)
ball((-0.45, -0.06, mz + 0.27), 0.04, mat("f4f1ff", emit=2), parent=m1)                     # Pebble icon
for i, (wd, side) in enumerate(((0.55, -1), (0.38, 1), (0.62, -1), (0.3, 1))):
    c = "5b7cff" if side > 0 else "2c3a5c"
    box((side * (0.5 - wd / 2 - 0.05), -0.045, mz + 0.12 - i * 0.14), (wd, 0.01, 0.09), mat(c, emit=2.2), 0.01, parent=m1)
m2, mz2 = monitor(-0.35, 1.55, -12, 0.85, 0.55)                                             # tornado on screen
box((0, -0.045, mz2 - 0.2), (0.85, 0.01, 0.15), mat("2b3a2a", emit=0.8), 0, parent=m2)
cyl((0, -0.06, mz2 + 0.0), 0.26, 0.42, mat("7d8796", emit=0.9), r2=0.025, rot=(180, 0, 0), parent=m2, verts=24)
box((0, -0.045, mz2 + 0.22), (0.85, 0.01, 0.1), mat("47505e", emit=1.0), 0, parent=m2)
pip = empty((-0.12, 1.55, mz2 + 0.62 + 0.78))                                               # Pip droplet on the monitor
ball((0, 0, 0), 0.11, mat("4fb3ff", 0.15, coat=1), scale=(1, 1, 1.05), parent=pip)
cyl((0, 0, 0.13), 0.1, 0.18, mat("4fb3ff", 0.15, coat=1), r2=0.0, parent=pip)
for dx in (-0.04, 0.04): ball((dx, -0.1, 0.01), 0.016, TIE, parent=pip, seg=12)
box((-1.1, 1.15, 0.79), (0.9, 0.28, 0.03), mat("e9e6df", 0.6), 0.01)                       # keyboard
for i in range(14):
    for j in range(3): box((-1.5 + i * 0.06, 1.07 + j * 0.08, 0.81), (0.045, 0.06, 0.02), mat("c9c4ba", 0.6), 0.005)
cyl((0.0, 1.15, 0.84), 0.07, 0.16, mat("c0392b", 0.5))                                      # mug
box((0.9, 1.6, 1.12), (0.05, 0.05, 0.7), DARK, 0.01)                                        # desk lamp
ball((0.75, 1.5, 1.45), 0.12, mat("ffd58a", emit=8), scale=(1, 1, 0.6))
point((0.7, 1.35, 1.35), 60, "ffbf70", 0.15)

# neon name on the back wall
text("YACINE", 0.62, (-1.15, 1.84, 2.25), (90, 0, 0), mat("ff5c8a", 0.3, emit=12), bevel=0.02, tube=True)
box((-1.15, 1.86, 2.25), (2.65, 0.02, 0.78), mat("1b2233", 0.6), 0.01)                     # backing board
point((-1.15, 1.3, 2.25), 40, "ff6f9a", 0.6)

# rug + chair + monkey (faces the camera, peace sign like the avatar)
cyl((0.95, 0.3, 0.045), 1.0, 0.02, mat("b8483d", 0.95))
cyl((0.95, 0.3, 0.05), 0.78, 0.022, mat("e8d6b0", 0.95))
mk = empty((0.95, 0.35, 0), -28); mk.scale = (1.35, 1.35, 1.35)
box((0, 0, 0.5), (0.62, 0.58, 0.07), TIE, 0.03, parent=mk)
box((0, 0.3, 0.86), (0.6, 0.06, 0.62), TIE, 0.04, parent=mk)
for dx in (-0.25, 0.25):
    for dy in (-0.24, 0.24): limb((dx, dy, 0.03), (dx, dy, 0.48), 0.02, METAL, parent=mk)
    limb((dx, 0.27, 0.5), (dx, 0.3, 0.9), 0.02, METAL, parent=mk)
ball((0, 0.02, 0.86), 0.26, SHIRT, scale=(1.0, 0.8, 1.25), parent=mk)                       # torso
box((0, -0.2, 0.83), (0.07, 0.03, 0.38), TIE, 0.012, rot=(-8, 0, 0), parent=mk)             # tie
box((0, -0.19, 1.04), (0.1, 0.04, 0.07), TIE, 0.015, parent=mk)                            # knot
for s in (-1, 1): box((s * 0.07, -0.17, 1.1), (0.1, 0.03, 0.06), SHIRT, 0.01, rot=(0, s * 30, 0), parent=mk)
ball((0, -0.01, 1.36), 0.25, FUR, parent=mk)                                                # head
ball((0, -0.17, 1.33), 0.16, SKIN, scale=(1.05, 0.6, 0.95), parent=mk)                      # face
for s in (-1, 1):
    ball((s * 0.07, -0.25, 1.38), 0.035, TIE, parent=mk, seg=16)                            # eyes
    ball((s * 0.06, -0.27, 1.395), 0.01, mat("ffffff", 0.2), parent=mk, seg=8)
    ball((s * 0.25, -0.02, 1.38), 0.09, SKIN, scale=(0.55, 1, 1), parent=mk)                # ears
ball((0, -0.26, 1.3), 0.03, mat("f2a7a0", 0.5), parent=mk, seg=12)                         # nose
for k in range(6): ball((random.uniform(-.06, .06), random.uniform(-.05, .05), 1.6), 0.05, FUR, parent=mk, seg=12)
for s in (-1, 1): limb((s * 0.12, -0.05, 0.6), (s * 0.13, -0.42, 0.58), 0.075, FUR, parent=mk)  # thighs
for s in (-1, 1): limb((s * 0.13, -0.42, 0.58), (s * 0.13, -0.46, 0.28), 0.06, FUR, parent=mk)  # shins
limb((-0.24, -0.02, 1.0), (-0.2, -0.25, 0.7), 0.055, SHIRT, parent=mk)                      # left arm to lap
ball((-0.17, -0.3, 0.66), 0.06, SKIN, parent=mk)
limb((0.24, -0.02, 1.0), (0.36, -0.12, 1.2), 0.055, SHIRT, parent=mk)                       # right arm up
limb((0.36, -0.12, 1.2), (0.33, -0.18, 1.45), 0.05, FUR, parent=mk)
ball((0.33, -0.19, 1.47), 0.055, SKIN, parent=mk)
for s in (-1, 1): limb((0.33, -0.2, 1.5), (0.33 + s * 0.05, -0.22, 1.64), 0.017, SKIN, parent=mk)  # V fingers

# shelf with Pebble the pearl in a shell + books + plant
box((1.95, 1.75, 1.75), (1.5, 0.4, 0.05), WOOD)
for i, c in enumerate(("c0392b", "2e86c1", "f4d03f", "27ae60", "8e44ad")):
    box((1.35 + i * 0.1, 1.75, 1.9), (0.08, 0.3, 0.26 + (i % 2) * 0.05), mat(c, 0.7), 0.01)
shell = cyl((2.15, 1.72, 1.82), 0.22, 0.08, mat("f2d7c9", 0.5), r2=0.25)
pearl = ball((2.15, 1.7, 1.93), 0.12, mat("f6f3ff", 0.12, coat=1))
pb = pearl.active_material.node_tree.nodes["Principled BSDF"]
if "Thin Film Thickness" in pb.inputs: pb.inputs["Thin Film Thickness"].default_value = 450
for dx in (-0.04, 0.04): ball((2.15 + dx, 1.585, 1.95), 0.015, TIE, seg=10)
cyl((2.55, 1.75, 1.87), 0.09, 0.18, mat("d7c3a7", 0.8), r2=0.07)
for k in range(9): ball((2.55 + random.uniform(-.1, .1), 1.75 + random.uniform(-.08, .08), 2.0 + random.uniform(0, .12)), 0.06, mat("4f8a3f", 0.7), seg=12)

# ---------- radio corner ----------
box((5.0, 1.45, 0.74), (2.4, 0.9, 0.07), WOOD)
for dx in (-1.1, 1.1): box((5.0 + dx, 1.45, 0.36), (0.07, 0.8, 0.72), DARK, 0.01)
rig = empty((4.55, 1.55, 0.78), -5)
box((0, 0, 0.2), (1.1, 0.55, 0.4), mat("2b2e33", 0.5), 0.03, parent=rig)
box((-0.15, -0.28, 0.25), (0.55, 0.01, 0.16), mat("ff9f3a", emit=4), 0.005, parent=rig)     # display
for i in range(4): cyl((0.3 + (i % 2) * 0.15, -0.29, 0.14 + (i // 2) * 0.14), 0.045, 0.05, METAL, rot=(90, 0, 0), parent=rig)
cyl((-0.35, -0.29, 0.1), 0.07, 0.05, METAL, rot=(90, 0, 0), parent=rig)
box((5.55, 1.55, 0.98), (0.4, 0.4, 0.4), mat("3b3f46", 0.6), 0.03)                          # speaker
cyl((5.55, 1.34, 0.98), 0.13, 0.02, TIE, rot=(90, 0, 0))
limb((5.3, 1.0, 0.8), (5.3, 1.0, 1.0), 0.015, METAL); ball((5.3, 1.0, 1.06), 0.05, DARK)    # mic
point((4.5, 1.1, 1.2), 15, "ff9f3a", 0.1)
# window with night sky, Kumo the cloud floats outside
box((5.2, 1.84, 1.95), (1.2, 0.05, 1.0), mat("16224a", emit=0.6), 0)
box((5.2, 1.82, 1.95), (1.3, 0.06, 0.06), WHITE, 0.01); box((5.2, 1.82, 1.95), (0.06, 0.06, 1.1), WHITE, 0.01)
box((5.2, 1.82, 2.48), (1.3, 0.08, 0.08), WHITE, 0.01); box((5.2, 1.82, 1.42), (1.3, 0.12, 0.08), WHITE, 0.01)
ball((5.05, 1.83, 2.2), 0.07, mat("f3ecd2", emit=4), seg=16)
# moon-phase calendar (Raqim)
box((3.6, 1.84, 2.0), (0.8, 0.02, 0.55), mat("efe8da", 0.8), 0.005)
box((3.6, 1.83, 2.2), (0.8, 0.02, 0.1), mat("1f5fb8", 0.6), 0.005)
for i in range(8):
    x = 3.3 + (i % 4) * 0.2; z = 2.03 - (i // 4) * 0.17
    cyl((x, 1.82, z), 0.055, 0.01, mat("2b2e33"), rot=(90, 0, 0))
    cyl((x + 0.055 * math.cos(i / 8 * math.tau), 1.815, z), 0.05, 0.01, mat("f0d27a"), rot=(90, 0, 0))
# antenna on the roof
limb((6.6, 2.0, 2.9), (6.6, 2.0, 3.75), 0.025, METAL)
limb((6.25, 2.0, 3.6), (6.95, 2.0, 3.6), 0.015, METAL)
for i in range(6): limb((6.3 + i * 0.12, 1.75, 3.6), (6.3 + i * 0.12, 2.25, 3.6), 0.008, METAL)
ball((6.6, 2.0, 3.78), 0.04, mat("ff4f4f", emit=6), seg=12)                                # beacon

# front floor: big plant + a shipped box
cyl((5.9, -0.9, 0.3), 0.28, 0.55, mat("e8e2d6", 0.7), r2=0.22)
for k in range(16):
    a = random.uniform(0, math.tau); h = random.uniform(0.7, 1.5)
    limb((5.9, -0.9, 0.55), (5.9 + math.cos(a) * 0.35, -0.9 + math.sin(a) * 0.35, h), 0.012, mat("3f6f35", 0.7))
    ball((5.9 + math.cos(a) * 0.38, -0.9 + math.sin(a) * 0.38, h + 0.05), 0.12, mat("4f8a3f", 0.7), scale=(1, 1, 0.45))
box((3.4, -0.8, 0.25), (0.75, 0.6, 0.5), mat("c79a62", 0.85), 0.02, rot=(0, 0, 12))        # cardboard box
box((3.4, -0.8, 0.505), (0.12, 0.62, 0.01), mat("d8c9a3", 0.6), 0, rot=(0, 0, 12))         # tape
text("v1.0", 0.14, (3.34, -1.12, 0.3), (90, 0, 12), mat("2b2e33", 0.7))

# ---------- lights ----------
bpy.ops.object.light_add(type="SUN"); s = bpy.context.object
s.rotation_euler = (math.radians(50), 0, math.radians(-40)); s.data.energy, s.data.color, s.data.angle = 0.9, rgb("aebfff")[:3], math.radians(8)
bpy.ops.object.light_add(type="AREA", location=(-2, -8, 6)); a = bpy.context.object
a.rotation_euler = (Vector((0, 0.5, 1)) - a.location).to_track_quat("-Z", "Y").to_euler()
a.data.energy, a.data.size, a.data.color = 700, 8, rgb("8ea4ff")[:3]

R.filepath = OUT
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
