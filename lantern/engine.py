# "The Lantern Man" engine: dark-fantasy night village, one fixed map so every shot connects.
# Map (X west->east): forest + gate (x<-46) | main street (y in -5..5) with bell tower at x=0 |
# Finn's house (x 20..34, south side) | back path -> old well (42) -> graveyard (52..66) -> hill + cliff (88..98).
# The monster always moves west->east (screen left->right with cameras looking north), so does the chase.
# Usage: Blender -b -P engine.py -- <all | 1,2 | 3-7 | look> [test] [force]
import bpy, bmesh, math, random, sys, os, json
from mathutils import Vector, Euler

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(ROOT)
BN = os.path.join(PROJ, 'blue_nose'); SN = os.path.join(PROJ, 'snail')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['all']
SEL, TEST, FORCE = argv[0], ('test' in argv), ('force' in argv)
TL = json.load(open(os.path.join(ROOT, 'timeline.json')))
OUT = os.path.join(ROOT, 'shots_test' if TEST else 'shots')
FONT_PATH = os.environ.get('SN_FONT', os.path.join(PROJ, 'fonts', 'Fredoka-Bold.ttf'))
R = math.radians; FPS = 30

# ---------------------------------------------------------------- shared helpers (scene reset, M, box, prim, text ...)
src = open(os.path.join(BN, 'town2.py')).read().split('\n'); exec('\n'.join(src[14:113]))
R = math.radians
exec('\n'.join(open(os.path.join(BN, 'v2_chars.py')).read().split('\n')[0:35]))        # Mc, Mskin, dk
exec('\n'.join(open(os.path.join(BN, 'v2_world.py')).read().split('\n')[0:115]))       # procedural materials
STORE = Vector((3000, 0, 0))

cd = bpy.data.cameras.new('cam'); CAM = link(bpy.data.objects.new('cam', cd)); scene.camera = CAM
TGT = empty('tgt')
c = CAM.constraints.new('TRACK_TO'); c.target = TGT; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
cd.dof.use_dof = True; cd.dof.focus_object = TGT; cd.clip_end = 3000; cd.clip_start = 0.05
sn = open(os.path.join(SN, 'engine.py')).read().split('\n')
exec('\n'.join(sn[66:95]))      # cam, cam2, cut, _fcurves
exec('\n'.join(sn[96:334]))     # face_mat (reads ROOT/faces), plane, avatar, set_expr, talk, place, pose, idle, walk, cheer, wave, point, head_pos, front
exec('\n'.join(sn[1292:1300]))  # _set_interp

def rgb(h, a=1): return (*lin(h), a)

# ---------------------------------------------------------------- terrain: flat village, hill with a cliff to the east
HILL = Vector((88, -24)); TOP = 14.0; CLIFF_X = 98.0
def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def H(x, y):
    if x >= HILL.x: r = abs(y - HILL.y) * 1.15
    else: r = math.hypot(x - HILL.x, (y - HILL.y) * 1.15)
    h = TOP * smooth(36, 11, r)
    if x > CLIFF_X + 4: return -22 + 3 * math.sin(x * 0.05) * math.sin(y * 0.07)
    if x > CLIFF_X: h = h + (-22 - h) * smooth(CLIFF_X, CLIFF_X + 4, x)
    return h
def G(x, y, dz=0.0): return Vector((x, y, H(x, y) + dz))

def Mdirt(c0='#2A2419', c1='#3B3122', name='dirt'):
    if name in _mats: return _mats[name]
    m, nt, b = _new(name); co = _coord(nt)
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.6; nz.inputs['Detail'].default_value = 6; nt.links.new(co, nz.inputs['Vector'])
    nt.links.new(_ramp(nt, nz.outputs['Fac'], c0, c1, 0.35, 0.7), b.inputs['Base Color']); _bump(nt, b, nz.outputs['Fac'], 0.4)
    b.inputs['Roughness'].default_value = 0.95; _mats[name] = m; return m

def build_terrain():
    xs = [x for x in range(-160, 94, 2)] + [94 + i * 0.5 for i in range(24)] + [x for x in range(106, 320, 4)]
    ys = list(range(-160, 122, 2))
    bm = bmesh.new(); vv = {}
    for i, x in enumerate(xs):
        for j, y in enumerate(ys): vv[i, j] = bm.verts.new((x, y, H(x, y)))
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1): bm.faces.new((vv[i, j], vv[i + 1, j], vv[i + 1, j + 1], vv[i, j + 1]))
    me = bpy.data.meshes.new('terrain'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = link(bpy.data.objects.new('terrain', me)); ob.data.materials.append(Mgrass('#141C12', '#24301C', 'darkgrass'))
    # rock face of the cliff
    rk = M('#3A3836', 0.9)
    for k in range(26):
        y = HILL.y - 30 + k * 2.4
        box('cliffrock', (3 + rnd.random() * 2, 3, 10 + rnd.random() * 14), (CLIFF_X + 1.6 + rnd.random(), y, H(CLIFF_X - 1, y) - 8 - rnd.random() * 6), rk, bevel=0.6)

# ---------------------------------------------------------------- materials
COBBLE = Mslabs('#4A4A50', 1.1, name='cobble')
PLASTER = ['#B9AD92', '#A89E86', '#C2B49A', '#9C9482']
BEAM = M('#2B1E16', 0.8); ROOFC = ['#3A2A26', '#2E3234', '#40302A', '#2F2A30']
STONE = Mbrick('#5E5B57', '#3B3936', 1.4) if 'Mbrick' in dir() else M('#5E5B57', 0.9)
DOORW = Mwood('#4A3020', 0.5, 'door'); PLANK = Mwood('#5C432E', 0.22, 'plank'); FLOOR = Mwood('#4E3826', 0.35, 'floor')
IRON = M('#1C1C1E', 0.4, 0.8); BLACK = M('#050507', 0.9)
WINDOWS = []          # (mat, x) lit windows, switched off one by one in shot 2
def win_mat(i):
    m = M('#FFC680', 0.2, name=f'win{i}'); b = bsdf(m); b.inputs['Emission Color'].default_value = rgb('#FFB866'); b.inputs['Emission Strength'].default_value = 3.0
    return m

# ---------------------------------------------------------------- buildings
def cottage(x, y, facing, w=12, d=10, h=8.0, seed=0, door_x=None):
    """timber-frame cottage. facing +1: front wall faces +y (south side of street); -1 faces -y"""
    r = random.Random(seed); s = facing
    wall = M(PLASTER[seed % 4], 0.95); fy = y + s * d / 2      # front wall plane
    box('wall', (w, d, h), (x, y, h / 2), wall)
    for xx in (x - w / 2, x + w / 2, x - w / 6, x + w / 6):
        box('beam', (0.45, d + 0.1, h), (xx, y, h / 2), BEAM)
    for zz in (0.3, h * 0.52, h - 0.2): box('beamh', (w + 0.1, d + 0.1, 0.4), (x, y, zz), BEAM)
    for k in (-1, 1): box('diag', (0.35, 0.12, h * 0.6), (x + k * w / 3, fy + s * 0.06, h * 0.26), BEAM).rotation_euler = (0, R(k * 32), 0)
    rf = prism('roof', w + 1.6, d + 2.2, 6.0, Mroof(ROOFC[seed % 4]), (x, y, h)); rf.rotation_euler = (0, 0, 0)
    box('chimney', (1.4, 1.4, 5), (x + w * 0.3, y - s * 1.5, h + 3.8), STONE)
    dx = door_x if door_x is not None else x + r.choice((-1, 1)) * w * 0.28
    box('door', (2.6, 0.3, 5.6), (dx, fy + s * 0.12, 2.8), DOORW, bevel=0.05)
    box('ring', (0.35, 0.2, 0.35), (dx + 0.8, fy + s * 0.32, 2.8), IRON)
    wins = []
    for wx in (x - w * 0.28 if dx > x else x + w * 0.28,) + ((x - w * 0.05,) if w > 13 else ()):
        for wz in (3.6, 6.6) if h > 9 else (4.2,):
            m = win_mat(len(WINDOWS)); box('win', (2.2, 0.2, 2.4), (wx, fy + s * 0.06, wz), m)
            box('sill', (2.8, 0.5, 0.25), (wx, fy + s * 0.25, wz - 1.3), BEAM)
            for k in (-1, 1): box('shutter', (1.15, 0.15, 2.5), (wx + k * 1.8, fy + s * 0.12, wz), DOORW)
            WINDOWS.append((m, wx)); wins.append((wx, wz))
    return wins

def boards(x, fy, s, wz, gap=False):
    """planks nailed over a window; with gap -> horizontal crack at eye height"""
    zs = [wz - 0.95, wz - 0.45, wz + 0.5, wz + 1.0] if gap else [wz - 0.95, wz - 0.45, wz + 0.05, wz + 0.55, wz + 1.0]
    out = []
    for i, z in enumerate(zs):
        b_ = box('board', (3.0, 0.18, 0.46), (x, fy + s * 0.32, z), PLANK, bevel=0.03); b_.rotation_euler = (0, R((-1) ** i * 3), 0); out.append(b_)
    return out

def bell_tower(x, y):
    box('tower', (6, 6, 20), (x, y, 10), STONE)
    for k in range(4):
        a = k * 90
        for zz in (20.5, 25.5): box('bt', (6.4, 6.4, 0.6), (x, y, zz), STONE)
    for dx, dy in ((-2.7, -2.7), (2.7, -2.7), (-2.7, 2.7), (2.7, 2.7)): box('pillar', (0.8, 0.8, 5), (x + dx, y + dy, 23), STONE)
    rf = prim('cone', Mroof('#2A2226'), (x, y, 30), (5.2, 5.2, 4.5), vertices=4, rot=(0, 0, 45))
    piv = empty('bellpiv', None, (x, y, 24.6))
    prim('cone', M('#6B5B3A', 0.35, 0.9), (0, 0, -1.2), (1.6, 1.6, 1.5), parent=piv, vertices=24, smooth=True, end_fill_type='NOTHING')
    prim('uv_sphere', IRON, (0, 0, -2.4), (0.35, 0.35, 0.35), parent=piv, segments=12, ring_count=8)
    box('clock', (3, 0.3, 3), (x, y - 3.1, 16), M('#D9D2C0', 0.6))
    for k in range(12):
        a = R(k * 30); box('tick', (0.15, 0.1, 0.4), (x + 1.2 * math.sin(a), y - 3.3, 16 + 1.2 * math.cos(a)), BLACK).rotation_euler = (0, a, 0)
    hands = [box('hand', (0.18, 0.1, 1.1), (0, 0, 0.5), BLACK, empty('hpiv', None, (x, y - 3.35, 16))) for _ in range(2)]
    hands[1].scale = (1, 1, 0.7)
    return piv

def gate(x):
    for y in (-6, 6): box('gatepost', (1.4, 1.4, 11), (x, y, 5.5), M('#2E241B', 0.9))
    box('gatebeam', (1.2, 14, 1.2), (x, 0, 10.5), M('#2E241B', 0.9))
    for y in list(range(-60, -6, 2)) + list(range(8, 62, 2)):
        hh = 7 + (y * 37 % 5) * 0.4
        box('stake', (1.0, 1.0, hh), (x, y, hh / 2), M('#2A2118', 0.95)); prim('cone', M('#2A2118', 0.95), (x, y, hh + 0.6), (0.6, 0.6, 0.9), vertices=4)
    # skull-ish warning sign
    box('sign', (0.3, 3.4, 2.0), (x - 0.8, 7.8, 6.2), PLANK)

PINE_ME = []; DEAD_ME = []
def make_pine_mesh(k):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=0.5, radius2=0.35, depth=4)
    for v in bm.verts: v.co.z += 2
    for i, (r1, z) in enumerate(((3.6, 3.0), (2.9, 6.0), (2.2, 8.8), (1.4, 11.4))):
        ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=r1 * (1 + 0.1 * math.sin(k + i)), radius2=0.0, depth=4.4)
        for v in ret['verts']: v.co.z += z + 2.2
    me = bpy.data.meshes.new(f'pine{k}'); bm.to_mesh(me); bm.free()
    me.materials.append(M('#0F1A14', 0.9)); return me
def make_dead_mesh(k):
    r = random.Random(k); bm = bmesh.new()
    def limb(p, d, L, rad, lvl):
        ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=rad, radius2=rad * 0.55, depth=L)
        q = Vector((0, 0, 1)).rotation_difference(d)
        for v in ret['verts']: v.co = q @ (v.co + Vector((0, 0, L / 2))) + p
        if lvl < 3:
            e = p + d * L
            for _ in range(2 if lvl else 3):
                nd = (d + Vector((r.uniform(-0.9, 0.9), r.uniform(-0.9, 0.9), r.uniform(-0.1, 0.5)))).normalized()
                limb(e, nd, L * 0.62, rad * 0.55, lvl + 1)
    limb(Vector((0, 0, 0)), Vector((r.uniform(-0.1, 0.1), r.uniform(-0.1, 0.1), 1)).normalized(), 6, 0.55, 0)
    me = bpy.data.meshes.new(f'dead{k}'); bm.to_mesh(me); bm.free(); me.materials.append(M('#1E1B19', 0.95)); return me
def inst(me, loc, s=1.0, rz=None):
    ob = link(bpy.data.objects.new('tree', me), None, loc); ob.scale = (s,) * 3; ob.rotation_euler = (0, 0, R(rz if rz is not None else rnd.uniform(0, 360))); return ob

KEEP_CLEAR = [((-46, 60), (-7, 7)), ((-60, 44), (-48, 30)), ((15, 110), (-46, -10)), ((-44, 44), (-28, 26)), ((-110, -46), (-5, 6))]   # street, village, chase corridor
def clear(x, y):
    for (x0, x1), (y0, y1) in KEEP_CLEAR:
        if x0 <= x <= x1 and y0 <= y <= y1: return False
    return True
def build_forest():
    for k in range(5): PINE_ME.append(make_pine_mesh(k)); DEAD_ME.append(make_dead_mesh(k))
    pts = []
    for _ in range(1400):
        x, y = rnd.uniform(-150, 300), rnd.uniform(-150, 115)
        if not clear(x, y): continue
        if 70 < x < 100 and abs(y - HILL.y) < 26: continue        # hill top stays bare
        if x > 104 and (x - 104) < 25 and abs(y - HILL.y) < 40: continue
        if any((x - a) ** 2 + (y - b) ** 2 < 14 for a, b in pts[-40:]): continue
        pts.append((x, y))
    for i, (x, y) in enumerate(pts):
        z = H(x, y)
        if i % 5 == 0: inst(DEAD_ME[i % 5], (x, y, z - 0.3), rnd.uniform(0.8, 1.4))
        else: inst(PINE_ME[i % 5], (x, y, z - 0.5), rnd.uniform(0.9, 1.7))
    # a few dead trees inside the corridor for atmosphere (behind the path)
    for x, y in ((38, -32), (50, -38), (62, -15), (70, -36), (-52, -10), (-55, 12), (78, -40)):
        inst(DEAD_ME[(x + y) % 5], (x, y, H(x, y) - 0.3), 1.3)

def graveyard():
    gm = M('#6A6864', 0.9)
    r = random.Random(4)
    for i in range(30):
        x = 50 + (i % 6) * 3.2 + r.uniform(-0.4, 0.4); y = -34 + (i // 6) * 4.0 + (2.5 if i // 6 >= 2 else 0)
        if abs(y - (-26)) < 2.4: continue            # path through the middle
        z = H(x, y); k = i % 3
        if k == 0:
            t = box('tomb', (1.6, 0.4, 2.2), (x, y, z + 1.0), gm, bevel=0.15)
        elif k == 1:
            t = box('cross', (0.35, 0.35, 2.8), (x, y, z + 1.4), gm); box('crossb', (1.5, 0.35, 0.35), (x, y, z + 2.1), gm)
        else:
            t = box('tomb', (1.4, 0.4, 1.6), (x, y, z + 0.7), gm, bevel=0.3)
        t.rotation_euler = (R(r.uniform(-8, 8)), R(r.uniform(-8, 8)), R(r.uniform(-5, 5)))
    for x in range(48, 70, 2):
        for y in (-37, -16):
            box('fence', (0.12, 0.12, 2.4), (x, y, H(x, y) + 1.2), IRON)
        box('rail', (2, 0.1, 0.1), (x + 1, -37, H(x, -37) + 2.0), IRON); box('rail', (2, 0.1, 0.1), (x + 1, -16, H(x, -16) + 2.0), IRON)

def old_well(x, y):
    z = H(x, y)
    prim('cylinder', STONE, (x, y, z + 1.2), (2.0, 2.0, 1.2), vertices=12)
    prim('cylinder', BLACK, (x, y, z + 2.42), (1.6, 1.6, 0.02), vertices=12)
    for k in (-1, 1): box('wellpost', (0.4, 0.4, 4.2), (x + k * 1.9, y, z + 3.2), BEAM)
    box('wellbeam', (4.4, 0.4, 0.4), (x, y, z + 5.2), BEAM)
    prism('wellroof', 5.4, 3.4, 1.6, Mroof('#33282A'), (x, y, z + 5.3))
    box('bucket', (0.8, 0.8, 0.8), (x + 0.3, y, z + 3.6), PLANK)

def chapel_ruin():
    # ruined chapel on the north side of the hilltop; cliff edge to the east
    cx, cy = 89, -13
    z = H(cx, cy)
    for dx, dy, sx, sy, sz in ((0, -4, 10, 1.2, 9), (-5, 0, 1.2, 9, 12), (5, 0, 1.2, 9, 6), (0, 4, 10, 1.2, 4)):
        box('ruin', (sx, sy, sz), (cx + dx, cy + dy, z + sz / 2 - 0.5), STONE)
    box('arch', (2.6, 1.3, 0.8), (cx - 5, cy, z + 12), STONE)
    box('crossT', (0.5, 0.5, 3.2), (cx - 5, cy, z + 13.8), IRON); box('crossTb', (0.5, 1.8, 0.5), (cx - 5, cy, z + 14.4), IRON)
    # old fence posts at the cliff edge
    for y in range(-34, -12, 3):
        box('edgepost', (0.4, 0.4, 2.0), (CLIFF_X - 1.2, y, H(CLIFF_X - 1.2, y) + 0.7), BEAM).rotation_euler = (R(rnd.uniform(-15, 15)), R(rnd.uniform(-15, 15)), 0)

FINN_HOUSE = dict(x0=20, x1=34, y0=-20, y1=-8)
PIPLOC = (21.8, -12.3, 2.12); TEDLOC = (21.8, -11.2, 2.6); TEDROT = (-75, 0, 0); PIPBLANKET = (21.8, -11.9, 1.85)
def finn_house():
    """hollow house so we can film inside. front (north) wall at y=-8, back (south) wall at y=-20"""
    x0, x1, y0, y1 = 20, 34, -20, -8; h = 8.5; t = 0.5; xm = (x0 + x1) / 2
    wall = M('#B3A78D', 0.95); inner = M('#6E5A44', 0.95)
    # front wall with window opening (x 22.8..25.2, z 3.6..6.2) and door opening (x 29.2..31.8, z 0..6)
    def wall_x(y, holes):
        segs = [(x0, x1)]
        cuts = sorted(holes)
        xs = [x0] + [v for h_ in cuts for v in h_[:2]] + [x1]
        for i in range(0, len(xs), 2):
            a, b = xs[i], xs[i + 1]
            if b - a > 0.01: box('fw', (b - a, t, h), ((a + b) / 2, y, h / 2), wall)
        for a, b, z0, z1 in cuts:
            if z0 > 0: box('fw', (b - a, t, z0), ((a + b) / 2, y, z0 / 2), wall)
            box('fw', (b - a, t, h - z1), ((a + b) / 2, y, (h + z1) / 2), wall)
    wall_x(y1, [(22.8, 25.2, 3.6, 6.2), (29.2, 31.8, 0, 6.0)])
    wall_x(y0, [(25.5, 28.1, 0, 6.0)])
    box('sw', (t, y1 - y0, h), (x0, (y0 + y1) / 2, h / 2), wall); box('ew', (t, y1 - y0, h), (x1, (y0 + y1) / 2, h / 2), wall)
    for xx in (x0, x1, xm): box('beam', (0.5, 0.6, h), (xx, y1 + 0.1, h / 2), BEAM); box('beam', (0.5, 0.6, h), (xx, y0 - 0.1, h / 2), BEAM)
    for zz in (0.3, h - 0.2): box('beamh', (x1 - x0 + 0.4, 0.6, 0.4), (xm, y1 + 0.1, zz), BEAM); box('beamh', (x1 - x0 + 0.4, 0.6, 0.4), (xm, y0 - 0.1, zz), BEAM)
    box('ceil', (x1 - x0, y1 - y0, 0.3), (xm, (y0 + y1) / 2, h), inner)
    prism('roof', x1 - x0 + 1.6, y1 - y0 + 2.2, 6.5, Mroof('#3A2A26'), (xm, (y0 + y1) / 2, h + 0.1))
    box('chimney', (1.6, 1.6, 6), (x1 - 1.5, -16, h + 4), STONE)
    box('floor', (x1 - x0, y1 - y0, 0.3), (xm, (y0 + y1) / 2, 0.15), FLOOR)
    for xx in (x0 + 0.3, x1 - 0.3):
        box('inbeam', (0.3, y1 - y0, 0.4), (xx, (y0 + y1) / 2, h - 0.5), BEAM)
    for yy in (-11, -14, -17): box('rafter', (x1 - x0, 0.4, 0.5), (xm, yy, h - 0.4), BEAM)
    # inside: window glass (dark), front door + handle, back door
    D = {}
    D['frontdoor'] = empty('fdpiv', None, (29.2, y1, 0.3))
    box('fdoor', (2.6, 0.25, 5.6), (1.3, 0, 2.8), DOORW, D['frontdoor'], bevel=0.04)
    hp = empty('handlepiv', D['frontdoor'], (2.15, -0.3, 2.9)); D['handle'] = hp
    box('handle', (0.7, 0.14, 0.16), (-0.3, 0, 0), M('#8A7A55', 0.3, 0.9), hp); box('handleb', (0.3, 0.1, 0.5), (0, 0.1, 0), IRON, hp)
    D['backdoor'] = empty('bdpiv', None, (25.5, y0, 0.3))
    box('bdoor', (2.6, 0.25, 5.6), (1.3, 0, 2.8), DOORW, D['backdoor'], bevel=0.04)
    D['boards'] = boards(24.0, y1, 1, 4.9, gap=True)
    # inside light strip through the crack (thin emissive sliver on the floor)
    # furniture
    bedm = Mc('#3B4A6B', 0.9, 0.2, 30, name='blanket'); sheet = M('#CFC8B8', 0.9); wood = Mwood('#5A3E28', 0.3, 'furn')
    box('pipbed', (2.6, 4.6, 1.0), (21.8, -10.6, 0.8), wood); box('pipmat', (2.4, 4.4, 0.5), (21.8, -10.6, 1.5), sheet)
    box('pipheadb', (2.6, 0.3, 2.6), (21.8, -8.45, 1.6), wood)
    D['pipblanket'] = box('pipblanket', (2.5, 2.6, 0.25), PIPBLANKET, M('#B04A6A', 0.95), bevel=0.08)
    box('finnbed', (2.6, 4.6, 1.0), (21.8, -16.6, 0.8), wood); box('finnmat', (2.4, 4.4, 0.5), (21.8, -16.6, 1.5), sheet)
    D['finnblanket'] = box('finnblanket', (2.5, 2.8, 0.25), (21.8, -17.4, 1.85), bedm, bevel=0.08)
    box('table', (4, 2.6, 0.25), (29.5, -15, 3.0), wood)
    for dx in (-1.7, 1.7):
        for dy in (-1.1, 1.1): box('tleg', (0.25, 0.25, 2.9), (29.5 + dx, -15 + dy, 1.5), wood)
    for dx in (-2.8, 2.8): box('stool', (1.2, 1.2, 1.6), (29.5 + dx, -15, 1.1), wood)
    box('fireplace', (1.2, 4, 5), (33.2, -16, 2.5), STONE); box('fireh', (0.5, 2.4, 2.4), (32.6, -16, 1.5), BLACK)
    box('shelf', (0.6, 3.5, 0.2), (33.4, -11.5, 5), wood)
    for k in range(4): box('jar', (0.4, 0.4, 0.7), (33.4, -12.8 + k * 0.8, 5.45), M(['#6B4E2E', '#4C5B3A', '#7A3B2E', '#5A5A6E'][k], 0.4))
    D['floorboard'] = empty('fbpiv', None, (28.0, -17.5, 0.32))
    box('fboard', (3.0, 0.9, 0.12), (1.5, 0, 0), FLOOR, D['floorboard'])
    box('hole', (3.0, 0.9, 0.05), (29.5, -17.5, 0.29), BLACK)
    lamp_ = box('oillamp', (0.5, 0.5, 0.8), (29.5, -15, 3.55), M('#FFC680', 0.2, emit=6.0))
    ld = bpy.data.lights.new('oil', 'POINT'); ld.color = lin('#FFB060'); ld.shadow_soft_size = 0.3
    D['oil'] = link(bpy.data.objects.new('oil', ld), None, (29.5, -15, 4.2)); D['oil_ob'] = lamp_
    # cold moon fill inside + sliver of red moonlight through the crack
    fd = bpy.data.lights.new('roomfill', 'AREA'); fd.size = 8; fd.color = lin('#4A5A8A')
    D['fill'] = link(bpy.data.objects.new('roomfill', fd), None, (27, -14, 7.8))
    sd = bpy.data.lights.new('crack', 'SPOT'); sd.spot_size = R(30); sd.color = lin('#FF5A4A'); sd.shadow_soft_size = 0.05
    D['crack'] = link(bpy.data.objects.new('crack', sd), None, (24, -5.5, 5.4)); D['crack'].rotation_euler = (R(-80), 0, R(180))
    # house front: its own lit window (for the lights-out shot) seen from the street
    m = win_mat(99); D['frontglass'] = box('fglass', (2.4, 0.06, 2.6), (24, y1 + 0.05, 4.9), m); WINDOWS.append((m, 26.5))
    D['frontglass_m'] = m
    box('fdoorout', (2.6, 0.2, 0.2), (30.5, y1 + 0.3, 6.1), BEAM)
    return D

# ---------------------------------------------------------------- sky, moon, sun, fog
def build_world():
    w = bpy.data.worlds.new('W'); scene.world = w; w.use_nodes = True
    nt = w.node_tree; n, l = nt.nodes, nt.links
    for x in list(n): n.remove(x)
    out = n.new('ShaderNodeOutputWorld'); bg = n.new('ShaderNodeBackground')
    tc = n.new('ShaderNodeTexCoord'); sep = n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Generated'], sep.inputs[0])
    hor = n.new('ShaderNodeRGB'); zen = n.new('ShaderNodeRGB')
    mr = n.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.49; mr.inputs['From Max'].default_value = 0.8; l.new(sep.outputs['Z'], mr.inputs['Value'])
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; l.new(mr.outputs['Result'], mx.inputs[0]); l.new(hor.outputs[0], mx.inputs[6]); l.new(zen.outputs[0], mx.inputs[7])
    vor = n.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 300; l.new(tc.outputs['Generated'], vor.inputs['Vector'])
    st = n.new('ShaderNodeMath'); st.operation = 'LESS_THAN'; st.inputs[1].default_value = 0.03; l.new(vor.outputs['Distance'], st.inputs[0])
    starv = n.new('ShaderNodeValue'); starv.outputs[0].default_value = 1.0
    sm = n.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; l.new(st.outputs[0], sm.inputs[0]); l.new(starv.outputs[0], sm.inputs[1])
    up = n.new('ShaderNodeMath'); up.operation = 'MULTIPLY'; l.new(sm.outputs[0], up.inputs[0]); l.new(mr.outputs['Result'], up.inputs[1])
    add = n.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'; add.inputs[0].default_value = 1.0
    l.new(mx.outputs[2], add.inputs[6]); l.new(up.outputs[0], add.inputs[7])
    l.new(add.outputs[2], bg.inputs['Color']); l.new(bg.outputs[0], out.inputs['Surface'])
    return dict(hor=hor, zen=zen, stars=starv, bg=bg)
WD = build_world()
sun_d = bpy.data.lights.new('moonlight', 'SUN'); SUN = link(bpy.data.objects.new('moonlight', sun_d)); sun_d.angle = R(2)
rim_d = bpy.data.lights.new('rim', 'SUN'); RIM = link(bpy.data.objects.new('rim', rim_d)); rim_d.use_shadow = False
MOON_M = M('#FFE8E0', 0.5, name='moon'); bsdf(MOON_M).inputs['Emission Strength'].default_value = 8
MOON = prim('uv_sphere', MOON_M, STORE, (40, 40, 40), segments=32, ring_count=16, smooth=True)
SUNDISC_M = M('#FFD27A', 0.5, name='sundisc'); bsdf(SUNDISC_M).inputs['Emission Strength'].default_value = 30
SUNDISC = prim('uv_sphere', SUNDISC_M, STORE, (60, 60, 60), segments=32, ring_count=16, smooth=True)

def moon_key(f, cam_loc, look, dx=0.0, dz=0.0, size=40):
    moon_at(cam_loc, look, dx=dx, dz=dz, size=size); MOON.keyframe_insert('location', frame=f); MOON.keyframe_insert('scale', frame=f)
def moon_at(cam_loc, look, dist=1400, dx=0.0, dz=0.0, size=40):
    """place the moon behind the subject from this camera (dx/dz: offset in screen units of dist)"""
    d = (Vector(look) - Vector(cam_loc)).normalized(); rt = d.cross(Vector((0, 0, 1))).normalized(); upv = rt.cross(d)
    MOON.location = Vector(cam_loc) + d * dist + rt * dx * dist + upv * dz * dist; MOON.scale = (size,) * 3

FOG_M = None
def build_fog():
    global FOG_M
    m, nt, b = _new('fogmat'); co = _coord(nt)
    mp = nt.nodes.new('ShaderNodeMapping'); nt.links.new(co, mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.04; nz.inputs['Detail'].default_value = 3; nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    a = _ramp(nt, nz.outputs['Fac'], '#000000', '#FFFFFF', 0.42, 0.75)
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.55
    sepc = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(a, sepc.inputs[0]); nt.links.new(sepc.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], b.inputs['Alpha'])
    b.inputs['Base Color'].default_value = rgb('#9AA3C8'); b.inputs['Roughness'].default_value = 1.0
    b.inputs['Emission Color'].default_value = rgb('#6A72A0'); b.inputs['Emission Strength'].default_value = 0.08
    try: m.surface_render_method = 'BLENDED'
    except Exception: pass
    m.use_backface_culling = False
    FOG_M = m; FOG_M['map'] = mp.name
    root = empty('fog', None, (0, 0, 0)); planes = []
    for i, z in enumerate((0.4, 1.3, 2.3)):
        me = bpy.data.meshes.new('fogp'); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1)
        bm.to_mesh(me); bm.free()
        p = link(bpy.data.objects.new('fogp', me), root, (0, 0, z)); p.scale = (60, 40, 1); p.data.materials.append(m); planes.append(p)
    return root
def fog_map(): return FOG_M.node_tree.nodes[FOG_M['map']]

# ---------------------------------------------------------------- characters
ALL = []; ACT = {}
FINN = avatar('finn', skin='#F2C29B', shirt='#3E7D45', pants='#2B2F3A', shoes='#4A3424', hair='#5A3A1E', hairstyle='spiky', top='hoodie',
              exprs=('worried', 'scared', 'terrified', 'determined', 'surprised', 'shock', 'relief', 'happy', 'smile', 'cheer', 'sleep', 'sad'))
PIP = avatar('pip', skin='#F7D1B5', shirt='#E58FB0', pants='#E58FB0', shoes='#F2E6EA', hair='#C9762E', hairstyle='twins', top='onesie', scale=0.68,
             exprs=('sleep', 'smile', 'happy', 'creepy', 'baby', 'surprised'))
DAD = avatar('dad', skin='#E0AC69', shirt='#8E2F2F', pants='#3B3B3B', shoes='#2A1E14', hair='#3B2A1A', hairstyle='short', top='jacket',
             exprs=('determined', 'worried', 'smile', 'scared', 'cheer', 'happy'))
box('beard', (1.3, 0.3, 0.7), (0, -0.55, 0.15), M('#3B2A1A', 0.8), DAD['neck'], bevel=0.15)
GRAN = avatar('gran', skin='#F2C29B', shirt='#5E3A80', pants='#3A3046', shoes='#2A1E14', hair='#E6E6E6', hairstyle='bun', top='jacket', scale=0.92,
              acc='glasses', exprs=('worried', 'smile', 'scared', 'cheer', 'happy'))
FOLK = []
SH_ = ['#6B3A2A', '#3E4A5C', '#5C5A3A', '#4A2E3E', '#7A5A3A', '#2E4A3E', '#6A6A6A', '#5A3A5A', '#3A3A5C', '#7A3A2E', '#4E5B31', '#5D4037']
PA_ = ['#2A2622', '#30302A', '#3B2E22', '#262A30']
HA_ = [('short', '#2B1B10'), ('long', '#8A6A40'), ('bun', '#1C1C1C'), ('curly', '#3E2723'), ('short', '#8A3A20'), ('long', '#111111'), ('spiky', '#6B3E26'), ('bald', '#000000')]
SK_ = ['#F2C29B', '#C68A5E', '#8D5524', '#F7D1B5', '#E0AC69', '#B97A50']
for i in range(int(os.environ.get('LN_FOLK', '22'))):
    hs, hc = HA_[i % len(HA_)]
    FOLK.append(avatar(f'f{i}', skin=SK_[(i * 5) % 6], shirt=SH_[(i * 7) % 12], pants=PA_[i % 4], shoes='#2A1E14', hair=hc, hairstyle=hs,
                       top=['jacket', 'tee', 'hoodie', 'jacket'][i % 4], sleeve='long', scale=1.0 if i % 5 else 0.75,
                       exprs=('worried', 'scared', 'smile', 'cheer', 'happy', 'surprised')))

# ---- the Lantern Man (same joint names as the avatars, so pose() works)
def lantern_man():
    skin = M('#2A2630', 0.7); cloak = Mc('#19161F', 0.95, 0.3, 8, name='cloak'); mask = M('#E8E2D6', 0.35, name='mask')
    bsdf(mask).inputs['Emission Strength'].default_value = 0.12
    ant = M('#2B231E', 0.8)
    root = empty('lm', None, STORE); hip = empty('lm_hip', root, (0, 0, 2.6)); body = empty('lm_body', hip, (0, 0, 0))
    box('lt', (0.9, 0.55, 1.2), (0, 0, 0.5), skin, body, bevel=0.1)
    box('ut', (1.15, 0.6, 2.4), (0, 0, 2.2), skin, body, bevel=0.12)
    # tattered cloak: strips from the shoulders down past the knees
    r = random.Random(3)
    for k in range(14):
        a = k / 14 * 2 * math.pi; L = r.uniform(3.6, 5.2)
        s_ = box('cl', (0.62, 0.12, L), (0, 0, 0), cloak, body)
        s_.location = (0.78 * math.sin(a), 0.52 * math.cos(a), 3.35 - L / 2); s_.rotation_euler = (R(-8 * math.cos(a)), R(8 * math.sin(a)), -a)
    box('collar', (1.9, 1.3, 0.5), (0, 0.05, 3.4), cloak, body, bevel=0.2)
    neck = empty('lm_neck', body, (0, 0, 3.5))
    box('nk', (0.28, 0.28, 0.9), (0, 0, 0.4), skin, neck)
    prim('uv_sphere', mask, (0, -0.05, 1.45), (0.62, 0.55, 0.85), parent=neck, segments=32, ring_count=16, smooth=True)
    def antler(side):
        def br(p, d, L, rad, lvl):
            c_ = prim('cylinder', ant, (0, 0, 0), (rad, rad, L / 2), parent=neck, vertices=6)
            q = Vector((0, 0, 1)).rotation_difference(d); c_.rotation_mode = 'QUATERNION'; c_.rotation_quaternion = q
            c_.location = p + d * L / 2
            if lvl < 3:
                e = p + d * L
                br(e, (d + Vector((side * 0.5, 0, 0.6))).normalized(), L * 0.7, rad * 0.7, lvl + 1)
                br(e, (d + Vector((side * -0.2, r.uniform(-0.4, 0.4), 0.9))).normalized(), L * 0.55, rad * 0.65, lvl + 1)
        br(Vector((side * 0.35, 0, 2.0)), Vector((side * 0.8, 0, 0.6)).normalized(), 1.3, 0.11, 0)
    antler(1); antler(-1)
    rd_ = bpy.data.lights.new('lmrim', 'POINT'); rd_.color = lin('#8C9CFF'); rd_.energy = 350; rd_.shadow_soft_size = 0.5
    link(bpy.data.objects.new('lmrim', rd_), neck, (0, 2.4, 1.0))
    shp, elb = {}, {}
    for s, side in ((-1, 'R'), (1, 'L')):
        sp_ = empty(f'lm_sh{side}', body, (s * 0.85, 0, 3.15)); shp[side] = sp_
        box('ua', (0.34, 0.34, 2.0), (0, 0, -1.0), skin, sp_, bevel=0.06)
        el = empty(f'lm_el{side}', sp_, (0, 0, -2.0)); elb[side] = el
        box('la', (0.3, 0.3, 1.9), (0, 0, -0.95), skin, el, bevel=0.06)
        box('palm', (0.45, 0.25, 0.4), (0, 0, -2.0), skin, el, bevel=0.05)
        for k in (-1, 0, 1):
            f_ = box('claw', (0.08, 0.08, 1.0), (k * 0.15, -0.05, -2.6), M('#0A0A0A', 0.3), el); f_.rotation_euler = (R(-10), R(k * 8), 0)
    hp_, kn = {}, {}
    for s, side in ((-1, 'R'), (1, 'L')):
        h_ = empty(f'lm_hip{side}', hip, (s * 0.35, 0, 0)); hp_[side] = h_
        box('ul', (0.42, 0.42, 1.3), (0, 0, -0.65), skin, h_, bevel=0.05)
        k_ = empty(f'lm_kn{side}', h_, (0, 0, -1.3)); kn[side] = k_
        box('ll', (0.38, 0.38, 1.25), (0, 0, -0.62), skin, k_, bevel=0.05)
        box('foot', (0.5, 0.9, 0.22), (0, -0.25, -1.2), skin, k_, bevel=0.05)
        for k in (-1, 0, 1):
            cl = box('toe', (0.09, 0.6, 0.1), (k * 0.16, -0.95, -1.27), M('#0A0A0A', 0.3), k_); cl.rotation_euler = (R(12), 0, R(k * 10))
    # lantern on a crooked staff, held in the right hand
    staff = empty('lm_staff', elb['R'], (0, -0.1, -2.05))
    box('staff', (0.14, 0.14, 4.4), (0, 0, 0.6), M('#2A1F18', 0.9), staff).rotation_euler = (R(4), 0, 0)
    box('hook', (0.12, 1.1, 0.12), (0, -0.5, 2.8), M('#2A1F18', 0.9), staff)
    lan = empty('lm_lantern', staff, (0, -1.0, 2.1))
    glass = M('#C8FF8A', 0.2, name='lglass'); b_ = bsdf(glass); b_.inputs['Emission Color'].default_value = rgb('#B6FF6A'); b_.inputs['Emission Strength'].default_value = 5
    box('lg', (0.55, 0.55, 0.75), (0, 0, 0), glass, lan)
    for dx in (-0.3, 0.3):
        for dy in (-0.3, 0.3): box('lc', (0.07, 0.07, 0.85), (dx, dy, 0), IRON, lan)
    box('ltop', (0.75, 0.75, 0.12), (0, 0, 0.45), IRON, lan); box('lbot', (0.75, 0.75, 0.12), (0, 0, -0.45), IRON, lan)
    prim('cone', IRON, (0, 0, 0.7), (0.4, 0.4, 0.3), parent=lan, vertices=4, rot=(0, 0, 45))
    box('chain', (0.05, 0.05, 0.6), (0, 0, 0.95), IRON, lan)
    ld = bpy.data.lights.new('lanternlight', 'POINT'); ld.color = lin('#A8FF60'); ld.energy = 900; ld.shadow_soft_size = 0.3
    LL = link(bpy.data.objects.new('lanternlight', ld), lan, (0, 0, 0))
    root.scale = (1.85,) * 3
    A = dict(root=root, hip=hip, body=body, neck=neck, faces={}, sh=shp, el=elb, hp=hp_, kn=kn, name='lm', scale=1.85, lantern=lan, light=LL, glass=glass, staff=staff, hipz=2.6)
    return A
LM = lantern_man()

def teddy():
    fur = Mc('#8A5A34', 0.95, 0.4, 40, name='fur'); light = M('#FFE9A8', 0.4, name='teddyglow'); eye = M('#0A0A0A', 0.2, name='teddyeye')
    bsdf(light).inputs['Emission Color'].default_value = rgb('#FFD98A')
    bsdf(eye).inputs['Emission Color'].default_value = rgb('#FF1A1A')
    T = empty('teddy', None, STORE)
    prim('uv_sphere', fur, (0, 0, 0.45), (0.42, 0.36, 0.5), parent=T, segments=20, ring_count=10, smooth=True)
    prim('uv_sphere', fur, (0, 0, 1.15), (0.36, 0.34, 0.33), parent=T, segments=20, ring_count=10, smooth=True)
    for s in (-1, 1):
        prim('uv_sphere', fur, (s * 0.27, 0.02, 1.43), (0.13, 0.08, 0.13), parent=T, segments=12, ring_count=6, smooth=True)
        prim('uv_sphere', fur, (s * 0.42, -0.05, 0.6), (0.13, 0.13, 0.26), parent=T, rot=(0, s * -30, 0), segments=12, ring_count=6, smooth=True)
        prim('uv_sphere', fur, (s * 0.22, -0.12, 0.05), (0.15, 0.2, 0.13), parent=T, segments=12, ring_count=6, smooth=True)
        prim('uv_sphere', eye, (s * 0.12, -0.3, 1.2), (0.05, 0.03, 0.05), parent=T, segments=10, ring_count=6, smooth=True)
    prim('uv_sphere', M('#C9A27A', 0.9), (0, -0.3, 1.08), (0.13, 0.08, 0.1), parent=T, segments=12, ring_count=6, smooth=True)
    prim('uv_sphere', light, (0, -0.31, 0.45), (0.22, 0.06, 0.24), parent=T, segments=16, ring_count=8, smooth=True)
    ld = bpy.data.lights.new('teddylight', 'POINT'); ld.color = lin('#FFD58A'); ld.energy = 0; ld.shadow_soft_size = 0.2
    TL_ = link(bpy.data.objects.new('teddylight', ld), T, (0, -0.6, 0.5))
    return dict(root=T, glow=light, eye=eye, light=TL_)
TED = teddy()
def ted_glow(f, v, eye=0.0):
    bsdf(TED['glow']).inputs['Emission Strength'].default_value = v * 12; bsdf(TED['glow']).inputs['Emission Strength'].keyframe_insert('default_value', frame=f)
    TED['light'].data.energy = v * 160; TED['light'].data.keyframe_insert('energy', frame=f)
    bsdf(TED['eye']).inputs['Emission Strength'].default_value = eye * 25; bsdf(TED['eye']).inputs['Emission Strength'].keyframe_insert('default_value', frame=f)
def ted_hold(A, f=None, loc=(0, -0.45, -1.2), rot=(0, 0, 0)):
    T = TED['root']; T.parent = A['el']['R']; T.matrix_parent_inverse.identity(); T.location = loc; T.rotation_euler = [R(a) for a in rot]
    T.scale = (1 / A['scale'],) * 3
def ted_free(loc, rot=(0, 0, 0), s=0.68):
    T = TED['root']; T.parent = None; T.location = loc; T.rotation_euler = [R(a) for a in rot]; T.scale = (s,) * 3

PLANK_POOL = [box('carryplank', (0.4, 0.25, 4.2), (0, 0, 0), PLANK) for _ in range(8)]
HAMMER = empty('hammer', None, STORE)
box('hh', (0.18, 0.18, 1.3), (0, 0, 0.3), M('#5A3E28', 0.6), HAMMER); box('hhead', (0.6, 0.3, 0.3), (0, 0, 0.95), IRON, HAMMER)
CANDLES = [prim('cylinder', M('#EDE3C8', 0.5), STORE, (0.12, 0.12, 0.45), vertices=10) for _ in range(4)]
BLANKET = box('throwblanket', (2.8, 2.4, 0.2), (0, 0, 0), M('#3B4A6B', 0.95), None, STORE, bevel=0.1)
SHOE = box('lostshoe', (0.95, 1.12, 0.3), (0, 0, 0), M('#7A3A2E', 0.5), None, STORE, bevel=0.1)
LOSTLAMP = empty('lostlamp', None, STORE)
box('ll1', (0.5, 0.5, 0.7), (0, 0, 0), M('#3A2A1A', 0.5, 0.6), LOSTLAMP); box('ll2', (0.36, 0.36, 0.5), (0, 0, 0), M('#222222', 0.1, alpha=0.6), LOSTLAMP)
CUBES = [box('ash', (0.55, 0.55, 0.55), (0, 0, 0), M('#0B0A0E', 0.8), None, STORE) for _ in range(70)]
EMBER = M('#FF8A3A', 0.5, emit=6.0)
for i in range(0, 70, 5): CUBES[i].data = CUBES[i].data.copy(); CUBES[i].data.materials[0] = EMBER

# ---------------------------------------------------------------- build the map
build_terrain()
for x0, x1 in ((-46, 60),):
    box('street', (x1 - x0, 10, 0.25), ((x0 + x1) / 2, 0, 0.1), COBBLE)
box('plaza', (20, 8, 0.24), (0, 7, 0.1), COBBLE)
box('backpath', (60, 3.2, 0.06), (52, -26, 0.03), Mdirt())
HOUSES = []
for i, x in enumerate((-36, -24, -12, 12, 24, 36, 48)): HOUSES.append(('N', x, cottage(x, 14, -1, 11 + (i % 3), 10, 8.5 + (i % 2) * 2.5, seed=i)))
for i, x in enumerate((-36, -24, -12, 0, 11)): HOUSES.append(('S', x, cottage(x, -14, 1, 11 + (i % 2), 10, 8.5 + ((i + 1) % 2) * 2.5, seed=10 + i)))
FH = finn_house()
for x in (40, 50):
    HOUSES.append(('S', x, cottage(x + 2, -14, 1, 10, 10, 8.5, seed=30 + x)))
BELL = bell_tower(0, 16)
gate(-46)
build_forest(); graveyard(); old_well(42, -24); chapel_ruin()
FOG = build_fog()
def trophy_tree(x, y):
    inst(DEAD_ME[2], (x, y, -0.3), 1.7, rz=40)
    dm = M('#5A5040', 0.3, name='deadglass'); bsdf(dm).inputs['Emission Strength'].default_value = 2.5
    for k, (dx, dy, z) in enumerate(((-1.6, 0.4, 7.4), (1.2, -0.8, 8.2), (2.4, 0.6, 6.6), (-2.6, -0.6, 8.8), (0.4, 1.4, 9.6), (-0.6, -1.6, 6.2))):
        box('tchain', (0.05, 0.05, 1.6), (x + dx, y + dy, z + 0.9), IRON)
        box('tlan', (0.5, 0.5, 0.7), (x + dx, y + dy, z), dm); box('tlantop', (0.65, 0.65, 0.12), (x + dx, y + dy, z + 0.4), IRON)
        box('tlanbot', (0.65, 0.65, 0.12), (x + dx, y + dy, z - 0.4), IRON)
trophy_tree(-62, -4)
# lamp posts (unlit at night: lights out)
for x in (-30, -6, 18, 42):
    box('post', (0.3, 0.3, 7), (x, -4.6, 3.5), IRON); box('lampbox', (0.8, 0.8, 1.0), (x, -4.6, 7.3), M('#2A2A2A', 0.3, alpha=0.8))

# ---------------------------------------------------------------- times of day
def set_time(t):
    vs = scene.view_settings
    WD['stars'].outputs[0].default_value = 1.0 if t == 'night' else 0.0
    oil = FH['oil'].data; bsdf(FH['oil_ob'].data.materials[0]).inputs['Emission Strength'].default_value = 0
    oil.energy = 0; FH['fill'].data.energy = 0; FH['crack'].data.energy = 0
    LM['light'].data.energy = 900
    SUNDISC.location = STORE; MOON.location = STORE
    FH['frontglass'].hide_render = t in ('inside', 'dusk_in')
    if t in ('night', 'inside'):
        WD['hor'].outputs[0].default_value = rgb('#2A1830'); WD['zen'].outputs[0].default_value = rgb('#04050E'); WD['bg'].inputs['Strength'].default_value = 1.0
        sun_d.energy = 0.6; sun_d.color = lin('#E2707A'); SUN.rotation_euler = (R(55), 0, R(160))
        rim_d.energy = 1.0; rim_d.color = lin('#6A7CFF'); RIM.rotation_euler = (R(65), 0, R(-20))
        vs.exposure = 0.9
        FH['fill'].data.energy = 180 if t == 'inside' else 0; FH['crack'].data.energy = 1800 if t == 'inside' else 0
        fog_set('#1C1D33', 0.7, 12, 170)
    elif t == 'dusk':
        WD['hor'].outputs[0].default_value = rgb('#E0703A'); WD['zen'].outputs[0].default_value = rgb('#2A2350'); WD['bg'].inputs['Strength'].default_value = 1.0
        sun_d.energy = 3.0; sun_d.color = lin('#FF9A55'); SUN.rotation_euler = (R(78), 0, R(-95))
        rim_d.energy = 0.8; rim_d.color = lin('#7A6AD0'); RIM.rotation_euler = (R(60), 0, R(90))
        vs.exposure = 0.3; fog_set('#7A4A50', 0.35, 30, 260)
    elif t == 'dusk_in':
        set_time('inside'); oil.energy = 220; bsdf(FH['oil_ob'].data.materials[0]).inputs['Emission Strength'].default_value = 6; FH['crack'].data.energy = 0
        FH['fill'].data.energy = 120; FH['fill'].data.color = lin('#C08060'); return
    elif t == 'morning':
        WD['hor'].outputs[0].default_value = rgb('#FFD2A0'); WD['zen'].outputs[0].default_value = rgb('#5C93D8'); WD['bg'].inputs['Strength'].default_value = 1.0
        sun_d.energy = 4.2; sun_d.color = lin('#FFD7A8'); SUN.rotation_euler = (R(68), 0, R(70))
        rim_d.energy = 1.0; rim_d.color = lin('#BFD8FF'); RIM.rotation_euler = (R(60), 0, R(200))
        vs.exposure = 0.25; fog_set('#D8C8B8', 0.3, 40, 300)
        for m, _ in WINDOWS: bsdf(m).inputs['Emission Strength'].default_value = 0
    if t != 'inside': FH['fill'].data.color = lin('#4A5A8A')
    else: FH['fill'].data.color = lin('#4A5A8A')

def lights_out(all_off=True):
    for m, _ in WINDOWS: bsdf(m).inputs['Emission Strength'].default_value = 0.0 if all_off else 3.0

# ---------------------------------------------------------------- render setup + compositor (mist fog, glow)
COMP = {}
def setup_render(samples):
    r = scene.render; r.engine = 'BLENDER_EEVEE'
    r.resolution_x, r.resolution_y = 720, 1280; r.fps = FPS
    r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 92
    r.resolution_percentage = int(os.environ.get('BN_PCT', '100'))
    scene.eevee.taa_render_samples = samples
    for k, v in (('use_raytracing', True), ('ray_tracing_method', 'SCREEN'), ('use_shadows', True), ('shadow_ray_count', 2), ('shadow_step_count', 8),
                 ('use_fast_gi', True), ('fast_gi_method', 'GLOBAL_ILLUMINATION'), ('fast_gi_distance', 6.0)):
        try: setattr(scene.eevee, k, v)
        except Exception as ex: print('eevee skip', k, ex)
    vs = scene.view_settings
    try: vs.view_transform = 'AgX'
    except Exception: pass
    for look in ('AgX - Medium High Contrast', 'AgX - Punchy'):
        try: vs.look = look; break
        except Exception: pass
    scene.view_layers[0].use_pass_mist = True
    ng = bpy.data.node_groups.new('comp', 'CompositorNodeTree')
    try: ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    except Exception: pass
    nn, L = ng.nodes, ng.links
    rl = nn.new('CompositorNodeRLayers'); go = nn.new('NodeGroupOutput')
    mul = nn.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.6
    L.new(rl.outputs['Mist'], mul.inputs[0])
    mix = nn.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.clamp_factor = True
    L.new(mul.outputs[0], mix.inputs[0]); L.new(rl.outputs['Image'], mix.inputs[6]); mix.inputs[7].default_value = rgb('#1C1D33')
    gl = nn.new('CompositorNodeGlare')
    for k, v in (('Type', 'Fog Glow'), ('Type', 'FOG_GLOW'), ('Quality', 'High'), ('Threshold', 0.7), ('Strength', 0.7), ('Size', 0.7), ('Saturation', 1.0)):
        try: gl.inputs[k].default_value = v
        except Exception: pass
    L.new(mix.outputs[2], gl.inputs['Image']); L.new(gl.outputs[0], go.inputs[0])
    scene.compositing_node_group = ng; r.use_compositing = True
    COMP.update(mul=mul, mix=mix)
def fog_set(col, amt, start, depth):
    w = scene.world; w.mist_settings.start = start; w.mist_settings.depth = depth; w.mist_settings.falloff = 'QUADRATIC'
    if COMP: COMP['mix'].inputs[7].default_value = rgb(col); COMP['mul'].inputs[1].default_value = amt

# ---------------------------------------------------------------- animation helpers
def reset_all():
    for o in scene.objects:
        if o.animation_data: o.animation_data_clear()
    for m in bpy.data.materials:
        if m.node_tree and m.node_tree.animation_data: m.node_tree.animation_data_clear()
    for l_ in bpy.data.lights:
        if l_.animation_data: l_.animation_data_clear()
    if scene.world.node_tree.animation_data: scene.world.node_tree.animation_data_clear()
    cd.animation_data_clear(); cd.lens = 35; cd.dof.aperture_fstop = 4.0
    for A in ALL + [LM]:
        if A['root'].parent is not None: A['root'].parent = None
        A['root'].location = STORE; A['root'].rotation_euler = (0, 0, 0); A['root'].scale = (A['scale'],) * 3
        for p in [A['body'], A['neck'], A['hip']] + list(A['sh'].values()) + list(A['el'].values()) + list(A['hp'].values()) + list(A['kn'].values()):
            p.rotation_euler = (0, 0, 0)
        A['body'].location = (0, 0, 0); A['hip'].location = (0, 0, A.get('hipz', 2.0))
        if A['faces']: set_expr(A, list(A['faces'])[0])
    LM['root'].hide_render = False
    for ob in LM['root'].children_recursive: ob.hide_render = False
    T = TED['root']; T.parent = None; T.location = STORE; T.rotation_euler = (0, 0, 0); T.scale = (0.68,) * 3
    bsdf(TED['glow']).inputs['Emission Strength'].default_value = 0.0; TED['light'].data.energy = 0; bsdf(TED['eye']).inputs['Emission Strength'].default_value = 0
    for o in PLANK_POOL + CANDLES + CUBES + [HAMMER, BLANKET, SHOE, LOSTLAMP]:
        o.parent = None; o.location = STORE; o.rotation_euler = (0, 0, 0); o.scale = (1, 1, 1)
    for k in ('frontdoor', 'backdoor', 'handle', 'floorboard'): FH[k].rotation_euler = (0, 0, 0)
    FH['pipblanket'].location = PIPBLANKET; FH['frontglass'].hide_render = False
    BELL.rotation_euler = (0, 0, 0)
    FOG.location = (-95, 0, 0); FOG.scale = (1, 1, 1)
    for m, _ in WINDOWS: bsdf(m).inputs['Emission Strength'].default_value = 3.0
    for b_ in FH['boards']: b_.hide_render = False
    CAM.delta_location = (0, 0, 0)
    for o in TEMP: o.location = STORE
    TEMP.clear()
TEMP = []

def keyall(ob, f, path='location'): ob.keyframe_insert(path, frame=f)
def mv(ob, f, loc=None, rot=None, sc=None):
    if loc is not None: ob.location = loc; ob.keyframe_insert('location', frame=f)
    if rot is not None: ob.rotation_euler = [R(a) for a in rot]; ob.keyframe_insert('rotation_euler', frame=f)
    if sc is not None: ob.scale = sc if isinstance(sc, (tuple, list)) else (sc,) * 3; ob.keyframe_insert('scale', frame=f)

def segs(n, specs, fstop=4.0):
    """camera plan: list of (a, b, l0, t0, l1, t1, lens0, lens1); a/b are frames (int) or fractions (float<=1); hard cuts between"""
    cd.dof.aperture_fstop = fstop
    def fr(v): return int(round(v * n)) if isinstance(v, float) else int(v)
    for i, sp in enumerate(specs):
        a, b, l0, t0, l1, t1 = sp[:6]; lens0 = sp[6] if len(sp) > 6 else 35; lens1 = sp[7] if len(sp) > 7 else lens0
        fa = max(1, fr(a)); fb = min(n, fr(b))
        if i > 0: fa = max(fa, 2)
        cam(fa, Vector(l0), Vector(t0), lens0); cam(max(fb, fa + 1), Vector(l1), Vector(t1), lens1)
    for ob in (CAM, TGT, cd):
        ad = ob.animation_data
        if not ad or not ad.action: continue
        for fc in _fcurves(ad.action):
            kps = list(fc.keyframe_points)
            for j, kp in enumerate(kps):
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            # constant at the last key of each segment -> hard cut
            for j in range(1, len(kps) - 1, 2): kps[j].interpolation = 'CONSTANT'
            for j in range(0, len(kps), 2): kps[j].interpolation = 'BEZIER'
SHAKE = []
def shake(f0, f1, amp=0.1):
    for f in range(f0, f1 + 1, 2): SHAKE.append((f, amp))
def do_shake():
    if not SHAKE: return
    for f, a in SHAKE:
        CAM.delta_location = (rnd.uniform(-a, a), rnd.uniform(-a, a) * 0.3, rnd.uniform(-a, a)); CAM.keyframe_insert('delta_location', frame=f)
    CAM.delta_location = (0, 0, 0); CAM.keyframe_insert('delta_location', frame=SHAKE[-1][0] + 2)
    SHAKE.clear()

def stalk(f0, f1, p0, p1, rz=None, period=34, lantern_fwd=True):
    """slow heavy walk of the Lantern Man, ground-following"""
    A = LM; p0, p1 = Vector(p0), Vector(p1)
    if rz is None: rz = math.degrees(math.atan2(-(p1.x - p0.x), (p1.y - p0.y))) + 180
    A['root'].rotation_euler = (0, 0, R(rz)); A['root'].keyframe_insert('rotation_euler', frame=f0)
    for f in range(f0, f1 + 1, 2):
        t = (f - f0) / max(1, f1 - f0); p = p0.lerp(p1, t); p.z = H(p.x, p.y)
        A['root'].location = p; A['root'].keyframe_insert('location', frame=f)
    for f in range(f0, f1 + 1, 3):
        ph = (f - f0) / period * 2 * math.pi; s = math.sin(ph); c_ = math.cos(ph)
        pose(A, f, legR=(26 * s, 0, 0), legL=(-26 * s, 0, 0), knR=(40 * max(0, c_), 0, 0), knL=(40 * max(0, -c_), 0, 0),
             armR=((-38 if lantern_fwd else 0) + 4 * s, 0, -6), elR=(-28, 0, 0), armL=(-14 * s, 0, 8), elL=(-18, 0, 0),
             tilt=(6, 0, 3 * s), neck=(8, 0, 6 * math.sin(ph * 0.5)))
        A['hip'].location = (0, 0, 2.6 + 0.08 * abs(c_)); A['hip'].keyframe_insert('location', frame=f)
def lm_stand(f0, f1, loc, rz, lean=6, head=(8, 0, 0), arm=-38):
    A = LM
    if A['root'].animation_data and A['root'].animation_data.action and f0 > 4: A['root'].keyframe_insert('rotation_euler', frame=f0 - 4)
    A['root'].location = Vector(loc) if len(loc) == 3 else G(*loc); A['root'].rotation_euler = (0, 0, R(rz))
    A['root'].keyframe_insert('location', frame=f0); A['root'].keyframe_insert('rotation_euler', frame=f0)
    for f in range(f0, f1 + 1, 6):
        t = f / 30
        pose(A, f, armR=(arm + 2 * math.sin(t), 0, -6), elR=(-28, 0, 0), armL=(2 * math.sin(t * 1.3), 0, 8), elL=(-18, 0, 0),
             tilt=(lean + 1.5 * math.sin(t * 1.1), 0, 0), neck=(head[0], head[1], head[2] + 3 * math.sin(t * 0.7)), legR=(0, 0, 0), legL=(0, 0, 0))

def wpos(ob, f):
    scene.frame_set(f); bpy.context.view_layer.update(); return ob.matrix_world.translation.copy()
def lm_head(f):
    scene.frame_set(f); bpy.context.view_layer.update(); return LM['neck'].matrix_world @ Vector((0, -0.05, 1.45))
def run_path(A, f0, f1, pts, period=12, hold_teddy=False, expr=None, z=None):
    """run through a polyline of (x,y) points, ground following"""
    P = [Vector((x, y, 0)) for x, y in pts]
    L = [0.0]
    for i in range(1, len(P)): L.append(L[-1] + (P[i] - P[i - 1]).length)
    tot = L[-1]
    for f in range(f0, f1 + 1, 2):
        d = tot * (f - f0) / max(1, f1 - f0)
        k = max(i for i in range(len(L)) if L[i] <= d + 1e-6); k = min(k, len(P) - 2)
        t = (d - L[k]) / max(1e-6, L[k + 1] - L[k]); p = P[k].lerp(P[k + 1], t); dirv = P[k + 1] - P[k]
        A['root'].location = (p.x, p.y, H(p.x, p.y) if z is None else z); A['root'].keyframe_insert('location', frame=f)
        A['root'].rotation_euler = (0, 0, math.atan2(-dirv.x, dirv.y) + math.pi); A['root'].keyframe_insert('rotation_euler', frame=f)
    for f in range(f0, f1 + 1, 3):
        s = math.sin((f - f0) / period * 2 * math.pi); c_ = math.cos((f - f0) / period * 2 * math.pi)
        kw = dict(legR=(55 * s, 0, 0), legL=(-55 * s, 0, 0), knR=(60 * max(0, c_), 0, 0), knL=(60 * max(0, -c_), 0, 0), tilt=(14, 0, 0),
                  armL=(55 * s, 0, 3), elL=(-60, 0, 0), lift=0.18 * abs(c_))
        if hold_teddy: kw.update(armR=(-75, 0, -12), elR=(-45, 0, 0))
        else: kw.update(armR=(-55 * s, 0, -3), elR=(-60, 0, 0))
        pose(A, f, **kw)
    if expr: set_expr(A, expr)

def lie(A, loc, rz=90):
    """lying on the back (face up), head pointing along rz"""
    A['root'].location = loc; A['root'].rotation_euler = (R(-90), 0, R(rz))
def kneel(A, f, arms='hug'):
    pose(A, f, legR=(-90, 0, -5), legL=(-90, 0, 5), knR=(100, 0, 0), knL=(100, 0, 0), lift=-1.1, tilt=(25, 0, 0),
         armR=(-70, 0, 20), armL=(-70, 0, -20), elR=(-70, 0, 0), elL=(-70, 0, 0))
def hug_pose(A, f): pose(A, f, armR=(-60, 0, 25), armL=(-60, 0, -25), elR=(-80, 0, 0), elL=(-80, 0, 0))

# ---------------------------------------------------------------- shots
def SH(i): return TL[i - 1]
def W(s, idx):
    w = s['words'][min(idx, len(s['words']) - 1)]; return max(1, int(round((w[1] - s['start']) * FPS)) + 1)
SHOTS = {}
def shot(i, time='night'):
    def deco(fn): SHOTS[i] = (fn, time); return fn
    return deco
FX, FY0 = 27.0, -8.0    # Finn's house front

@shot(1)
def S1(s, n):
    lights_out(False)
    w = W(s, 6)   # 'moon'
    segs(n, [(1, w - 1, (30, -74, 40), (0, 6, 6), (22, -56, 29), (0, 8, 8), 26),
             (w, n, (-5, -3, 1.4), (0, 16, 25), (-5, -2.4, 1.4), (0, 16, 26), 28, 32)])
    moon_key(1, (22, -56, 29), (0, 8, 8), dx=-0.05, dz=0.2, size=70); moon_key(w, (-5, -3, 1.4), (0, 16, 25), dx=-0.14, dz=0.1, size=60)
    for f, col in ((1, '#FFF1E6'), (w + 6, '#FFF1E6'), (n, '#FF2A1A')):
        bsdf(MOON_M).inputs['Emission Color'].default_value = rgb(col); bsdf(MOON_M).inputs['Emission Color'].keyframe_insert('default_value', frame=f)
    for fc in _fcurves(MOON.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    FOG.location = (-95, 0, 0)

@shot(2)
def S2(s, n):
    a = int(n * 0.55)
    segs(n, [(1, a, (-44, -2, 6), (20, 2, 6), (-38, -2, 6.4), (20, 2, 6.2), 30),
             (a + 1, n, (17, 6, 5.2), (FX - 3, FY0, 4.6), (18, 5, 5.1), (FX - 3, FY0, 4.6), 30, 32)])
    xs = sorted(WINDOWS, key=lambda m: m[1])
    for i, (m, x) in enumerate(xs):
        f = int(4 + (x + 40) / 70 * (n - 14)) if m is not FH['frontglass_m'] else n - 10
        e = bsdf(m).inputs['Emission Strength']; e.default_value = 3.0; e.keyframe_insert('default_value', frame=f); e.default_value = 0.0; e.keyframe_insert('default_value', frame=f + 2)
    moon_at((-44, -2, 6), (20, 2, 6), dz=0.14, dx=0.05, size=60)
    bsdf(MOON_M).inputs['Emission Color'].default_value = rgb('#FF2A1A')

@shot(3)
def S3(s, n):
    lights_out()
    a, b = W(s, 7), W(s, 9)         # 'he takes it', 'And whoever's'
    stalk(1, n, (-82, 1.5, 0), (-75, 0.5, 0), period=50)
    segs(n, [(1, a - 1, (-46, 1, 4.5), (-80, 1, 7), (-48, 0.9, 4.5), (-78, 1, 7), 50, 60),
             (a, b - 1, wpos(LM['lantern'], a) + Vector((6.0, -4.5, 0.8)), wpos(LM['lantern'], a), wpos(LM['lantern'], b - 1) + Vector((5.4, -4.0, 0.7)), wpos(LM['lantern'], b - 1), 35),
             (b, n, (-57.5, -1.0, 1.0), (-62, -4, 7.8), (-57.8, -1.2, 1.0), (-62, -4, 8.0), 24)])
    moon_key(1, (-46, 1, 4.5), (-80, 1, 7), dx=0.04, dz=0.1, size=40); moon_key(b, (-57.5, -1.0, 1.0), (-62, -4, 7.8), dx=0.12, dz=0.1, size=50)
    for fc in _fcurves(MOON.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    FOG.location = (-80, 0, 0)

@shot(4)
def S4(s, n):
    lights_out()
    a, b, c_ = W(s, 5), W(s, 8), W(s, 9)    # 'Ten', 'Antlers', 'No'
    stalk(1, a, (-67, 0.5, 0), (-56, 0, 0), period=40)
    lm_stand(a + 1, n, (-56, 0, H(-56, 0)), 90, head=(10, 0, 0))
    for f in range(c_, n + 1, 4): pose(LM, f, neck=(4, 14 * min(1, (f - c_) / 25), 0))
    hp = lm_head(c_ + 5)
    segs(n, [(1, a - 1, (-43, -3.5, 2.0), (-60, 0, 7), (-43.5, -3.2, 1.9), (-58, 0, 7.5), 40),
             (a, b - 1, (-51, -2.6, 0.4), (-56, 0, 3.0), (-51, -2.6, 0.4), (-56, 0, hp.z + 1.0), 20),
             (b, c_ - 1, (-50, -6, hp.z - 2.5), hp + Vector((0, 0, 1.8)), (-50.3, -5.6, hp.z - 2.6), hp + Vector((0, 0, 2.0)), 30),
             (c_, n, hp + Vector((9.0, -1.2, -1.5)), hp + Vector((0, 0, 0.4)), hp + Vector((7.0, -0.9, -1.2)), hp + Vector((0, 0, 0.4)), 45)], fstop=5.6)
    moon_at((-50, -6, hp.z - 2.5), hp + Vector((0, 0, 1.8)), dx=0.06, dz=0.05, size=50)
    FOG.location = (-70, 0, 0)

@shot(5, 'dusk')
def S5(s, n):
    segs(n, [(1, n, (16, -2.5, 4.5), (-20, 1, 4), (14, -2.3, 4.6), (-20, 1, 4.2), 30)])
    lights_out()
    spots = [(-18, -2.5), (-10, 1.5), (-3, -1.5), (3, 2.0), (-14, 3.5), (-6, -3.5)]
    for i, (x, y) in enumerate(spots):
        A = FOLK[i]; d = 1 if i % 2 == 0 else -1
        walk(A, 1, n, (x, y, 0.12), (x + d * 3.5, y, 0.12), period=18, phase=i)
        P = PLANK_POOL[i]; P.parent = A['el']['R']; P.location = (0, -0.6, -1.1); P.rotation_euler = (R(90), 0, R(90)); P.scale = (1 / A['scale'],) * 3
        for f in range(1, n + 1, 3): pose(A, f, armR=(-60, 0, -10), elR=(-40, 0, 0)); set_expr(A, 'worried')
    # people boarding windows of the north houses
    for i, x in enumerate((-12.6, -27.1)):
        A = FOLK[6 + i]; place(A, (x, 7.9, 0.12), 180); set_expr(A, 'worried')
        for f in range(1, n + 1, 4): pose(A, f, armR=(0, -150 if (f // 4) % 2 else -120, 0), armL=(-90, 0, 0), elL=(-30, 0, 0))
    for i, A in enumerate(FOLK[8:14]):
        x = -20 + i * 7.5; place(A, (x, 9.8 if i % 2 else -9.6, 0.12), 180 if i % 2 else 0); idle(A, n, phase=i); set_expr(A, 'worried')

@shot(6, 'dusk')
def S6(s, n):
    lights_out()
    a = int(n * 0.5)
    place(DAD, (24.0, -6.0, 0.25), 180 + 180); set_expr(DAD, 'determined')
    DAD['root'].rotation_euler = (0, 0, R(0))
    for f in range(1, n + 1, 4):
        up = (f // 4) % 2 == 0
        pose(DAD, f, armR=(-150 if up else -95, 0, 0), elR=(-40 if up else 0, 0, 0), armL=(-90, 0, -10), elL=(-10, 0, 0))
    HAMMER.parent = DAD['el']['R']; HAMMER.location = (0, -0.2, -1.0); HAMMER.rotation_euler = (R(-90), 0, 0); HAMMER.scale = (1 / DAD['scale'],) * 3
    place(FINN, (20.5, -5.0, 0.25), 0 + 40); set_expr(FINN, 'worried'); idle(FINN, n)
    P = PLANK_POOL[0]; P.parent = FINN['el']['R']; P.location = (0, -0.5, -1.1); P.rotation_euler = (R(90), 0, R(90)); P.scale = (1,) * 3
    for f in range(1, n + 1, 5): pose(FINN, f, armR=(-60, 0, -10), elR=(-40, 0, 0))
    segs(n, [(1, a, (17, 7, 5.5), (23.5, -7.5, 4.5), (18.5, 5.5, 5.3), (23.5, -7.5, 4.5), 30),
             (a + 1, n, (25.6, -7.4, 5.4), (24.0, -6.0, 4.8), (25.5, -7.3, 5.3), (24.0, -6.0, 4.8), 32)])

@shot(7, 'dusk_in')
def S7(s, n):
    lights_out(); place(GRAN, (29.3, -16.2, 0.3), 0); set_expr(GRAN, 'worried')
    kneel(GRAN, 1)
    for f in range(1, n + 1, 6): pose(GRAN, f, armR=(-80 - 15 * ((f // 6) % 2), 0, 10), elR=(-20, 0, 0), neck=(20, 0, 0))
    mv(FH['floorboard'], 1, rot=(-70, 0, 0))
    for i, c_ in enumerate(CANDLES):
        c_.location = (28.6 + i * 0.6, -17.6, 0.2 + (0.0 if i < 2 else 0.4)); c_.rotation_euler = (R(90), 0, 0)
    c3 = CANDLES[3]; mv(c3, 1, loc=(29.0, -16.9, 2.2)); mv(c3, n - 10, loc=(30.4, -17.5, 0.2))
    segs(n, [(1, n, (32.2, -19.4, 3.2), (29.3, -16.6, 2.0), (32.0, -19.2, 3.1), (29.3, -16.6, 2.0), 28)])

@shot(8, 'inside')
def S8(s, n):
    lights_out()
    lie(PIP, PIPLOC, 0); set_expr(PIP, 'sleep')
    pose(PIP, 1, armR=(-150, 0, 30), armL=(-150, 0, -30), elR=(-60, 0, 0), elL=(-60, 0, 0))
    ted_free(TEDLOC, TEDROT, 0.72)
    FH['pipblanket'].location = PIPBLANKET
    for f in range(1, n + 1, 10): pose(PIP, f, tilt=(1.5 * math.sin(f / 9), 0, 0))
    segs(n, [(1, n, (25.5, -10.9, 4.8), (21.8, -10.4, 2.4), (25.0, -10.8, 4.4), (21.8, -10.4, 2.4), 32, 36)])

@shot(9, 'inside')
def S9(s, n):
    S8(s, 1); CAM.animation_data_clear(); TGT.animation_data_clear(); cd.animation_data_clear()
    a = W(s, 6)
    for f in range(1, n + 1, 8): ted_glow(f, 0.0 if (f // 8) % 3 else 0.04)
    segs(n, [(1, a - 1, (23.3, -11.6, 3.8), (21.8, -10.9, 2.8), (23.2, -11.5, 3.7), (21.8, -10.9, 2.8), 50),
             (a, n, (22.8, -11.4, 3.2), (21.8, -10.95, 2.6), (22.7, -11.35, 3.15), (21.8, -10.95, 2.6), 60, 70)], fstop=2.8)

@shot(10)
def S10(s, n):
    lights_out()
    a = int(n * 0.5)
    for k in range(0, n + 1, 10): mv(BELL, k + 1, rot=(28 * (1 if (k // 10) % 2 else -1), 0, 0))
    segs(n, [(1, a, (-5, -2, 1.2), (0, 16, 22), (-5, -1.4, 1.2), (0, 16, 23), 24),
             (a + 1, n, (-6, -3, 1.5), (0, 16, 23.6), (-6, -2.6, 1.5), (0, 16, 23.6), 80)])
    moon_at((-5, -2, 1.2), (0, 16, 22), dx=-0.12, dz=0.05, size=55)
    bsdf(MOON_M).inputs['Emission Color'].default_value = rgb('#FF2A1A')
    shake(1, n, 0.04)

@shot(11)
def S11(s, n):
    lights_out()
    for f, x in ((1, -88), (n, -62)): mv(FOG, f, loc=(x, 0, 0))
    segs(n, [(1, n, (-26, -3.5, 3.2), (-46, 0, 4.0), (-28, -3.2, 3.0), (-46, 0, 4.0), 30)])
    moon_at((-26, -3.5, 3.2), (-46, 0, 4.0), dz=0.12, dx=0.04, size=45)
    bsdf(MOON_M).inputs['Emission Color'].default_value = rgb('#FF2A1A')

@shot(12)
def S12(s, n):
    lights_out(); FOG.location = (-40, 0, 0)
    x0 = -8; stalk(1, n, (x0 - 6, 0.5, 0), (x0 + 5, 0.5, 0), period=30)
    segs(n, [(1, n, (x0, -3.2, 0.45), (x0, 0.5, 0.6), (x0 + 0.6, -3.2, 0.45), (x0 + 0.6, 0.5, 0.6), 30)])
    for k in range(0, n, 15): shake(k + 1, k + 5, 0.07)

@shot(13, 'inside')
def S13(s, n):
    lights_out(); FOG.location = (-10, 0, 0)
    a = W(s, 6)     # 'I saw him'
    place(FINN, (24.0, -9.5, 0.3), 180); set_expr(FINN, 'scared')
    pose(FINN, 1, tilt=(8, 0, 0), armR=(-95, 0, 10), armL=(-95, 0, -10), elR=(-30, 0, 0), elL=(-30, 0, 0))
    lie(PIP, PIPLOC, 0); set_expr(PIP, 'sleep')
    stalk(a - 20, n, (12, 1.5, 0), (24, 1.5, 0), period=34)
    hf = hp_at(FINN, 2)
    segs(n, [(1, a - 1, hf + Vector((2.4, 0.6, 0.2)), hf, hf + Vector((2.2, 0.55, 0.2)), hf, 34),
             (a, n, (24.0, -8.45, 4.75), (24.0, 12, 8.5), (24.0, -8.45, 4.75), (24.0, 12, 8.5), 26)], fstop=8)
    for b_ in FH['boards']: b_.hide_render = False
    moon_at((24.0, -8.45, 4.95), (24.0, 12, 7.5), dz=0.18, size=50)
    bsdf(MOON_M).inputs['Emission Color'].default_value = rgb('#FF2A1A')

@shot(14)
def S14(s, n):
    lights_out(); FOG.location = (-10, 0, 0)
    a = W(s, 5)    # 'and listened'
    stalk(1, int(n * 0.35), (5, 3.5, 0), (12.3, 4.6, 0), period=34)
    lm_stand(int(n * 0.35) + 1, n, (12.3, 4.6, 0), 180, lean=22, head=(18, 0, 0))
    for f in range(int(n * 0.35) + 1, n + 1, 4): pose(LM, f, neck=(18, 25 * min(1, (f - n * 0.35) / 20), 0))
    segs(n, [(1, a - 1, (2, -4, 4.2), (12, 6, 7.5), (3.5, -3.5, 4.4), (12, 6, 8), 26),
             (a, n, lm_head(a + 6) + Vector((6.5, -5.0, 0.5)), lm_head(a + 6), lm_head(n) + Vector((6.0, -4.6, 0.5)), lm_head(n), 34)])

@shot(15)
def S15(s, n):
    lights_out(); FOG.location = (10, 0, 0)
    a = W(s, 3)    # 'at ours'
    stalk(1, a - 10, (FX - 9, 1.5, 0), (FX - 3, -2.5, 0), period=34)
    lm_stand(a - 9, n, (FX - 3, -2.5, 0), 0 + 0, lean=10, head=(12, 0, 0))
    LM['root'].rotation_euler = (0, 0, R(0))
    segs(n, [(1, a - 1, (FX - 3.5, 9, 11.5), (FX - 3, -8, 5.5), (FX - 3.2, 8, 11.2), (FX - 3, -8, 5.5), 26),
             (a, n, (31.8, -18.6, 3.8), (24, -8.3, 4.6), (31.6, -18.3, 3.8), (24, -8.3, 4.6), 26)])
    place(PIP, (0, 0, 0)); lie(PIP, PIPLOC, 0); set_expr(PIP, 'sleep')
    place(FINN, (24.6, -13.2, 0.3), 20); set_expr(FINN, 'terrified'); idle(FINN, n, amp=0.3)
    FH['crack'].data.color = lin('#B6FF6A'); FH['crack'].data.energy = 2600

@shot(16, 'inside')
def S16(s, n):
    lights_out()
    a = W(s, 4)   # 'ON'
    lie(PIP, PIPLOC, 0); set_expr(PIP, 'sleep')
    pose(PIP, 1, armR=(-150, 0, 30), armL=(-150, 0, -30), elR=(-60, 0, 0), elL=(-60, 0, 0))
    ted_free(TEDLOC, TEDROT, 0.72); FH['pipblanket'].location = PIPBLANKET
    ted_glow(1, 0.0); ted_glow(a - 1, 0.03); ted_glow(a + 1, 1.0)
    place(FINN, (24.6, -13.2, 0.3), 20); idle(FINN, n, amp=0.3); set_expr(FINN, 'worried', 1); set_expr(FINN, 'terrified', a + 4)
    segs(n, [(1, a - 1, (23.6, -11.9, 3.8), (21.8, -10.9, 2.6), (23.4, -11.7, 3.7), (21.8, -10.9, 2.6), 45),
             (a, n, (32.0, -18.6, 6.2), (23.0, -11.5, 2.6), (31.7, -18.2, 6.0), (23.0, -11.5, 2.6), 22)], fstop=5.6)
    shake(a, a + 8, 0.06)

@shot(17, 'inside')
def S17(s, n):
    lights_out()
    a, b, c_ = W(s, 6), W(s, 8), W(s, 10)   # 'hands', 'blanket', 'whole'
    place(FINN, (24.4, -12.8, 0.3), 15); kneel(FINN, 1); set_expr(FINN, 'terrified')
    hug_pose(FINN, 1); ted_hold(FINN, loc=(0.6, -0.55, -1.25))
    lie(PIP, PIPLOC, 0); set_expr(PIP, 'sleep')
    ted_glow(1, 1.0); ted_glow(a + 2, 0.55); ted_glow(b + 2, 0.28); ted_glow(c_ + 2, 0.14)
    BLANKET.location = STORE; mv(BLANKET, b - 1, loc=STORE)
    mv(BLANKET, b, loc=(24.5, -13.6, 4.0), rot=(0, 0, 0)); mv(BLANKET, b + 6, loc=(24.5, -13.6, 2.6), rot=(18, 0, 15))
    for f in range(c_, n + 1, 4): pose(FINN, f, tilt=(48, 0, 0), neck=(-25, 0, 0))
    segs(n, [(1, a - 1, (25.4, -16.6, 4.2), (24.5, -12.9, 2.9), (25.3, -16.1, 4.0), (24.5, -12.9, 2.9), 30),
             (a, b - 1, (25.9, -15.6, 3.6), (24.5, -13.3, 2.6), (25.8, -15.4, 3.5), (24.5, -13.3, 2.6), 40),
             (b, c_ - 1, (21.6, -16.4, 5.6), (24.5, -13.2, 2.0), (21.8, -16.1, 5.4), (24.5, -13.2, 2.0), 30),
             (c_, n, (28.6, -17.0, 7.2), (24.5, -13.0, 1.8), (28.0, -16.5, 6.8), (24.5, -13.0, 1.8), 24)], fstop=4)

@shot(18, 'inside')
def S18(s, n):
    lights_out()
    a = int(n * 0.62)
    for f, r_ in ((1, 0), (int(n * 0.25), 0), (a, 42)): mv(FH['handle'], f, rot=(0, r_, 0))
    mv(FH['handle'], n, rot=(0, 50, 0))
    place(FINN, (24.4, -12.8, 0.3), 124); kneel(FINN, 1); hug_pose(FINN, 1); set_expr(FINN, 'terrified')
    ted_hold(FINN, loc=(0.6, -0.55, -1.25)); ted_glow(1, 0.3)
    FH['crack'].data.color = lin('#B6FF6A')
    scene.frame_set(n - 2); fc_ = front(FINN, 3.6, 0.3, 0.3); hf = head_pos(FINN)
    segs(n, [(1, a, (31.5, -10.4, 3.3), (31.35, -8.4, 3.2), (31.4, -10.1, 3.3), (31.35, -8.4, 3.2), 45),
             (a + 1, n, fc_, hf, fc_ + Vector((-0.15, -0.1, 0)), hf, 40)], fstop=2.8)
    ld = bpy.data.lights.new('undoor', 'AREA'); ld.size = 2.6; ld.color = lin('#A8FF60'); ld.energy = 140
    o = link(bpy.data.objects.new('undoor', ld), None, (30.5, -8.5, 0.25)); o.rotation_euler = (R(-90), 0, 0); TEMP.append(o); ld.energy = 320

@shot(19, 'inside')
def S19(s, n):
    lights_out()
    a, b, c_ = W(s, 7), W(s, 9), W(s, 14)      # 'I ran', 'Out the back door', 'With the light'
    place(FINN, (24.4, -12.8, 0.3), 124); kneel(FINN, 1); hug_pose(FINN, 1); set_expr(FINN, 'determined')
    kneel(FINN, a - 3); hug_pose(FINN, a - 3)
    ted_hold(FINN, loc=(0.6, -0.55, -1.25)); ted_glow(1, 0.3); ted_glow(a, 1.0)
    run_path(FINN, a, b + 4, [(24.4, -12.8), (26.8, -18.6), (26.8, -21.0)], hold_teddy=True, expr='determined', z=0.3)
    run_path(FINN, b + 5, n, [(26.8, -21.5), (29.0, -24.5), (40.0, -26.0)], hold_teddy=True, expr='determined')
    mv(FH['backdoor'], 1, rot=(0, 0, 0)); mv(FH['backdoor'], b - 2, rot=(0, 0, 0)); mv(FH['backdoor'], b + 3, rot=(0, 0, -105))
    scene.frame_set(3); fc_ = front(FINN, 3.6, 0.3, 0.3); hf = head_pos(FINN)
    segs(n, [(1, a - 1, fc_, hf, fc_ + Vector((-0.12, -0.08, 0)), hf, 34),
             (a, b - 1, (25.6, -9.6, 5.4), (26.8, -19.8, 3.3), (25.8, -10.2, 5.2), (26.8, -19.8, 3.3), 26),
             (b, c_ - 1, (35.0, -33.0, 3.2), (27.5, -21.0, 3.2), (35.0, -33.0, 3.2), (30.0, -24.0, 3.2), 24),
             (c_, n, (30.0, -34.0, 3.5), (30.5, -25.5, 3.6), (40.5, -34.0, 3.5), (40.0, -26.0, 3.6), 30)])

@shot(20)
def S20(s, n):
    lights_out(); FOG.location = (10, 0, 0)
    a = W(s, 10)    # 'Not her'
    lm_stand(1, 14, (FX - 3, -2.5, 0), 0, lean=10, head=(12, 0, 0))
    for f in range(1, a, 3): pose(LM, f, neck=(12, 0, 0 if f < 12 else 65 * min(1, (f - 12) / 10)))
    LM['root'].keyframe_insert('rotation_euler', frame=26)
    stalk(30, a, (FX - 3, -2.5, 0), (FX + 11, -5.5, 0), period=30)
    segs(n, [(1, a - 1, (16.5, 4.5, 8.0), (FX - 3, -3, 11.0), (17.0, 4.0, 8.4), (FX, -4, 10.8), 28),
             (a, n, (25.5, -10.9, 4.8), (21.8, -10.4, 2.4), (25.1, -10.8, 4.5), (21.8, -10.4, 2.4), 34)])
    lie(PIP, PIPLOC, 0); set_expr(PIP, 'sleep')
    pose(PIP, 1, armR=(-150, 0, 30), armL=(-150, 0, -30), elR=(-60, 0, 0), elL=(-60, 0, 0))
    FH['fill'].data.energy = 260

@shot(21)
def S21(s, n):
    lights_out(); FOG.location = (55, -25, 0)
    a, b = W(s, 3), W(s, 6)   # 'Through', 'Up'
    run_path(FINN, 1, a - 1, [(37, -26.5), (48, -26.5)], hold_teddy=True, expr='terrified')
    run_path(FINN, a, b - 1, [(54, -26), (65, -26)], hold_teddy=True, expr='terrified')
    run_path(FINN, b, n, [(73, -25.5), (84, -24.5)], hold_teddy=True, expr='terrified')
    for f in (a - 1, b - 1):
        for fc in _fcurves(FINN['root'].animation_data.action):
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - f) < 1.1 and kp.co[0] <= f: kp.interpolation = 'CONSTANT'
    stalk(1, a - 1, (26, -25.5, 0), (36, -26, 0), period=26)
    stalk(a, b - 1, (44, -26, 0), (53, -26, 0), period=26)
    stalk(b, n, (61, -25.5, 0), (71, -25, 0), period=26)
    for fc in _fcurves(LM['root'].animation_data.action):
        for kp in fc.keyframe_points:
            if any(abs(kp.co[0] - f) < 2.1 and kp.co[0] <= f for f in (a - 1, b - 1)): kp.interpolation = 'CONSTANT'
    ted_hold(FINN, loc=(0.6, -0.55, -1.25)); ted_glow(1, 1.0)
    segs(n, [(1, a - 1, (43.5, -33.5, 2.0), (42.5, -25.5, 3.0), (44.5, -33.5, 2.0), (45.0, -25.5, 3.0), 26),
             (a, b - 1, (58, -35.5, 2.5), (57, -26, 3.2), (60.5, -35.5, 2.5), (62, -26, 3.2), 26),
             (b, n, (70, -38, H(70, -38) + 3.0), (76, -25, H(76, -25) + 3.0), (73, -38, H(73, -38) + 3.5), (82, -24.5, H(82, -24.5) + 3.0), 26)])

@shot(22)
def S22(s, n):
    lights_out(); FOG.location = (85, -25, 0)
    a = W(s, 6)   # 'And I had nowhere'
    run_path(FINN, 1, a, [(84, -24), (95.8, -24)], hold_teddy=True, expr='terrified')
    place(FINN, G(95.8, -24), -90); set_expr(FINN, 'terrified', a + 2)
    for f in range(a + 2, n + 1, 4): pose(FINN, f, legR=(0, 0, 0), legL=(0, 0, 0), knR=(0, 0, 0), knL=(0, 0, 0), tilt=(-6, 0, 0), armR=(-60, 0, -12), elR=(-60, 0, 0), armL=(0, -30, 0), elL=(0, 0, 0), lift=0)
    FINN['root'].keyframe_insert('location', frame=a + 2); FINN['root'].rotation_euler = (0, 0, R(-90)); FINN['root'].keyframe_insert('rotation_euler', frame=a + 2)
    ted_hold(FINN, loc=(0.6, -0.55, -1.25)); ted_glow(1, 1.0)
    stalk(1, n, (74, -24.5, 0), (88.5, -24.2, 0), period=30)
    segs(n, [(1, a - 1, (80, -35, H(80, -24) + 4), (86, -24, H(86, -24) + 4), (88, -35, H(90, -24) + 4), (92, -24, H(92, -24) + 4), 26),
             (a, n, (87.5, -38, TOP + 5), (92.5, -24, TOP + 5), (88, -36.5, TOP + 4.8), (92.5, -24, TOP + 5.2), 28)])
    sky_dawn(0.12)

@shot(23)
def S23(s, n):
    lights_out(); FOG.location = (85, -25, 0)
    place(FINN, G(95.8, -24), -90); set_expr(FINN, 'determined')
    ted_hold(FINN, loc=(0.6, -0.55, -1.25)); ted_glow(1, 1.0); ted_glow(n, 1.6)
    for f in range(1, n + 1, 3):
        k = min(1, f / 18)
        pose(FINN, f, armR=(-60 * (1 - k), 165 * k, -12 * (1 - k)), elR=(-60 * (1 - k), 0, 0), armL=(0, -20, 0), tilt=(-8, 0, 0))
    lm_stand(1, n, G(89.5, -24.2), 90, lean=18, head=(16, 0, 0), arm=-50)
    for f in range(1, n + 1, 3): pose(LM, f, armL=(-60 - 25 * min(1, f / n), 0, 6), elL=(-10, 0, 0))
    segs(n, [(1, n, (91.5, -33.5, TOP + 1.5), (92.5, -24, TOP + 7.5), (91.8, -32.5, TOP + 1.5), (92.5, -24, TOP + 8), 22)], fstop=5.6)
    sky_dawn(0.3)

def sky_dawn(v, f=None):
    """0 = night, 1 = sunrise; keyed if f given"""
    hor = WD['hor'].outputs[0]; zen = WD['zen'].outputs[0]
    def mixc(a, b, t): return tuple(x * (1 - t) + y * t for x, y in zip(rgb(a), rgb(b)))
    hor.default_value = mixc('#2A1830', '#FF9A4A', v); zen.default_value = mixc('#04050E', '#3A4E90', v)
    WD['stars'].outputs[0].default_value = 1 - v
    sun_d.energy = 0.6 * (1 - v) + 6.0 * v; sun_d.color = tuple(x * (1 - v) + y * v for x, y in zip(lin('#E2707A'), lin('#FFC890')))
    SUN.rotation_euler = (R(55 * (1 - v) + 84 * v), 0, R(160 * (1 - v) + 90 * v))
    if f is not None:
        hor.keyframe_insert('default_value', frame=f); zen.keyframe_insert('default_value', frame=f); WD['stars'].outputs[0].keyframe_insert('default_value', frame=f)
        sun_d.keyframe_insert('energy', frame=f); sun_d.keyframe_insert('color', frame=f); SUN.keyframe_insert('rotation_euler', frame=f)

@shot(24)
def S24(s, n):
    lights_out(); FOG.location = (85, -25, 0)
    a = int(n * 0.45)
    place(FINN, G(95.8, -24), -90); set_expr(FINN, 'determined')
    ted_hold(FINN, loc=(0.6, -0.55, -1.25)); ted_glow(1, 1.6)
    pose(FINN, 1, armR=(0, 165, 0), armL=(0, -20, 0), tilt=(-8, 0, 0))
    lm_stand(1, n, G(89.5, -24.2), 90, lean=18, head=(16, 0, 0), arm=-50)
    pose(LM, 1, armL=(-85, 0, 6), elL=(-10, 0, 0))
    sky_dawn(0.3, 1); sky_dawn(1.0, a)
    mv(SUNDISC, 1, loc=(1500, -24, -180)); mv(SUNDISC, a, loc=(1500, -24, 60))
    # monster bursts into black cubes
    burst = a + 4
    LM['root'].keyframe_insert('location', frame=burst - 1)
    loc = LM['root'].location.copy()
    LM['root'].location = STORE; LM['root'].keyframe_insert('location', frame=burst)
    for fc in _fcurves(LM['root'].animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    r = random.Random(5)
    for i, c_ in enumerate(CUBES):
        p = loc + Vector((r.uniform(-1.2, 1.2), r.uniform(-1.0, 1.0), r.uniform(0.5, 13)))
        mv(c_, burst - 1, loc=STORE); mv(c_, burst, loc=p, sc=r.uniform(0.6, 1.4))
        d = Vector((r.uniform(-1.5, -0.2), r.uniform(-1, 1), r.uniform(0.2, 1.4))).normalized() * r.uniform(5, 16)
        mv(c_, n, loc=p + d, rot=(r.uniform(0, 400), r.uniform(0, 400), 0), sc=0.0)
        for fc in _fcurves(c_.animation_data.action):
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - (burst - 1)) < 0.1: kp.interpolation = 'CONSTANT'
    segs(n, [(1, a, (84.0, -26.5, TOP + 7.5), (140, -24, TOP + 6), (84.5, -26.5, TOP + 7.3), (140, -24, TOP + 6.5), 30),
             (a + 1, n, (91.5, -37, TOP + 6), (91, -24, TOP + 6.5), (91.2, -38, TOP + 6.2), (91, -24, TOP + 6.5), 24)])
    shake(burst, burst + 10, 0.1)

@shot(25, 'morning')
def S25(s, n):
    lights_out()
    for i, (x, fy) in enumerate(((-12, 8.4), (12, 8.4), (-24, -8.4), (0, -8.4), (-36, 8.4), (24, 8.4))):
        A = FOLK[i]; place(A, (x + 2.8, fy + (-1.6 if fy > 0 else 1.6), 0.25), 180 if fy > 0 else 0); set_expr(A, 'happy' if i % 2 else 'relief' if 'relief' in A['faces'] else 'smile')
        for f in range(1, n + 1, 6): pose(A, f, armR=(-110 + 20 * ((f // 6) % 2), 0, 0), armL=(-100, 0, 0), elR=(-30, 0, 0))
    for i, A in enumerate(FOLK[6:14]):
        walk(A, 1, n, (-30 + i * 7, -2.5 + (i % 3) * 2.5, 0.25), (-27 + i * 7, -2.5 + (i % 3) * 2.5, 0.25), period=18, phase=i)
        set_expr(A, 'happy')
    place(DAD, (FX - 2, -5.0, 0.25), 180 + 180); set_expr(DAD, 'smile'); idle(DAD, n)
    segs(n, [(1, n, (44, 0, 14), (0, 0, 2), (36, 0, 12), (0, 0, 2.5), 28)])

@shot(26, 'morning')
def S26(s, n):
    lights_out()
    place(FINN, (0, 1.5, 0.25), 0); set_expr(FINN, 'happy'); ted_hold(FINN, loc=(0.6, -0.55, -1.25))
    cheer(FINN, 1, n, jump=False)
    pose(FINN, 1, armR=(-70, 0, -12), elR=(-45, 0, 0))
    for f in range(1, n + 1, 6): pose(FINN, f, armR=(-70, 0, -12), elR=(-45, 0, 0))
    place(DAD, (-2.6, 3.2, 0.25), 10); set_expr(DAD, 'cheer'); cheer(DAD, 1, n, jump=False)
    place(GRAN, (2.6, 3.0, 0.25), -10); set_expr(GRAN, 'happy'); idle(GRAN, n)
    ring = [(math.cos(a) * 6.8, 1.5 + math.sin(a) * 6.0) for a in [R(10 + k * 23) for k in range(8)]] + [(math.cos(a) * 9.6, 1.5 + math.sin(a) * 8.4) for a in [R(4 + k * 17) for k in range(11)]]
    for i, (x, y) in enumerate(ring):
        A = FOLK[i % len(FOLK)]; place(A, (x, y, 0.25), math.degrees(math.atan2(-x, -(1.5 - y)))); set_expr(A, 'cheer'); cheer(A, 1 + i % 5, n, phase=i % 2, jump=i % 3 == 0)
    segs(n, [(1, n, (0, -4.4, 5.0), (0, 1.5, 4.0), (0, -3.0, 4.9), (0, 1.5, 4.2), 30)])

@shot(27, 'morning')
def S27(s, n):
    lights_out()
    a = int(n * 0.45)
    place(FINN, (0, 1.5, 0.25), 0); set_expr(FINN, 'smile'); ted_hold(FINN, loc=(0.6, -0.55, -1.25))
    for f in range(1, a, 4): pose(FINN, f, armR=(-75, 0, -20), elR=(-20, 0, 0))
    place(PIP, (1.8, -1.2, 0.25), 20); set_expr(PIP, 'smile')
    pose(PIP, 1, armR=(-80, 0, 0), armL=(-80, 0, 0))
    for i, A in enumerate(FOLK[:10]):
        x = -9 + i * 2.0; place(A, (x, 9 + (i % 2) * 2, 0.25), 180); set_expr(A, 'cheer'); cheer(A, 1 + i % 4, n, phase=i % 2, jump=False)
    segs(n, [(1, a, (3.5, -6.5, 3.5), (1.0, 0.2, 3.0), (3.2, -6.0, 3.4), (1.0, 0.2, 3.0), 34),
             (a + 1, n, (3.2, -6.5, 2.9), (1.8, -1.2, 2.7), (2.8, -5.8, 2.8), (1.8, -1.2, 2.7), 40)], fstop=2.8)
    # teddy changes hands at the cut
    def hold_pip(): ted_hold(PIP, loc=(0.6, -0.55, -1.0))
    TEMP_PARENT.append((a + 1, hold_pip))
    for f in range(a + 1, n + 1, 4): pose(PIP, f, armR=(-60, 0, 25), armL=(-60, 0, -25), elR=(-80, 0, 0), elL=(-80, 0, 0))
TEMP_PARENT = []

@shot(28, 'morning')
def S28(s, n):
    lights_out()
    a = W(s, 5)   # 'forest'
    place(PIP, (1.8, -1.2, 0.25), 20); set_expr(PIP, 'smile', 1); set_expr(PIP, 'creepy', int(n * 0.35))
    ted_hold(PIP, loc=(0.6, -0.55, -1.0))
    pose(PIP, 1, armR=(-60, 0, 25), armL=(-60, 0, -25), elR=(-80, 0, 0), elL=(-80, 0, 0))
    ted_glow(1, 0.0, 0.0); ted_glow(a - 1, 0.0, 0.0); ted_glow(a + 2, 0.0, 1.0); ted_glow(a + 14, 0.0, 0.0)
    for i, A in enumerate(FOLK[:10]):
        x = -9 + i * 2.0; place(A, (x, 9 + (i % 2) * 2, 0.25), 180); set_expr(A, 'cheer'); cheer(A, 1 + i % 4, n, phase=i % 2, jump=False)
    bpy.context.view_layer.update()
    segs(n, [(1, n, (3.4, -4.9, 3.1), (1.75, -1.2, 3.0), (2.9, -4.1, 2.9), (1.75, -1.2, 2.85), 45, 55)], fstop=2.4)

# ---------------------------------------------------------------- render loop
def parse(sel):
    if sel == 'all': return sorted(SHOTS)
    out = []
    for part in sel.split(','):
        if '-' in part: a, b = part.split('-'); out += list(range(int(a), int(b) + 1))
        else: out.append(int(part))
    return out

def cut_frames(n):
    """frames at the middle of each camera segment (for tests)"""
    ad = TGT.animation_data
    if not ad or not ad.action: return [1, n]
    ks = sorted({int(kp.co[0]) for fc in _fcurves(ad.action) for kp in fc.keyframe_points})
    out = set()
    for i in range(0, len(ks) - 1, 2): out.add((ks[i] + ks[i + 1]) // 2)
    return sorted(out | {2, n - 1})

if __name__ == '__main__' or True:
    setup_render(int(os.environ.get('SN_SAMPLES', os.environ.get('LN_SAMPLES', '6' if TEST else '12'))))
    if SEL == 'look':
        reset_all(); set_time('night'); lights_out(False)
        for nm, l0, t0 in (('map', (10, -110, 90), (20, -10, 0)), ('lm', (-50, -9, 6), (-56, 0, 6))):
            LM['root'].location = G(-56, 0); LM['root'].rotation_euler = (0, 0, R(-90 + 30))
            cam(1, Vector(l0), Vector(t0), 28); scene.frame_set(1); scene.render.filepath = os.path.join(ROOT, f'look_{nm}.jpg'); bpy.ops.render.render(write_still=True)
        sys.exit(0)
    for sid in parse(SEL):
        s = SH(sid); fn, tm = SHOTS[sid]
        n = max(2, int(round((s['end'] - s['start'] + (TL[sid]['start'] - s['end'] if sid < len(TL) else 0.5)) * FPS)))
        d = os.path.join(OUT, f'{sid:02d}'); os.makedirs(d, exist_ok=True)
        done = len([x for x in os.listdir(d) if x.endswith('.jpg')])
        if done >= (3 if TEST else n) and not FORCE: print('skip', sid); continue
        reset_all(); rnd.seed(sid * 7); set_time(tm)
        fn(s, n); do_shake()
        scene.frame_start, scene.frame_end = 1, n
        if TEST: frames = cut_frames(n)
        elif os.environ.get('SN_FRAMES'):
            fa, fb = (int(v) for v in os.environ['SN_FRAMES'].split('-')); frames = range(max(1, fa), min(n, fb) + 1)
        else: frames = range(1, n + 1)
        for f in frames:
            for fp, fn_ in TEMP_PARENT:
                if f >= fp: fn_()
            scene.frame_set(f); scene.render.filepath = os.path.join(d, f'{f:04d}.jpg'); bpy.ops.render.render(write_still=True)
        TEMP_PARENT.clear()
        print('done shot', sid, n, flush=True)
