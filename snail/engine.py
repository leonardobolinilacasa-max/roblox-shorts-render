# "The Snail" engine: reuses the detailed town from blue_nose, new Roblox-style R15 characters, giant animals,
# ceremony hill, school, market, race track, bridge and volcano.
# Usage: Blender -b -P engine.py -- <all | 1,2 | 3-7 | lineup> [test] [force]
import bpy, bmesh, math, random, sys, os, json
from mathutils import Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
BN = os.path.join(os.path.dirname(ROOT), 'blue_nose')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['all']
SEL, TEST, FORCE = argv[0], ('test' in argv), ('force' in argv)
TL = json.load(open(os.path.join(ROOT, 'timeline.json')))
OUT = os.path.join(ROOT, 'shots_test' if TEST else 'shots')

# ---------------------------------------------------------------- shared helpers from the blue_nose engine
src = open(os.path.join(BN, 'town2.py')).read().split('\n')
FONT_PATH = os.environ.get('SN_FONT', os.path.join(os.path.dirname(ROOT), 'fonts', 'Fredoka-Bold.ttf'))  # free (OFL), same on Mac and GitHub
R = math.radians
helpers = '\n'.join(src[14:113])        # scene reset, lin, M, box, prism, prim, poly, stroke, text, key
exec(helpers)
FPS = 30; R = math.radians
chars = open(os.path.join(BN, 'v2_chars.py')).read().split('\n')
exec('\n'.join(chars[0:35]))           # Mc, Mskin, dk
STORE = Vector((3000, 0, 0))
LAMPS = []
world_src = open(os.path.join(BN, 'v2_world.py')).read().split('\n')
exec('\n'.join(world_src[0:520]))      # procedural materials, window/house/shop/trees/props, hills, grass, build_town

# ---------------------------------------------------------------- sky, lights, camera
exec('\n'.join(world_src[520:554]))    # world_v2() -> WV2
sd = bpy.data.lights.new('sun', 'SUN'); SUN = link(bpy.data.objects.new('sun', sd)); sd.angle = R(3)
rd = bpy.data.lights.new('rim', 'SUN'); RIM = link(bpy.data.objects.new('rim', rd)); rd.use_shadow = False
RIM.rotation_euler = (R(60), 0, R(160))
cd = bpy.data.cameras.new('cam'); CAM = link(bpy.data.objects.new('cam', cd)); scene.camera = CAM
TGT = empty('tgt')
c = CAM.constraints.new('TRACK_TO'); c.target = TGT; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
cd.dof.use_dof = True; cd.dof.focus_object = TGT; cd.clip_end = 1200
fd = bpy.data.lights.new('camfill', 'POINT'); fd.energy = 0; fd.color = lin('#FFE2B8'); fd.shadow_soft_size = 1.0
link(bpy.data.objects.new('camfill', fd), CAM, (0.6, 0.8, 0))

def set_time(t):
    sel, bg = WV2['sel'], WV2['bg']
    scene.view_settings.exposure = 0.55 if t == 'day' else 0.75
    if t == 'day':
        sel.inputs[0].default_value = 0.0; bg.inputs['Strength'].default_value = 0.7
        sd.energy = 5.6; sd.color = lin('#FFDDB0'); SUN.rotation_euler = (R(58), 0, R(-30))
        rd.energy = 1.5; rd.color = lin('#BFD8FF'); fd.energy = 0
        for m in (WIN_ON, WIN_DIM):
            bsdf(m).inputs['Base Color'].default_value = (*lin('#2C3E57'), 1); bsdf(m).inputs['Emission Strength'].default_value = 0.0
    elif t == 'storm':
        sel.inputs[0].default_value = 0.0; bg.inputs['Strength'].default_value = 0.75
        sd.energy = 2.4; sd.color = lin('#B8C8F0'); SUN.rotation_euler = (R(50), 0, R(-40))
        rd.energy = 3.5; rd.color = lin('#A9BDFF'); fd.energy = 350
        for m, s in ((WIN_ON, 4.0), (WIN_DIM, 2.0)):
            bsdf(m).inputs['Base Color'].default_value = (*lin('#FFD9A0'), 1)
            bsdf(m).inputs['Emission Color'].default_value = (*lin('#FFC983'), 1); bsdf(m).inputs['Emission Strength'].default_value = s
        for lm, ld in LAMPS: bsdf(lm).inputs['Emission Color'].default_value = (*lin('#FFD89A'), 1); bsdf(lm).inputs['Emission Strength'].default_value = 10; ld.energy = 600
    if t == 'day':
        for lm, ld in LAMPS: bsdf(lm).inputs['Emission Strength'].default_value = 0; ld.energy = 0
    # storm sky tint
    rp = [n for n in scene.world.node_tree.nodes if n.type == 'VALTORGB']
    for r_ in rp:
        e = r_.color_ramp.elements
        if abs(e[0].position - 0.5) < 0.01:
            if t == 'storm': e[0].color = (*lin('#8E9BB0'), 1); e[1].color = (*lin('#3E4A62'), 1)
            else: e[0].color = (*lin('#A8D8FF'), 1); e[1].color = (*lin('#1C5ED8'), 1)

def cam(f, loc, tgt, lens=None, cut=False):
    CAM.location = loc; CAM.keyframe_insert('location', frame=f)
    TGT.location = tgt; TGT.keyframe_insert('location', frame=f)
    if lens: cd.lens = lens; cd.keyframe_insert('lens', frame=f)
def cam2(n, l0, t0, l1, t1, lens0=35, lens1=None, fstop=4.0, f0=1):
    cd.dof.aperture_fstop = fstop
    cam(f0, l0, t0, lens0); cam(n, l1, t1, lens1 or lens0)
def cut(f, l0, t0, l1, t1, f1, lens0=35, lens1=None, fstop=None):
    """hard camera cut at frame f, then move until f1"""
    scene.frame_set(f - 1)
    cam(f - 1, CAM.location.copy(), TGT.location.copy(), cd.lens)
    cam(f, l0, t0, lens0); cam(f1, l1, t1, lens1 or lens0)
    if fstop: cd.dof.aperture_fstop = fstop
    for ob in (CAM, TGT, cd):
        ad = ob.animation_data
        if not ad or not ad.action: continue
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - (f - 1)) < 0.01: kp.interpolation = 'CONSTANT'
def _fcurves(action):
    try: return list(action.fcurves)
    except Exception: pass
    out = []
    try:
        for lay in action.layers:
            for st in lay.strips:
                for cb in st.channelbags: out += list(cb.fcurves)
    except Exception: pass
    return out

# ---------------------------------------------------------------- Roblox-style R15 avatar
FACE_IMG = {}
def face_mat(name):
    k = 'face_' + name
    if k in bpy.data.materials: return bpy.data.materials[k]
    m = bpy.data.materials.new(k); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    im = nt.nodes.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(os.path.join(ROOT, 'faces', name + '.png'))
    im.interpolation = 'Cubic'
    nt.links.new(im.outputs['Color'], b.inputs['Base Color']); nt.links.new(im.outputs['Alpha'], b.inputs['Alpha'])
    b.inputs['Roughness'].default_value = 0.45
    try: m.surface_render_method = 'BLENDED'
    except Exception: pass
    try: m.blend_method = 'HASHED'
    except Exception: pass
    return m

def plane(name, w, h, mat, parent, loc):
    bm = bmesh.new()
    vs = [bm.verts.new((x * w / 2, 0, z * h / 2)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new(vs); uv = bm.loops.layers.uv.new()
    for lp, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): lp[uv].uv = (u, v)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me), parent, loc); ob.data.materials.append(mat); return ob

ALL = []; ACT = {}
EXPRS = ['smile', 'grin', 'happy', 'laugh', 'surprised', 'shock', 'sad', 'worried', 'angry', 'shout', 'smug', 'deadpan', 'determined', 'cheer', 'baby']

def avatar(name, skin='#F2C29B', shirt='#3BAA4A', pants='#2F4F8A', shoes='#F4F4F4', hair='#4A2E1C', hairstyle='spiky',
           top='hoodie', scale=1.0, exprs=('smile', 'grin', 'happy', 'surprised', 'sad', 'worried', 'shock', 'determined', 'laugh', 'cheer'),
           sleeve='long', hat=None, acc=None):
    sk = Mskin(skin); sh = Mc(shirt, 0.8, 0.1, name=f'sh_{shirt}'); pa = Mc(pants, 0.8, 0.12, name=f'pa_{pants}')
    trim = Mc(dk(shirt, 0.78), 0.8, 0.1, name=f'tr_{shirt}'); so = M(shoes, 0.5); sole = M('#2A2A2A', 0.7)
    hm = Mc(hair, 0.55, 0.25, 30.0, name=f'hair_{hair}')
    root = empty(name, None, STORE)
    hip = empty(name + '_hip', root, (0, 0, 2.0))
    body = empty(name + '_body', hip, (0, 0, 0))
    # torso (UpperTorso + LowerTorso split)
    box('ltorso', (1.9, 0.95, 0.55), (0, 0, 0.28), pa if top != 'suit' else sh, body, bevel=0.06)
    box('utorso', (2.0, 1.0, 1.5), (0, 0, 1.25), sh, body, bevel=0.08)
    if top in ('hoodie', 'jacket'):
        box('hem', (2.02, 1.02, 0.16), (0, 0, 0.56), trim, body, bevel=0.05)
    if top == 'hoodie':
        box('pocket', (1.1, 0.06, 0.45), (0, -0.51, 0.85), trim, body, bevel=0.04)
        box('hood', (1.5, 0.55, 0.45), (0, 0.42, 2.02), trim, body, bevel=0.2)
        for dx in (-0.22, 0.22): box('string', (0.05, 0.04, 0.5), (dx, -0.52, 1.6), M('#F2F2F2', 0.5), body)
    elif top == 'jacket':
        box('zip', (0.05, 0.05, 1.45), (0, -0.52, 1.22), M('#C9CDD2', 0.3, 0.9), body)
        for s in (-1, 1): box('lapel', (0.5, 0.06, 0.6), (s * 0.3, -0.52, 1.7), trim, body, bevel=0.03)
    elif top == 'suit':
        box('shirtv', (0.5, 0.05, 0.8), (0, -0.52, 1.6), M('#FFFFFF', 0.5), body)
        box('tie', (0.18, 0.06, 0.7), (0, -0.55, 1.5), M('#C62828', 0.4), body)
        box('belt', (2.02, 1.02, 0.14), (0, 0, 0.55), M('#1C1C1C', 0.4), body)
    elif top == 'tee':
        box('logo', (0.9, 0.05, 0.16), (0, -0.52, 1.45), M('#FFFFFF', 0.6), body); box('logo2', (0.9, 0.05, 0.16), (0, -0.52, 1.15), M('#FFFFFF', 0.6), body)
    elif top == 'onesie':
        box('bib', (1.2, 0.05, 0.8), (0, -0.52, 1.1), M('#FFFFFF', 0.6), body, bevel=0.1)
    # neck/head
    neck = empty(name + '_neck', body, (0, 0, 2.0))
    box('head', (1.25, 1.2, 1.2), (0, 0, 0.62), sk, neck, bevel=0.32)
    faces = {}
    for e in exprs:
        fp = plane('face_' + e, 1.0, 1.0, face_mat(e), neck, (0, -0.603, 0.6)); fp.hide_render = True; faces[e] = fp
    faces[exprs[0]].hide_render = False
    # hair
    def hb(sz, c, bev=0.12): return box('hair', sz, c, hm, neck, bevel=bev)
    if hairstyle == 'spiky':
        hb((1.36, 1.3, 0.38), (0, 0.02, 1.2))
        for i, (x, z, rz) in enumerate(((-0.45, 1.42, 20), (-0.1, 1.5, -5), (0.25, 1.46, -18), (0.5, 1.38, -30))):
            s_ = box('spike', (0.42, 0.9, 0.36), (0, 0, 0), hm, neck, bevel=0.1); s_.location = (x, 0.05, z); s_.rotation_euler = (0, R(rz), 0)
        hb((0.5, 0.18, 0.35), (-0.3, -0.6, 1.05)); hb((0.45, 0.18, 0.28), (0.25, -0.6, 1.08))
        hb((0.2, 1.2, 0.6), (-0.66, 0.05, 0.9)); hb((0.2, 1.2, 0.6), (0.66, 0.05, 0.9))
    elif hairstyle == 'short':
        hb((1.34, 1.28, 0.3), (0, 0.02, 1.2)); hb((1.34, 0.25, 0.75), (0, 0.55, 0.85))
        hb((0.18, 1.0, 0.45), (-0.65, 0.1, 0.95)); hb((0.18, 1.0, 0.45), (0.65, 0.1, 0.95)); hb((1.2, 0.16, 0.2), (0, -0.58, 1.17))
    elif hairstyle == 'long':
        hb((1.4, 1.32, 0.38), (0, 0.02, 1.2)); hb((1.42, 0.3, 1.6), (0, 0.55, 0.45))
        hb((0.22, 1.0, 1.3), (-0.7, 0.15, 0.55)); hb((0.22, 1.0, 1.3), (0.7, 0.15, 0.55))
        for x in (-0.38, 0, 0.38): hb((0.42, 0.18, 0.3), (x, -0.6, 1.1))
    elif hairstyle == 'bun':
        hb((1.36, 1.3, 0.34), (0, 0.02, 1.2)); prim('uv_sphere', hm, (0, 0.25, 1.6), (0.38, 0.38, 0.36), parent=neck, smooth=True)
        hb((1.36, 0.25, 0.7), (0, 0.55, 0.9))
    elif hairstyle == 'curly':
        for x in (-0.45, 0, 0.45):
            for y in (-0.35, 0.1, 0.5):
                prim('uv_sphere', hm, (x, y, 1.25), (0.36, 0.36, 0.3), parent=neck, smooth=True, segments=12, ring_count=8)
    elif hairstyle == 'twins':   # same hair for twins: cap + fringe
        hb((1.36, 1.3, 0.36), (0, 0.02, 1.2)); hb((1.3, 0.2, 0.28), (0, -0.6, 1.1))
        hb((0.2, 1.2, 0.7), (-0.66, 0.05, 0.85)); hb((0.2, 1.2, 0.7), (0.66, 0.05, 0.85))
    elif hairstyle == 'tuft':
        prim('cone', hm, (0, -0.1, 1.42), (0.15, 0.15, 0.3), parent=neck, vertices=8)
    elif hairstyle == 'bald':
        pass
    if hat == 'tophat':
        box('brim', (1.8, 1.7, 0.1), (0, 0, 1.28), M('#1A1A1A', 0.4), neck, bevel=0.04)
        box('top', (1.2, 1.15, 1.2), (0, 0, 1.9), M('#1A1A1A', 0.4), neck, bevel=0.06)
        box('band', (1.22, 1.17, 0.18), (0, 0, 1.42), M('#C62828', 0.4), neck)
    elif hat == 'cap':
        box('cap', (1.36, 1.3, 0.4), (0, 0.02, 1.32), M(shirt, 0.6), neck, bevel=0.14)
        box('visor', (1.1, 0.7, 0.08), (0, -0.85, 1.18), M(shirt, 0.6), neck, bevel=0.04)
    elif hat == 'helmet':
        box('helmet', (1.45, 1.4, 0.55), (0, 0.02, 1.25), M('#E53935', 0.3), neck, bevel=0.22)
        box('stripe', (0.2, 1.42, 0.57), (0, 0.02, 1.25), M('#FFFFFF', 0.3), neck)
    if acc == 'glasses':
        for x in (-0.3, 0.3): box('lens', (0.42, 0.04, 0.3), (x, -0.63, 0.66), M('#202020', 0.2, alpha=0.9), neck)
        box('bridge', (0.2, 0.04, 0.05), (0, -0.63, 0.7), M('#202020', 0.3), neck)
    # arms: shoulder -> upper -> elbow -> lower -> hand
    shp, elb = {}, {}
    for s, side in ((-1, 'R'), (1, 'L')):
        sp_ = empty(f'{name}_sh{side}', body, (s * 1.47, 0, 1.85)); shp[side] = sp_
        box('uarm', (0.9, 0.9, 1.0), (0, 0, -0.48), sh, sp_, bevel=0.08)
        el = empty(f'{name}_el{side}', sp_, (0, 0, -0.98)); elb[side] = el
        box('larm', (0.86, 0.86, 0.78), (0, 0, -0.38), sh if sleeve == 'long' else sk, el, bevel=0.08)
        if sleeve == 'long': box('cuff', (0.9, 0.9, 0.14), (0, 0, -0.72), trim, el, bevel=0.04)
        box('hand', (0.84, 0.84, 0.3), (0, 0, -0.92), sk, el, bevel=0.1)
    # legs: hip -> upper -> knee -> lower -> foot
    hp_, kn = {}, {}
    for s, side in ((-1, 'R'), (1, 'L')):
        h_ = empty(f'{name}_hip{side}', hip, (s * 0.5, 0, 0.0)); hp_[side] = h_
        box('uleg', (0.92, 0.95, 1.0), (0, 0, -0.5), pa, h_, bevel=0.07)
        k_ = empty(f'{name}_kn{side}', h_, (0, 0, -1.0)); kn[side] = k_
        box('lleg', (0.9, 0.93, 0.72), (0, 0, -0.36), pa, k_, bevel=0.07)
        box('shoe', (0.95, 1.12, 0.3), (0, -0.07, -0.85), so, k_, bevel=0.1)
        box('sole', (0.97, 1.14, 0.08), (0, -0.07, -0.97), sole, k_)
    root.scale = (scale,) * 3
    A = dict(root=root, hip=hip, body=body, neck=neck, faces=faces, sh=shp, el=elb, hp=hp_, kn=kn, name=name, scale=scale)
    ALL.append(A); ACT[name] = A
    return A

def set_expr(A, e, f=None):
    if e not in A['faces']: e = 'smile' if 'smile' in A['faces'] else list(A['faces'])[0]
    for k, fp in A['faces'].items():
        fp.hide_render = (k != e)
        if f is not None: fp.keyframe_insert('hide_render', frame=f)

def talk(A, f0, f1, a='grin', b='smile', step=4):
    for i, f in enumerate(range(f0, f1, step)): set_expr(A, a if i % 2 == 0 else b, f)
    set_expr(A, b, f1)

def place(A, loc, rz=0):
    A['root'].location = loc; A['root'].rotation_euler = (0, 0, R(rz))

JOINTS = ('body', 'neck', 'hip')
def reset_all():
    for A in ALL:
        if A['root'].parent is not None: A['root'].parent = None
    for o in scene.objects: o.animation_data_clear()
    for m in bpy.data.materials:
        if m.node_tree: m.node_tree.animation_data_clear()
    cd.animation_data_clear(); cd.lens = 35; cd.dof.aperture_fstop = 4.0
    for A in ALL:
        A['root'].location = STORE; A['root'].rotation_euler = (0, 0, 0); A['root'].scale = (A['scale'],) * 3
        for p in [A['body'], A['neck'], A['hip']] + list(A['sh'].values()) + list(A['el'].values()) + list(A['hp'].values()) + list(A['kn'].values()):
            p.rotation_euler = (0, 0, 0)
        A['body'].location = (0, 0, 0); A['hip'].location = (0, 0, 2.0)
        set_expr(A, list(A['faces'])[0])
    for B in BEASTS.values():
        B['root'].location = STORE; B['root'].rotation_euler = (0, 0, 0); B['root'].scale = (B['scale'],) * 3
    for o in PROPS_RESET: o[0].location = o[1]; o[0].rotation_euler = o[2]; o[0].scale = o[3]
    for f in FLYING: f.location = STORE
    snail_glow(None, 0.0)

def key_rot(ob, f, rot): ob.rotation_euler = [R(a) for a in rot]; ob.keyframe_insert('rotation_euler', frame=f)

def pose(A, f, armR=None, armL=None, legR=None, legL=None, elR=None, elL=None, knR=None, knL=None, neck=None, body=None, tilt=None, lift=None):
    if armR is not None: key_rot(A['sh']['R'], f, armR)
    if armL is not None: key_rot(A['sh']['L'], f, armL)
    if elR is not None: key_rot(A['el']['R'], f, elR)
    if elL is not None: key_rot(A['el']['L'], f, elL)
    if legR is not None: key_rot(A['hp']['R'], f, legR)
    if legL is not None: key_rot(A['hp']['L'], f, legL)
    if knR is not None: key_rot(A['kn']['R'], f, knR)
    if knL is not None: key_rot(A['kn']['L'], f, knL)
    if neck is not None: key_rot(A['neck'], f, neck)
    if tilt is not None: key_rot(A['body'], f, tilt)
    if lift is not None: A['hip'].location = (0, 0, 2.0 + lift); A['hip'].keyframe_insert('location', frame=f)

def idle(A, n, phase=0.0, amp=1.0, f0=1):
    for f in range(f0, n + 1, 5):
        t = f / 30 + phase
        pose(A, f, armR=(3 * math.sin(t * 2), 5 * amp, 0), armL=(-3 * math.sin(t * 2), -5 * amp, 0), elR=(-8, 0, 0), elL=(-8, 0, 0),
             neck=(3 * math.sin(t * 1.3), 0, 5 * math.sin(t * 0.9)), tilt=(1.5 * math.sin(t * 1.7), 0, 0), lift=0.03 * math.sin(t * 2.4))

def walk(A, f0, f1, p0, p1, rz=None, period=18, amp=32, run=False, phase=0.0):
    p0, p1 = Vector(p0), Vector(p1)
    if rz is None: rz = math.degrees(math.atan2(-(p1.x - p0.x), (p1.y - p0.y))) + 180
    A['root'].location = p0; A['root'].rotation_euler = (0, 0, R(rz)); A['root'].keyframe_insert('location', frame=f0); A['root'].keyframe_insert('rotation_euler', frame=f0)
    A['root'].location = p1; A['root'].keyframe_insert('location', frame=f1)
    for fc in _fcurves(A['root'].animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    if run: amp, period = 55, 12
    for f in range(f0, f1 + 1, 3):
        s = math.sin((f - f0) / period * 2 * math.pi + phase)
        c_ = math.cos((f - f0) / period * 2 * math.pi + phase)
        pose(A, f, armR=(-amp * s, 0, -3), armL=(amp * s, 0, 3), elR=(-20 - (40 if run else 10) * max(0, s), 0, 0), elL=(-20 - (40 if run else 10) * max(0, -s), 0, 0),
             legR=(amp * s, 0, 0), legL=(-amp * s, 0, 0), knR=((55 if run else 32) * max(0, c_), 0, 0),
             knL=((55 if run else 32) * max(0, -c_), 0, 0), lift=0.09 * abs(c_) * (2 if run else 1), tilt=((12 if run else 2), 0, 0))

def cheer(A, f0, f1, phase=0, jump=True):
    for i, f in enumerate(range(f0, f1 + 1, 6)):
        up = (i + phase) % 2 == 0
        pose(A, f, armR=(0, 160 if up else 125, 0), armL=(0, -160 if up else -125, 0), elR=(0, 10, 0), elL=(0, -10, 0),
             lift=(0.35 if up and jump else 0.0), knR=(25 if not up and jump else 0, 0, 0), knL=(25 if not up and jump else 0, 0, 0))

def wave(A, f0, f1, side='R'):
    s = -1 if side == 'R' else 1
    for i, f in enumerate(range(f0, f1 + 1, 5)):
        kw = {('arm' + side): (0, -s * 150, 0), ('el' + side): (0, -s * (25 if i % 2 else -25), 0)}
        pose(A, f, **kw)

def point(A, f, side='R', up=0):
    s = -1 if side == 'R' else 1
    pose(A, f, **{('arm' + side): (-90 - up, 0, s * 8), ('el' + side): (0, 0, 0)})

def ride(A, f=1, lean=0):
    """sitting astride pose"""
    pose(A, f, legR=(-75, 0, -18), legL=(-75, 0, 18), knR=(80, 0, 0), knL=(80, 0, 0), armR=(-40, 0, -10), armL=(-40, 0, 10),
         elR=(-30, 0, 0), elL=(-30, 0, 0), tilt=(lean, 0, 0))

def mount(A, B, seat='seat'):
    """parent avatar root to a beast's seat empty"""
    bs = B['root'].scale[0]
    A['root'].parent = B[seat]; A['root'].matrix_parent_inverse.identity()
    A['root'].location = (0, 0, 0.2 - 2.0 * A['scale'] / bs); A['root'].rotation_euler = (0, 0, 0)
    A['root'].scale = (A['scale'] / bs,) * 3
def unmount(A):
    mw = A['root'].matrix_world.copy(); A['root'].parent = None

def head_pos(A):
    bpy.context.view_layer.update()
    return A['neck'].matrix_world @ Vector((0, 0, 0.6))
def hp_at(A, f):
    scene.frame_set(f); return head_pos(A)
def front(A, dist, side=0.0, up=0.0):
    bpy.context.view_layer.update()
    hp = head_pos(A); m = A['root'].matrix_world.to_3x3().normalized()
    f = m @ Vector((0, -1, 0)); rgt = m @ Vector((-1, 0, 0)); f.z = 0; f.normalize(); rgt.z = 0; rgt.normalize()
    return hp + f * dist + rgt * side + Vector((0, 0, up))

# ---------------------------------------------------------------- giant animals
BEASTS = {}; PROPS_RESET = []; FLYING = []
def sph(mat, loc, sc, parent=None, rot=(0, 0, 0), seg=24):
    return prim('uv_sphere', mat, loc, sc, rot=rot, parent=parent, smooth=True, segments=seg, ring_count=seg // 2)
def beast_eye(parent, loc, r=0.5, look=(0, -1, 0)):
    e = sph(M('#FFFFFF', 0.15, emit=0.15), loc, (r, r, r), parent)
    p = sph(M('#111111', 0.1), (loc[0] + look[0] * r * 0.55, loc[1] + look[1] * r * 0.6, loc[2] + r * 0.1), (r * 0.55, r * 0.45, r * 0.7), parent)
    sph(M('#FFFFFF', 0.1, emit=2.0), (loc[0] + look[0] * r * 0.85 + r * 0.12, loc[1] + look[1] * r * 0.95, loc[2] + r * 0.35), (r * 0.15,) * 3, parent, seg=10)
    return e

def make_eagle(scale=1.0):
    br = Mc('#A0682F', 0.7, 0.2, 20, name='eagle_br'); wh = Mc('#F4F1EA', 0.7, 0.15, 20, name='eagle_wh'); ye = M('#F2B01E', 0.4)
    root = empty('eagle', None, STORE); body = empty('eagle_body', root, (0, 0, 4.0))
    sph(br, (0, 0.3, 0), (2.0, 3.2, 1.9), body)
    head = empty('eagle_head', body, (0, -2.8, 1.4)); sph(wh, (0, 0, 0), (1.25, 1.35, 1.25), head)
    prim('cone', ye, (0, -1.5, -0.2), (0.45, 0.45, 0.9), rot=(80, 0, 0), parent=head, vertices=12)
    for s in (-1, 1): beast_eye(head, (s * 0.65, -0.85, 0.35), 0.32, (s * 0.3, -1, 0))
    box('brow', (1.6, 0.4, 0.2), (0, -0.95, 0.75), br, head, bevel=0.06)
    wings = {}
    for s, side in ((-1, 'R'), (1, 'L')):
        w0 = empty(f'eagle_w{side}', body, (s * 1.6, 0, 0.6)); wings[side] = w0
        box('wing1', (4.0, 2.6, 0.3), (s * 2.0, 0.4, 0), br, w0, bevel=0.12)
        w1 = empty(f'eagle_wt{side}', w0, (s * 4.0, 0, 0)); wings[side + 't'] = w1
        box('wing2', (4.0, 2.2, 0.24), (s * 2.0, 0.6, 0), br, w1, bevel=0.1)
        for k in range(4): box('feather', (0.6, 2.2, 0.16), (s * (3.0 + k * 0.6), 1.8, 0), dk('#6B4A2E', 0.8) and M(dk('#6B4A2E', 0.75), 0.7), w1, bevel=0.05)
    for k in range(5): f_ = box('tail', (0.7, 2.6, 0.2), (0, 0, 0), wh, body, bevel=0.06); f_.location = ((k - 2) * 0.45, 3.6, -0.2); f_.rotation_euler = (R(-10), 0, R((k - 2) * 12))
    for s in (-1, 1):
        box('leg', (0.5, 0.5, 1.6), (s * 0.8, 0.4, -2.2), ye, body); box('claw', (0.9, 1.1, 0.3), (s * 0.8, 0.1, -3.0), ye, body, bevel=0.08)
    seat = empty('eagle_seat', body, (0, 0.6, 1.75)); box('saddle', (1.8, 1.6, 0.3), (0, 0, -0.1), M('#7A1F1F', 0.5), seat, bevel=0.1)
    B = dict(root=root, body=body, head=head, wings=wings, seat=seat, scale=scale); root.scale = (scale,) * 3; BEASTS['eagle'] = B; return B

def flap(B, f0, f1, period=16, amp=38, phase=0):
    for f in range(f0, f1 + 1, 2):
        s = math.sin((f - f0) / period * 2 * math.pi + phase)
        for side, sg in (('R', 1), ('L', -1)):
            key_rot(B['wings'][side], f, (0, sg * amp * s, 0)); key_rot(B['wings'][side + 't'], f, (0, sg * amp * 0.6 * math.sin((f - f0) / period * 2 * math.pi + phase - 0.8), 0))
        B['body'].location = (0, 0, 4.0 + 0.35 * -s); B['body'].keyframe_insert('location', frame=f)

def make_shark(scale=1.0, name='shark'):
    gr = Mc('#6F8796', 0.35, 0.05, 30, name='shark_g'); wb = M('#F3F3F0', 0.4)
    root = empty(name, None, STORE); body = empty(name + '_body', root, (0, 0, 2.3))
    sph(gr, (0, 0, 0), (1.7, 4.4, 1.55), body)
    sph(wb, (0, -0.2, -0.55), (1.45, 3.9, 1.0), body)
    prim('cone', gr, (0, 0.6, 1.9), (0.9, 0.35, 1.3), rot=(-20, 0, 0), parent=body, vertices=4)
    tail = empty(name + '_tail', body, (0, 4.1, 0.1))
    prim('cone', gr, (0, 0.8, 0.9), (0.25, 0.7, 1.4), rot=(-30, 0, 0), parent=tail, vertices=4)
    prim('cone', gr, (0, 0.6, -0.6), (0.25, 0.6, 0.9), rot=(-150, 0, 0), parent=tail, vertices=4)
    for s in (-1, 1):
        f_ = prim('cone', gr, (s * 1.6, -0.8, -0.6), (0.25, 0.8, 1.2), rot=(0, s * 70, 0), parent=body, vertices=4)
        beast_eye(body, (s * 1.05, -3.0, 0.45), 0.42, (s * 0.4, -1, 0))
        for k in range(3): box('gill', (0.06, 0.12, 0.6), (s * 1.62, -1.8 + k * 0.35, 0.1), M('#4D6170', 0.5), body)
    # mouth with teeth
    box('mouth', (1.6, 0.2, 0.35), (0, -4.15, -0.35), M('#3A1416', 0.6), body, bevel=0.1)
    for k in range(7): prim('cone', M('#FFFFFF', 0.3), (-0.6 + k * 0.2, -4.24, -0.2), (0.08, 0.08, 0.16), rot=(180, 0, 0), parent=body, vertices=4)
    wheels = []
    for wy in (-2.5, 2.5):
        for s in (-1, 1):
            w = prim('cylinder', M('#15171B', 0.6), (s * 1.75, wy, -1.55), (0.85, 0.85, 0.4), rot=(0, 90, 0), parent=body, vertices=20)
            prim('cylinder', M('#D7DBE0', 0.2, 1.0), (s * 1.97, wy, -1.55), (0.45, 0.45, 0.05), rot=(0, 90, 0), parent=body, vertices=16)
            wheels.append(w)
    seat = empty(name + '_seat', body, (0, 0.4, 1.35)); box('saddle', (1.5, 1.6, 0.3), (0, 0, -0.05), M('#222222', 0.5), seat, bevel=0.1)
    seat2 = empty(name + '_seat2', body, (0, 1.9, 1.15)); box('saddle2', (1.5, 1.5, 0.3), (0, 0, -0.05), M('#222222', 0.5), seat2, bevel=0.1)
    B = dict(root=root, body=body, tail=tail, seat=seat, seat2=seat2, scale=scale, wheels=wheels); root.scale = (scale,) * 3; BEASTS[name] = B; return B

def make_whale(scale=1.0):
    bl = Mc('#3E6FD8', 0.4, 0.05, 12, name='whale_b'); wb = M('#EAF1FA', 0.5)
    root = empty('whale', None, STORE); body = empty('whale_body', root, (0, 0, 0))
    sph(bl, (0, 0, 0), (5.5, 12.0, 5.0), body, seg=32)
    sph(wb, (0, -1.5, -2.2), (4.6, 9.8, 3.1), body, seg=32)
    for k in range(8): box('groove', (4.0, 0.12, 0.08), (0, -7 + k * 1.1, -4.6 + abs(k - 4) * 0.08), M('#C9D6E8', 0.5), body)
    tail = empty('whale_tail', body, (0, 11.5, 0.6))
    box('tailstem', (2.0, 4.0, 1.6), (0, 1.8, 0), bl, tail, bevel=0.6)
    for s in (-1, 1): f_ = box('fluke', (4.5, 2.6, 0.4), (s * 2.3, 4.0, 0), bl, tail, bevel=0.18); f_.rotation_euler = (0, 0, R(-s * 18))
    fins = {}
    for s, side in ((-1, 'R'), (1, 'L')):
        fn = empty('whale_fin' + side, body, (s * 4.8, -3.0, -1.8)); fins[side] = fn
        f_ = box('fin', (4.0, 1.8, 0.35), (s * 1.8, 0, 0), bl, fn, bevel=0.15)
        beast_eye(body, (s * 4.2, -8.0, -0.4), 0.95, (s * 0.5, -1, 0))
    box('smile', (5.6, 0.2, 0.25), (0, -11.6, -1.4), M('#1D2E5A', 0.5), body, bevel=0.1)
    seat = empty('whale_seat', body, (0, -3.5, 5.0)); box('saddle', (2.6, 2.6, 0.5), (0, 0, 0), M('#C62828', 0.4), seat, bevel=0.15)
    box('saddlegold', (2.8, 2.8, 0.18), (0, 0, -0.22), M('#E3B341', 0.25, 1.0), seat)
    # spout drops (animated)
    spout = empty('whale_spout', body, (0, -9.0, 3.6))
    drops = [sph(M('#BFE8FF', 0.05, alpha=0.7), (rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), 0), (0.25,) * 3, spout, seg=8) for _ in range(14)]
    B = dict(root=root, body=body, tail=tail, fins=fins, seat=seat, spout=spout, drops=drops, scale=scale); root.scale = (scale,) * 3; BEASTS['whale'] = B; return B

def swim(B, f0, f1, period=60, amp=10):
    for f in range(f0, f1 + 1, 3):
        s = math.sin((f - f0) / period * 2 * math.pi)
        key_rot(B['tail'], f, (amp * s, 0, 0))
        for side, sg in (('R', 1), ('L', -1)): key_rot(B['fins'][side], f, (0, sg * 12 * s, 0))
        B['body'].location = (0, 0, 0.8 * s); B['body'].keyframe_insert('location', frame=f)
    for i, d in enumerate(B['drops']):
        for k in range(f0, f1, 24):
            t0 = k + (i * 3) % 24
            d.location = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), 0); d.keyframe_insert('location', frame=t0)
            d.location = (rnd.uniform(-2.5, 2.5), rnd.uniform(-2.5, 2.5), rnd.uniform(4, 6)); d.keyframe_insert('location', frame=t0 + 12)
            d.location = (d.location.x * 1.6, d.location.y * 1.6, 1.0); d.keyframe_insert('location', frame=t0 + 23)

def make_horse(scale=1.0, name='horse', col='#8B5A2B', mane='#2B1B10'):
    hc = Mc(col, 0.6, 0.12, 25, name=f'h_{col}'); mn = Mc(mane, 0.6, 0.2, 25, name=f'hm_{mane}')
    root = empty(name, None, STORE); body = empty(name + '_body', root, (0, 0, 3.0))
    box('torso', (1.6, 3.6, 1.6), (0, 0, 0), hc, body, bevel=0.5)
    neck = empty(name + '_neck', body, (0, -1.6, 0.6)); box('hneck', (1.0, 1.0, 2.0), (0, -0.3, 0.9), hc, neck, bevel=0.35)
    hd = box('hhead', (1.0, 2.0, 0.95), (0, -1.0, 1.8), hc, neck, bevel=0.35)
    box('snout', (0.85, 0.6, 0.7), (0, -2.0, 1.6), M(dk(col, 0.8), 0.6), neck, bevel=0.2)
    box('mane', (0.3, 1.2, 2.4), (0, 0.25, 1.4), mn, neck, bevel=0.12)
    for s in (-1, 1):
        prim('cone', hc, (s * 0.35, -0.6, 2.5), (0.18, 0.18, 0.35), parent=neck, vertices=4)
        beast_eye(neck, (s * 0.5, -1.4, 2.0), 0.2, (s * 0.6, -0.6, 0))
    legs = {}
    for k, (x, y) in enumerate(((-0.55, -1.3), (0.55, -1.3), (-0.55, 1.3), (0.55, 1.3))):
        lg = empty(f'{name}_leg{k}', body, (x, y, -0.6)); legs[k] = lg
        box('hleg', (0.45, 0.45, 2.0), (0, 0, -1.0), hc, lg, bevel=0.12); box('hoof', (0.5, 0.55, 0.3), (0, 0, -2.1), M('#2B2B2B', 0.5), lg, bevel=0.06)
    box('htail', (0.35, 0.35, 1.8), (0, 2.0, -0.5), mn, body, bevel=0.12).rotation_euler = (R(-25), 0, 0)
    seat = empty(name + '_seat', body, (0, -0.1, 0.85)); box('saddle', (1.7, 1.4, 0.25), (0, 0, 0), M('#5A2D0C', 0.5), seat, bevel=0.08)
    B = dict(root=root, body=body, neck=neck, legs=legs, seat=seat, scale=scale); root.scale = (scale,) * 3; BEASTS[name] = B; return B

def gallop(B, f0, f1, period=12):
    for f in range(f0, f1 + 1, 2):
        s = math.sin((f - f0) / period * 2 * math.pi)
        for k, lg in B['legs'].items(): key_rot(lg, f, ((35 if k in (0, 3) else -35) * s, 0, 0))
        B['body'].location = (0, 0, 3.0 + 0.25 * abs(s)); B['body'].keyframe_insert('location', frame=f)

SNAIL_MATS = {}
def make_snail(scale=1.0, name='snail', glow=True):
    bodym = Mc('#B7D36B', 0.25, 0.25, 18, name='snail_body'); b = bsdf(bodym); b.inputs['Emission Color'].default_value = (*lin('#9BFF6A'), 1)
    try: b.inputs['Subsurface Weight'].default_value = 0.2
    except Exception: pass
    shellm = Mc('#C9733A', 0.4, 0.15, 14, name='snail_shell'); stripe = M('#F5D28A', 0.4, name='snail_stripe')
    bsdf(stripe).inputs['Emission Color'].default_value = (*lin('#7CFFDA'), 1)
    if name == 'snail': SNAIL_MATS.update(body=bodym, stripe=stripe)
    root = empty(name, None, STORE); body = empty(name + '_body', root, (0, 0, 0))
    sph(bodym, (0, -0.5, 0.9), (2.2, 6.5, 1.0), body, seg=32)
    neck = empty(name + '_neck', body, (0, -5.4, 1.0))
    sph(bodym, (0, -0.2, 1.4), (1.5, 1.6, 2.0), neck)
    stalks = []
    for s in (-1, 1):
        st = empty('stalk', neck, (s * 0.6, -0.4, 3.0)); stalks.append(st)
        prim('cylinder', bodym, (0, 0, 0.8), (0.22, 0.22, 0.9), parent=st, vertices=12, smooth=True)
        beast_eye(st, (0, -0.15, 1.9), 0.55, (s * 0.1, -1, 0))
    box('smile', (1.1, 0.15, 0.12), (0, -1.55, 1.2), M('#2E3A12', 0.5), neck, bevel=0.05)
    shell = empty(name + '_shell', body, (0, 1.3, 3.4))
    sph(shellm, (0, 0, 0), (2.3, 2.9, 2.9), shell, seg=32)
    for sx in (-1, 1):
        for k, (r, off) in enumerate(((2.55, 0.55), (1.65, 1.35), (0.85, 1.95))):
            t_ = prim('torus', shellm, (0, 0, 0), (1, 1, 1), parent=shell, major_radius=r, minor_radius=r * 0.48, major_segments=40, minor_segments=18)
            t_.location = (sx * off, 0.15 * k, 0.12 * k); t_.rotation_euler = (0, R(90), 0)
            for pg in t_.data.polygons: pg.use_smooth = True
            g_ = prim('torus', stripe, (0, 0, 0), (1, 1, 1), parent=shell, major_radius=r * 1.0, minor_radius=r * 0.1, major_segments=40, minor_segments=8)
            g_.location = (sx * (off + r * 0.42), 0.15 * k, 0.12 * k); g_.rotation_euler = (0, R(90), 0)
    seat = empty(name + '_seat', shell, (0, -0.2, 2.95)); box('saddle', (1.8, 1.8, 0.35), (0, 0, 0), M('#2F5FD0', 0.5), seat, bevel=0.12)
    gl = bpy.data.lights.new(name + 'glow', 'POINT'); gl.energy = 0; gl.color = lin('#9BFFB0'); gl.shadow_soft_size = 2.0
    glow = link(bpy.data.objects.new('snailglow', gl), body, (0, -3, 3))
    B = dict(root=root, body=body, neck=neck, stalks=stalks, shell=shell, seat=seat, glowlight=gl, scale=scale); root.scale = (scale,) * 3
    BEASTS[name] = B; return B

def snail_glow(f, v):
    if not SNAIL_MATS: return
    b1, b2 = bsdf(SNAIL_MATS['body']), bsdf(SNAIL_MATS['stripe'])
    b1.inputs['Emission Strength'].default_value = v * 1.2; b2.inputs['Emission Strength'].default_value = v * 6.0
    BEASTS['snail']['glowlight'].energy = v * 2500
    if f is not None:
        b1.inputs['Emission Strength'].keyframe_insert('default_value', frame=f); b2.inputs['Emission Strength'].keyframe_insert('default_value', frame=f)
        BEASTS['snail']['glowlight'].keyframe_insert('energy', frame=f)

def slither(B, f0, f1, period=30):
    for f in range(f0, f1 + 1, 3):
        s = math.sin((f - f0) / period * 2 * math.pi)
        key_rot(B['neck'], f, (4 * s, 0, 3 * math.sin((f - f0) / 50)))
        for i, st in enumerate(B['stalks']): key_rot(st, f, (8 * math.sin((f - f0) / 14 + i), (i * 2 - 1) * 10, 0))
        B['body'].scale = (1, 1 + 0.04 * s, 1); B['body'].keyframe_insert('scale', frame=f)

def make_frog(scale=1.0):
    gm = Mc('#4CAF50', 0.35, 0.15, 20, name='frog'); root = empty('frog', None, STORE); body = empty('frog_body', root, (0, 0, 1.8))
    sph(gm, (0, 0, 0), (2.4, 2.8, 1.7), body); sph(M('#E8F5C8', 0.5), (0, -1.2, -0.5), (1.9, 1.6, 1.1), body)
    for s in (-1, 1):
        beast_eye(body, (s * 1.1, -1.4, 1.5), 0.6, (s * 0.3, -1, 0))
        box('fleg', (0.9, 2.2, 0.8), (s * 2.2, 0.8, -1.2), gm, body, bevel=0.3)
    box('mouth', (2.6, 0.15, 0.12), (0, -2.75, 0.2), M('#1B3B1C', 0.5), body)
    seat = empty('frog_seat', body, (0, 0.5, 1.7)); box('saddle', (1.6, 1.5, 0.3), (0, 0, 0), M('#F2C230', 0.5), seat, bevel=0.1)
    B = dict(root=root, body=body, seat=seat, scale=scale); root.scale = (scale,) * 3; BEASTS['frog'] = B; return B

def make_chicken(scale=1.0):
    wm = Mc('#FAFAFA', 0.7, 0.2, 25, name='chick'); root = empty('chicken', None, STORE); body = empty('chicken_body', root, (0, 0, 3.0))
    sph(wm, (0, 0.3, 0), (1.8, 2.4, 1.8), body); hd = sph(wm, (0, -1.8, 1.8), (1.0, 1.0, 1.1), body)
    prim('cone', M('#F2A31E', 0.4), (0, -2.9, 1.7), (0.3, 0.3, 0.5), rot=(90, 0, 0), parent=body, vertices=8)
    box('comb', (0.25, 0.9, 0.6), (0, -1.7, 3.0), M('#E53935', 0.4), body, bevel=0.1)
    for s in (-1, 1):
        beast_eye(body, (s * 0.6, -2.5, 2.0), 0.25, (s * 0.5, -1, 0))
        box('cleg', (0.25, 0.25, 1.8), (s * 0.7, 0.3, -2.0), M('#F2A31E', 0.4), body); box('cfoot', (0.7, 0.9, 0.15), (s * 0.7, 0.1, -2.9), M('#F2A31E', 0.4), body)
    seat = empty('chicken_seat', body, (0, 0.4, 1.75)); box('saddle', (1.4, 1.4, 0.25), (0, 0, 0), M('#3949AB', 0.5), seat, bevel=0.08)
    B = dict(root=root, body=body, seat=seat, scale=scale); root.scale = (scale,) * 3; BEASTS['chicken'] = B; return B

def make_rhino(scale=1.0):
    gm = Mc('#8E9AA6', 0.6, 0.25, 20, name='rhino'); root = empty('rhino', None, STORE); body = empty('rhino_body', root, (0, 0, 2.4))
    box('rtorso', (2.6, 4.6, 2.4), (0, 0, 0), gm, body, bevel=0.8); box('rhead', (1.7, 2.2, 1.6), (0, -3.0, -0.2), gm, body, bevel=0.5)
    prim('cone', M('#E8E0D0', 0.5), (0, -4.0, 0.6), (0.35, 0.35, 1.0), rot=(-20, 0, 0), parent=body, vertices=10)
    for s in (-1, 1):
        beast_eye(body, (s * 0.8, -3.6, 0.3), 0.2, (s * 0.7, -0.7, 0))
        for y in (-1.5, 1.5): box('rleg', (0.8, 0.8, 1.6), (s * 0.9, y, -1.6), gm, body, bevel=0.2)
    seat = empty('rhino_seat', body, (0, 0.2, 1.25)); box('saddle', (1.6, 1.5, 0.3), (0, 0, 0), M('#6A1B9A', 0.5), seat, bevel=0.1)
    B = dict(root=root, body=body, seat=seat, scale=scale); root.scale = (scale,) * 3; BEASTS['rhino'] = B; return B

# ---------------------------------------------------------------- props
def banner(x, y, z, w, h, text_, col, txtcol='#FFFFFF', rz=0, poles=True):
    e = empty('banner', None, (x, y, z)); e.rotation_euler = (0, 0, R(rz))
    box('bn', (w, 0.12, h), (0, 0, 0), Mc(col, 0.7, 0.05, name=f'bn_{col}'), e, bevel=0.03)
    box('bnb', (w + 0.2, 0.14, 0.18), (0, 0, h / 2), M('#F2F2F2', 0.5), e); box('bnb2', (w + 0.2, 0.14, 0.18), (0, 0, -h / 2), M('#F2F2F2', 0.5), e)
    t = text(text_, h * 0.48, M(txtcol, 0.4, emit=0.4), (0, -0.09, -h * 0.02), parent=e, extrude=0.03)
    if poles:
        for s in (-1, 1): box('bpole', (0.22, 0.22, z + h / 2 + 0.5), (s * (w / 2 + 0.25), 0, -(z) / 2 + h / 4 + 0.25), M('#D0D0D0', 0.3, 0.9), e)
    return e

def bunting(x0, x1, y, z, cols=('#E53935', '#FDD835', '#1E88E5', '#43A047', '#FB8C00', '#8E24AA')):
    n = int(abs(x1 - x0) / 0.9)
    for i in range(n):
        x = x0 + (x1 - x0) * i / n; zz = z - 0.8 * math.sin(math.pi * i / n)
        t = prim('cone', M(cols[i % len(cols)], 0.6), (x, y, zz - 0.35), (0.35, 0.05, 0.45), rot=(180, 0, 0), vertices=3)

def stall(x, y, rz, awn, fruit):
    e = empty('stall', None, (x, y, 0)); e.rotation_euler = (0, 0, R(rz))
    wd = Mwood('#A0703F', 0.2, 'stallwood')
    box('counter', (3.4, 1.4, 1.1), (0, 0, 0.55), wd, e, bevel=0.04)
    for sx in (-1.6, 1.6):
        for sy in (-0.6, 0.6): box('spost', (0.12, 0.12, 2.8), (sx, sy, 1.4), wd, e)
    for i in range(6): box('awn', (0.58, 1.8, 0.1), (-1.45 + i * 0.58, 0, 2.85), M(awn if i % 2 else '#FFFFFF', 0.6), e)
    crates = []
    for i in range(3):
        box('crate', (0.95, 1.0, 0.35), (-1.05 + i * 1.05, -0.1, 1.28), wd, e, bevel=0.03)
        for k in range(6):
            fr = sph(M(fruit[i % len(fruit)], 0.35), (-1.3 + i * 1.05 + (k % 3) * 0.26, -0.3 + (k // 3) * 0.35, 1.58), (0.16, 0.16, 0.16), e, seg=10)
            crates.append(fr)
    return e, crates

def portal(x, y, z):
    m = M('#7CF7FF', 0.2, emit=0.0, name='portal'); bsdf(m).inputs['Emission Color'].default_value = (*lin('#6FE7FF'), 1)
    r1 = prim('torus', m, (x, y, z + 0.12), (1, 1, 0.3), major_radius=4.0, minor_radius=0.22, major_segments=64, minor_segments=8)
    r2 = prim('torus', m, (x, y, z + 0.12), (1, 1, 0.3), major_radius=2.8, minor_radius=0.12, major_segments=64, minor_segments=8)
    disc = prim('cylinder', M('#163A6B', 0.3, emit=0.0, name='portal_core'), (x, y, z + 0.05), (3.9, 3.9, 0.05), vertices=48)
    bsdf(disc.data.materials[0]).inputs['Emission Color'].default_value = (*lin('#2A7BFF'), 1)
    for i in range(12):
        a = i / 12 * 6.283
        prim('cylinder', Mslabs('#D8D2C6', 0.6, 'stone'), (x + 5.4 * math.cos(a + 0.26), y + 5.4 * math.sin(a + 0.26), z + 0.6), (0.45, 0.45, 0.6), vertices=8)
    return dict(ring=r1, ring2=r2, disc=disc, mat=m, core=disc.data.materials[0])

def portal_glow(P, f, v):
    bsdf(P['mat']).inputs['Emission Strength'].default_value = v * 8
    bsdf(P['core']).inputs['Emission Strength'].default_value = v * 3
    if f is not None:
        bsdf(P['mat']).inputs['Emission Strength'].keyframe_insert('default_value', frame=f)
        bsdf(P['core']).inputs['Emission Strength'].keyframe_insert('default_value', frame=f)

def bleachers(x, y, w, rows, rz):
    e = empty('bleach', None, (x, y, 0)); e.rotation_euler = (0, 0, R(rz))
    seats = []
    for r_ in range(rows):
        box('bstep', (w, 1.6, 0.25), (0, r_ * 1.6, 0.6 + r_ * 0.9), Mwood('#B0B6BE', 0.3, 'bleach'), e)
        box('briser', (w, 0.15, 0.6 + r_ * 0.9), (0, r_ * 1.6 + 0.8, (0.6 + r_ * 0.9) / 2), M('#5A6570', 0.4), e)
        for k in range(int(w / 2.3)):
            seats.append((e, Vector((-w / 2 + 1.2 + k * 2.3, r_ * 1.6, 0.72 + r_ * 0.9))))
    for s in (-1, 1): box('bside', (0.2, rows * 1.6 + 0.4, 0.4), (s * w / 2, rows * 0.8 - 0.8, rows * 0.9 + 0.8), M('#9AA0A6', 0.3, 0.8), e)
    return seats

def finish_arch(x, y, z, rz=0, label='FINISH'):
    e = empty('arch', None, (x, y, z)); e.rotation_euler = (0, 0, R(rz))
    for s in (-1, 1): box('apost', (0.9, 0.9, 7.5), (s * 6.5, 0, 3.75), M('#F2F2F2', 0.4), e, bevel=0.1)
    box('abeam', (14.0, 1.0, 1.6), (0, 0, 7.4), M('#E53935', 0.4), e, bevel=0.1)
    text(label, 1.05, M('#FFFFFF', 0.4, emit=0.6), (0, -0.53, 7.35), parent=e, extrude=0.04)
    for i in range(16):
        box('check', (0.8, 0.05, 0.8), (-6.0 + i * 0.8, -0.52, 6.2 + (i % 2) * 0.0), M('#111111' if i % 2 else '#FFFFFF', 0.5), e)
    for i in range(14):
        for j in range(2): box('fline', (1.0, 0.5, 0.04), (-6.5 + i * 1.0, -0.25 + j * 0.5, 0.05), M('#111111' if (i + j) % 2 else '#FFFFFF', 0.5), e)
    return e

def build_extra_world():
    # school (west, facing north to the road)
    sx, sy = -70, -22
    box('school', (34, 12, 9), (sx, sy, 4.5), Mbrick('#C0553F'))
    box('schooltop', (35, 13, 0.6), (sx, sy, 9.3), M('#F3EFE6', 0.5))
    box('schoolent', (9, 3, 10.5), (sx, sy + 6.0, 5.25), M('#F3EFE6', 0.5))
    prism('schoolped', 9.4, 3.4, 2.2, M('#F3EFE6', 0.5), (sx, sy + 6.0, 10.5)).rotation_euler = (0, 0, 0)
    text('SCHOOL', 1.2, M('#24305E', 0.5), (sx, sy + 7.55, 8.3), extrude=0.04, rot=(90, 0, 180))
    prim('cylinder', M('#FFFFFF', 0.4, emit=0.3), (sx, sy + 7.6, 11.3), (0.9, 0.9, 0.08), rot=(90, 0, 0), vertices=24)
    for i in range(10):
        x = sx - 15 + i * 3.3
        if abs(x - sx) < 5: continue
        window(x, sy + 6.0, 2.8, 1.6, 2.0, axis='y'); window(x, sy + 6.0, 6.6, 1.6, 2.0, axis='y')
    for i in range(2): box('sdoor', (1.8, 0.12, 3.2), (sx - 1.0 + i * 2.0, sy + 7.55, 1.6), M('#2E5FA8', 0.4))
    box('yard', (40, 12, 0.1), (sx, sy + 13, 0.05), Masphalt())
    for i in range(4): box('court', (0.15, 10, 0.02), (sx - 12 + i * 8, sy + 13, 0.11), M('#F2F2F2', 0.6))
    box('hoop', (0.2, 0.2, 4.0), (sx + 14, sy + 15, 2.0), M('#666666', 0.3, 0.8)); box('board', (2.0, 0.1, 1.2), (sx + 14, sy + 14.8, 4.2), M('#FFFFFF', 0.4))
    box('flagp', (0.15, 0.15, 10), (sx - 10, sy + 9, 5.0), M('#D0D0D0', 0.2, 0.9)); box('sflag', (2.0, 0.04, 1.2), (sx - 8.95, sy + 9, 9.2), Mc('#1E88E5', 0.7))
    for i in range(6): bench(sx - 17 + i * 2.6, sy + 18.6, 180)
    for x in (-86, -54): tree(x, sy + 18, 1.2)
    # market stalls along the plaza
    global STALLS
    STALLS = []
    for i, (x, y, rz, awn, fr) in enumerate(((-11.5, -13, 90, '#E53935', ('#E53935', '#FDD835', '#FB8C00')), (-11.5, -19.5, 90, '#43A047', ('#7CB342', '#E53935', '#8E24AA')),
                                              (11.5, -13, -90, '#1E88E5', ('#FDD835', '#FB8C00', '#E53935')), (11.5, -19.5, -90, '#FB8C00', ('#E53935', '#43A047', '#FDD835')),
                                              (-6, -24.5, 0, '#8E24AA', ('#FB8C00', '#E53935', '#7CB342')), (6, -24.5, 0, '#E53935', ('#FDD835', '#8E24AA', '#43A047')))):
        STALLS.append(stall(x, y, rz, awn, fr))
    bunting(-11, 11, -10.5, 8.6); bunting(-11, 11, -22, 8.6)
    # ceremony hill (north)
    hx, hy = 0, 66
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=34, radius2=20, depth=4.0)
    me = bpy.data.meshes.new('mesa'); bm.to_mesh(me); bm.free()
    mesa = link(bpy.data.objects.new('mesa', me), None, (hx, hy, 2.0)); mesa.data.materials.append(Mgrass())
    for p in me.polygons: p.use_smooth = True
    global PORTAL, SEATS_N, SEATS_E, SEATS_W
    PORTAL = portal(hx, hy, 4.0)
    SEATS_N = bleachers(hx, hy + 12, 22, 4, 0)
    SEATS_W = bleachers(hx - 13, hy + 1, 14, 3, 70); SEATS_E = bleachers(hx + 13, hy + 1, 14, 3, -70)
    for s in (-1, 1):
        for k in range(4):
            box('fpole', (0.15, 0.15, 7), (hx + s * (8 + k * 3), hy - 8, 7.5), M('#D0D0D0', 0.2, 0.9))
            box('fflag', (1.6, 0.04, 1.0), (hx + s * (8 + k * 3) + 0.85, hy - 8, 10.4), Mc(['#E53935', '#FDD835', '#1E88E5', '#43A047'][k], 0.7))
    banner(hx, hy + 20, 9.5, 16, 2.6, 'TURN 13 - GET YOUR BEAST', '#1E3A8A', '#FDD835')
    for i in range(14):
        a = 3.6 + i * 0.18; tree(hx + 30 * math.cos(a), hy + 30 * math.sin(a) + 6, 1.3)
    # path from town to the hill
    box('hillpath', (5, 30, 0.08), (hx, 38, 0.06), Mslabs('#D9D4CA', 0.9, 'path'))
    # race start in the main street
    global START_X
    START_X = -40
    for i in range(12):
        for j in range(2): box('sline', (0.5, 0.5, 0.03), (START_X, -2.75 + i * 0.5 + 0.25, 0.08 + j * 0.0), M('#111111' if i % 2 else '#FFFFFF', 0.5))
    finish_arch(START_X, 0, 0, rz=90, label='START')
    bunting(-60, -20, 6.5, 7.5); bunting(-60, -20, -6.5, 7.5)
    # crowd barriers along the start
    for x in range(-58, -20, 3):
        for y in (5.5, -5.5): box('barrier', (2.6, 0.15, 1.0), (x, y, 0.7), M('#F2F2F2', 0.5)); box('barleg', (0.1, 0.8, 0.1), (x, y, 0.1), M('#888888', 0.4))
    # volcano + bridge (east, beyond the town)
    vx = 230
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=64, radius1=70, radius2=12, depth=60)
    for v in bm.verts:
        n_ = mnoise.noise(v.co * 0.06); v.co += Vector((v.co.x, v.co.y, 0)).normalized() * n_ * 5 if v.co.length > 0.1 else Vector()
    me = bpy.data.meshes.new('volcano'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    vol = link(bpy.data.objects.new('volcano', me), None, (vx, 0, 30)); vol.data.materials.append(Mslabs('#4A3B36', 3.0, 'rock'))
    lava, nt, lb = _new('lava')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.35; nz.inputs['Detail'].default_value = 6
    nt.links.new(_coord(nt), nz.inputs['Vector'])
    col = _ramp(nt, nz.outputs['Fac'], '#2A0A04', '#FF7A10', 0.42, 0.62)
    nt.links.new(col, lb.inputs['Base Color']); nt.links.new(col, lb.inputs['Emission Color']); lb.inputs['Emission Strength'].default_value = 2.0
    prim('cylinder', lava, (vx, 0, 59.2), (12, 12, 0.6), vertices=48)
    for k in range(6):
        a = k * 1.05 + 0.4
        cu = bpy.data.curves.new('flow', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 1.1; sp = cu.splines.new('POLY'); pts = []
        for i in range(12):
            t = i / 11; r_ = 12 + t * 58; pts.append((vx + r_ * math.cos(a + t * 0.25), r_ * math.sin(a + t * 0.25), 60 - t * 60 + 0.6))
        sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
        ob = link(bpy.data.objects.new('flow', cu)); ob.data.materials.append(lava)
    # smoke puffs
    for i in range(0): prim('ico_sphere', M('#A8A8A8', 0.9), (vx + 4 + rnd.uniform(-5, 5), rnd.uniform(-5, 5), 76 + i * 5), (5 + i, 5 + i, 4 + i * 0.6), subdivisions=2, smooth=True)
    # ramp road up to the crater edge (west flank, facing town)
    ramp_len = 75
    rp = box('ramp', (ramp_len, 8, 0.6), (vx - 70 + ramp_len / 2 * 0.0, 0, 0), Masphalt())
    rp.location = (vx - 63 + 30, 0, 27.5); rp.rotation_euler = (0, R(-40), 0); rp.scale = (1, 1, 1)
    # top ledge with finish
    box('ledge', (16, 18, 1.0), (vx - 14, 0, 55.5), Mslabs('#5A4A44', 2.0, 'ledge'))
    global FINISH
    FINISH = finish_arch(vx - 14, 0, 56.0, rz=90)
    # lava chasm + bridge in front of the volcano
    cx0 = 150
    box('chasm', (16, 60, 0.3), (cx0, 0, -6.0), lava)
    for s in (-1, 1):
        box('cliff', (4, 60, 12), (cx0 + s * 10, 0, -6.0 + 0.0), Mslabs('#5A4A44', 2.0, 'rock2'))
    global BRIDGE
    BRIDGE = []
    for i in range(14):
        p = box('plank', (1.15, 7.0, 0.35), (cx0 - 7.5 + i * 1.18, 0, 0.0), Mwood('#8B5A2B', 0.3, 'plank'))
        BRIDGE.append(p); PROPS_RESET.append((p, p.location.copy(), p.rotation_euler.copy(), p.scale.copy()))
    for s in (-1, 1):
        cu = bpy.data.curves.new('rope', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.08; sp = cu.splines.new('POLY'); sp.points.add(15)
        for i in range(16): t = i / 15; sp.points[i].co = (cx0 - 8 + 16 * t, s * 3.4, 1.4 - 0.9 * math.sin(math.pi * t), 1)
        link(bpy.data.objects.new('rope', cu)).data.materials.append(M('#C9A66B', 0.7))
        for xx in (cx0 - 8, cx0 + 8): box('bpost', (0.4, 0.4, 2.6), (xx, s * 3.4, 0.5), Mwood('#6B4A2E', 0.3, 'post'))
    # road from town to the bridge and on to the volcano (cuts through the hills)
    box('eastroad', (102, 6, 0.06), (91, 0, 0.03), Masphalt())
    box('eastroad2', (14, 6, 0.06), (165, 0, 0.03), Masphalt())
    # glowing slime trail (hidden until used)
    global SLIME
    sm = M('#9BFF6A', 0.05, emit=0.0, name='slime'); bsdf(sm).inputs['Emission Color'].default_value = (*lin('#9BFF6A'), 1)
    SLIME = sm

def hills_gap():
    """hills with a valley to the east (road to the volcano) and room for the ceremony hill"""
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=110, y_segments=110, size=300)
    def hz(x, y):
        d = math.hypot(x, y); k = max(0.0, (d - 85) / 60.0)
        h = min(1.0, k) * (12 + 18 * (mnoise.noise(Vector((x / 70, y / 70, 0.3))) * 0.5 + 0.5)) - 0.35
        if x > 40: h *= min(1.0, abs(y) / 40.0) ** 2           # east valley
        return h
    for v in bm.verts: v.co.z = hz(v.co.x, v.co.y)
    me = bpy.data.meshes.new('hills'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = link(bpy.data.objects.new('hills', me)); ob.data.materials.append(Mgrass('#3B8A2E', '#79C650', 'grass'))
    for i in range(520):
        a = rnd.uniform(0, 6.28); d = rnd.uniform(88, 190); x, y = d * math.cos(a), d * math.sin(a)
        if x > 40 and abs(y) < 22: continue
        if abs(x) < 40 and 40 < y < 105: continue
        t = tree(x, y, rnd.uniform(1.3, 2.4)); t.location.z = hz(x, y) - 0.2
    for i in range(160):   # trees lining the east valley
        x = rnd.uniform(45, 140); y = rnd.choice((-1, 1)) * rnd.uniform(9, 30)
        t = tree(x, y, rnd.uniform(1.0, 1.8)); t.location.z = hz(x, y) - 0.2

# replace hills() used by build_town
hills = hills_gap

# ---------------------------------------------------------------- render setup
exec('\n'.join(world_src[622:659]))     # render_v2
render_v2_src = render_v2

def setup_render(samples):
    r = scene.render; r.engine = 'BLENDER_EEVEE'
    r.resolution_x, r.resolution_y = 720, 1280; r.fps = FPS
    r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 92
    render_v2(samples)

# ---------------------------------------------------------------- build everything
build_town()
build_extra_world()
def _hole():
    g = bpy.data.objects.get('ground')
    if g: bpy.data.objects.remove(g, do_unlink=True)
    gm = Mgrass()
    for sz, c in (((442, 600, 0.2), (-79, 0, -0.1)), ((142, 600, 0.2), (229, 0, -0.1)), ((16, 270, 0.2), (150, -165, -0.1)), ((16, 270, 0.2), (150, 165, -0.1))):
        box('ground', sz, c, gm)
    h = bpy.data.objects.get('hills')
    if h:
        bm = bmesh.new(); bm.from_mesh(h.data)
        dl = [f for f in bm.faces if 138 < f.calc_center_median().x < 162 and abs(f.calc_center_median().y) < 32]
        bmesh.ops.delete(bm, geom=dl, context='FACES'); bm.to_mesh(h.data); bm.free()
    for o in list(scene.objects):
        if o.name.split('.')[0] in ('pedestal', 'pedtrim', 'pedbase'): o.hide_render = True
        if o.name.startswith('car') and o.type == 'EMPTY':
            for ch in o.children_recursive: ch.hide_render = True
_hole()

# cast
MILO = avatar('milo', skin='#F2C29B', shirt='#2F80ED', pants='#2B2F3A', shoes='#F4F4F4', hair='#3B2416', hairstyle='spiky', top='hoodie',
              exprs=('smile', 'grin', 'happy', 'surprised', 'sad', 'worried', 'shock', 'determined', 'laugh', 'cheer', 'deadpan', 'smug'))
REX = avatar('rex', skin='#E0AC69', shirt='#E53935', pants='#1F2533', shoes='#111111', hair='#111111', hairstyle='short', top='jacket',
             exprs=('smug', 'grin', 'laugh', 'shock', 'worried', 'smile', 'happy', 'cheer', 'surprised', 'sad'))
TWIN1 = avatar('twin1', skin='#C68A5E', shirt='#FB8C00', pants='#263238', shoes='#F4F4F4', hair='#2B1B10', hairstyle='twins', top='tee', sleeve='short',
               exprs=('laugh', 'grin', 'cheer', 'shock', 'smug', 'smile'))
TWIN2 = avatar('twin2', skin='#C68A5E', shirt='#FB8C00', pants='#263238', shoes='#F4F4F4', hair='#2B1B10', hairstyle='twins', top='tee', sleeve='short',
               exprs=('cheer', 'grin', 'laugh', 'shock', 'smug', 'smile'))
MAYOR = avatar('mayor', skin='#F7D1B5', shirt='#283593', pants='#1A1A2E', shoes='#111111', hair='#BDBDBD', hairstyle='short', top='suit', hat='tophat',
               exprs=('smug', 'grin', 'laugh', 'surprised', 'cheer', 'smile', 'shock'))
BABY = avatar('baby', skin='#F7D1B5', shirt='#F8BBD0', pants='#F8BBD0', shoes='#FFFFFF', hair='#F4D35E', hairstyle='tuft', top='onesie', scale=0.55,
              exprs=('baby', 'happy', 'smug', 'cheer', 'laugh', 'surprised'))
FOLK = []
SHIRTS = ['#C62828', '#1565C0', '#2E7D32', '#6A1B9A', '#EF6C00', '#00838F', '#4E342E', '#AD1457', '#283593', '#F9A825', '#00897B', '#5D4037', '#D81B60', '#3949AB', '#7CB342']
PANTS = ['#263238', '#30365A', '#5D4037', '#2F4F8A', '#1B1B1B', '#4E5B31']
HAIRS = [('short', '#2B1B10'), ('long', '#E0B070'), ('spiky', '#6B3E26'), ('bun', '#1C1C1C'), ('curly', '#3E2723'), ('short', '#C0392B'), ('long', '#111111'), ('spiky', '#F4D35E'), ('bald', '#000000'), ('curly', '#A0522D')]
SKINS = ['#F2C29B', '#C68A5E', '#8D5524', '#F7D1B5', '#E0AC69', '#B97A50']
TOPS = ['hoodie', 'tee', 'jacket', 'tee', 'hoodie']
HATS = [None, None, 'cap', None, None, None, 'cap', None]
NFOLK = int(os.environ.get('SN_FOLK', '44'))
for i in range(NFOLK):
    hs, hc = HAIRS[i % len(HAIRS)]
    FOLK.append(avatar(f'f{i}', skin=SKINS[(i * 5) % 6], shirt=SHIRTS[(i * 7) % 15], pants=PANTS[i % 6], shoes=['#F4F4F4', '#111111', '#C62828', '#1565C0'][i % 4],
                       hair=hc, hairstyle=hs, top=TOPS[i % 5], sleeve='short' if i % 3 == 0 else 'long', hat=HATS[i % 8],
                       scale=1.0 if i % 6 else 0.8, exprs=('laugh', 'cheer', 'smile', 'surprised', 'shock', 'grin', 'happy', 'smug')))

EAGLE = make_eagle(0.7); SHARK = make_shark(1.0); WHALE = make_whale(1.0)
HORSE = make_horse(1.0, 'horse'); TINY = make_horse(0.32, 'tiny', '#F2F2F2', '#E0B070')
SNAIL = make_snail(0.7); MINIS = [make_snail(0.22, f'mini{i}') for i in range(6)]; FROG = make_frog(1.0); CHICK = make_chicken(1.0); RHINO = make_rhino(1.0)
HORSE2 = make_horse(1.0, 'horse2', '#3B2A20', '#111111')
for B in BEASTS.values(): B['scale'] = B['root'].scale[0]

# flying fruit pieces for the market drift
for i in range(18):
    FLYING.append(sph(M(['#E53935', '#FDD835', '#FB8C00', '#7CB342', '#8E24AA'][i % 5], 0.35), STORE, (0.32, 0.32, 0.32), seg=10))

# ---------------------------------------------------------------- crowd helpers (no overlaps, varied motion)
def grid_spots(center, n, spacing=2.4, rows=2, depth=2.6, jitter=0.35, rz=0):
    out = []; per = math.ceil(n / rows)
    for i in range(n):
        r_, c_ = divmod(i, per)
        x = (c_ - (per - 1) / 2) * spacing + (r_ % 2) * spacing / 2 + rnd.uniform(-jitter, jitter)
        y = r_ * depth + rnd.uniform(-jitter, jitter) * 0.5
        v = Vector((x, y, 0)); v.rotate(__import__('mathutils').Euler((0, 0, R(rz))))
        out.append(Vector(center) + v)
    return out

def crowd_at(spots, rz, n, expr='cheer', act='cheer', start=0, nframes=100, look=None):
    used = []
    for i, p in enumerate(spots):
        A = FOLK[(start + i) % len(FOLK)]
        if A in used: break
        used.append(A)
        r_ = rz + rnd.uniform(-12, 12)
        if look is not None: r_ = math.degrees(math.atan2(look[0] - p.x, -(look[1] - p.y))) + rnd.uniform(-8, 8)
        place(A, p, r_); set_expr(A, expr if isinstance(expr, str) else expr[i % len(expr)])
        if act == 'cheer': cheer(A, 1 + (i * 3) % 6, nframes, phase=i % 2, jump=(i % 3 == 0))
        elif act == 'idle': idle(A, nframes, phase=i * 0.9)
        elif act == 'laugh':
            idle(A, nframes, phase=i * 0.9)
            for f in range(1 + i % 4, nframes, 8): pose(A, f, tilt=(-12 if (f // 8) % 2 else -4, 0, 0))
            if i % 3 == 0:
                for f in range(1, nframes, 10): point(A, f, 'R')
        elif act == 'clap':
            for f in range(1 + i % 3, nframes + 1, 4):
                o = (f // 4) % 2
                pose(A, f, armR=(-70, 0, -(5 if o else 25)), armL=(-70, 0, (5 if o else 25)), elR=(-40, 0, 0), elL=(-40, 0, 0))
    return used

def seat_crowd(seats, start, n, expr='cheer', act='cheer', nframes=100, face=0):
    used = []
    for i, (e, p) in enumerate(seats[:n]):
        A = FOLK[(start + i) % len(FOLK)]
        bpy.context.view_layer.update(); wp = e.matrix_world @ p
        place(A, wp, math.degrees(e.rotation_euler.z) + face + rnd.uniform(-8, 8)); set_expr(A, expr if isinstance(expr, str) else expr[i % len(expr)])
        if act == 'cheer': cheer(A, 1 + (i * 3) % 6, nframes, phase=i % 2, jump=(i % 4 == 0))
        else: idle(A, nframes, phase=i)
        used.append(A)
    return used

def walkers(n, y_lanes, x0, x1, nframes, start=0, zs=0.0):
    """people walking along the street, each at own speed/phase, in separate lanes (no overlap)"""
    for i in range(n):
        A = FOLK[(start + i) % len(FOLK)]
        lane = y_lanes[i % len(y_lanes)]; d = 1 if i % 2 == 0 else -1
        speed = rnd.uniform(0.045, 0.07)
        xs = x0 + (x1 - x0) * ((i * 0.37) % 1.0)
        xe = xs + d * speed * nframes * 1.0
        walk(A, 1, nframes, (xs, lane + rnd.uniform(-0.2, 0.2), zs), (xe, lane, zs), rz=(90 if d > 0 else -90), period=rnd.randint(16, 20), phase=rnd.uniform(0, 6.28))
        set_expr(A, rnd.choice(['smile', 'grin', 'happy']))

def rain_on(): pass

# ---------------------------------------------------------------- shots
def SH(i): return TL[i - 1]
def W(s, idx):
    w = s['words'][idx]; return max(1, int(round((w[1] - s['start']) * FPS)) + 1)

SHOTS = {}
def shot(i, time='day'):
    def deco(fn): SHOTS[i] = (fn, time); return fn
    return deco

@shot(1)
def S1(s, n):
    # aerial establishing: eagle flying over town, whale above town hall, people riding beasts along the street
    place_b(EAGLE, (-30, 4, 22), 90); flap(EAGLE, 1, n); move(EAGLE['root'], 1, n, (-34, 6, 22), (10, -2, 26))
    place_b(WHALE, (0, -32, 26), 200); swim(WHALE, 1, n)
    mount(MAYOR, WHALE); ride(MAYOR); wave(MAYOR, 1, n, 'R'); set_expr(MAYOR, 'grin')
    place_b(SHARK, (-24, -1.4, 0), 90); move(SHARK['root'], 1, n, (-30, -1.4, 0), (4, -1.4, 0))
    mount(TWIN1, SHARK); ride(TWIN1); mount(TWIN2, SHARK, 'seat2'); ride(TWIN2); cheer(TWIN2, 1, n)
    place_b(HORSE, (16, 1.4, 0), -90); gallop(HORSE, 1, n); move(HORSE['root'], 1, n, (22, 1.4, 0), (-6, 1.4, 0)); mount(FOLK[0], HORSE); ride(FOLK[0])
    place_b(FROG, (8, 4.5, 0), 180); place_b(CHICK, (-10, -4.6, 0), 0)
    walkers(16, (4.3, -4.3, 5.2, -5.0), -40, 40, n, start=2)
    cam2(n, (-46, 46, 40), (0, -6, 6), (-30, 30, 22), (2, -8, 8), 22, 24, fstop=22)

@shot(2)
def S2(s, n):
    # ceremony hill: crowd in bleachers, portal starts glowing, a kid steps up
    hx, hy = 0, 66
    seat_crowd(SEATS_N, 0, 18, act='cheer', nframes=n); seat_crowd(SEATS_W, 18, 10, act='idle', nframes=n, face=0); seat_crowd(SEATS_E, 28, 10, act='idle', nframes=n)
    place(MILO, (hx + 1.5, hy - 7.5, 4.0), 180 + 10); set_expr(MILO, 'smile'); idle(MILO, n)
    place(REX, (hx - 2.0, hy - 7.0, 4.0), 180 - 15); set_expr(REX, 'smug'); idle(REX, n, 1)
    portal_glow(PORTAL, 1, 0.2); portal_glow(PORTAL, W(s, 6), 0.4); portal_glow(PORTAL, n, 1.2)
    f2 = W(s, -3)
    cam2(n, (hx + 14, hy - 26, 16), (hx, hy + 2, 6), (hx + 6, hy - 18, 10), (hx, hy, 5), 24, 26, fstop=11)
    cut(f2, front(MILO, 6, 1.0, 0.3), head_pos(MILO), front(MILO, 4.5, 0.8, 0.2), head_pos(MILO), n, 32, 36, fstop=2.2)
    set_expr(MILO, 'worried', f2)

def place_b(B, loc, rz=0, sc=None):
    B['root'].location = loc; B['root'].rotation_euler = (0, 0, R(rz)); B['root'].scale = ((sc or B['scale']),) * 3
def move(ob, f0, f1, p0, p1, lin_=True):
    ob.location = p0; ob.keyframe_insert('location', frame=f0); ob.location = p1; ob.keyframe_insert('location', frame=f1)
    if lin_:
        for fc in _fcurves(ob.animation_data.action):
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

@shot(3)
def S3(s, n):
    # Rex lands his eagle in the school yard; kids jump back
    sx, sy = -70, -22
    place_b(EAGLE, (sx, sy + 13, 0), 180); flap(EAGLE, 1, n, period=12, amp=45)
    move(EAGLE['root'], 1, int(n * 0.55), (sx + 18, sy + 30, 18), (sx, sy + 14, 0), lin_=False)
    mount(REX, EAGLE); ride(REX); set_expr(REX, 'smug')
    spots = [Vector((sx - 6, sy + 17, 0)), Vector((sx - 8.5, sy + 15, 0)), Vector((sx + 6, sy + 17.5, 0)), Vector((sx + 8, sy + 15, 0)),
             Vector((sx - 4, sy + 20, 0)), Vector((sx + 4, sy + 20.5, 0)), Vector((sx - 11, sy + 18, 0)), Vector((sx + 11, sy + 18.5, 0))]
    used = crowd_at(spots, 180, 8, expr='surprised', act='idle', start=4, nframes=n, look=(sx, sy + 14))
    fl = int(n * 0.55)
    for A in used: set_expr(A, 'shock', fl); pose(A, fl, armR=(0, 120, 0), armL=(0, -120, 0), lift=0.4); pose(A, fl + 6, lift=0)
    cam2(n, (sx + 5, sy + 40, 5), (sx, sy + 15, 5), (sx + 3, sy + 35, 4.2), (sx, sy + 14, 4), 26, 30, fstop=5)

@shot(4)
def S4(s, n):
    # twins drift the wheeled shark through the market, fruit flying
    place_b(SHARK, (-14, -16, 0), -90)
    p = [(-10, -4, 0), (-6.5, -13, 0), (2, -18, 0), (3, -23, 0)]
    SHARK['root'].location = p[0]; SHARK['root'].rotation_euler = (0, 0, R(20)); SHARK['root'].keyframe_insert('location', frame=1); SHARK['root'].keyframe_insert('rotation_euler', frame=1)
    SHARK['root'].location = p[1]; SHARK['root'].rotation_euler = (0, 0, R(70)); SHARK['root'].keyframe_insert('location', frame=int(n * 0.4)); SHARK['root'].keyframe_insert('rotation_euler', frame=int(n * 0.4))
    SHARK['root'].location = p[3]; SHARK['root'].rotation_euler = (0, 0, R(110)); SHARK['root'].keyframe_insert('location', frame=n); SHARK['root'].keyframe_insert('rotation_euler', frame=n)
    mount(TWIN1, SHARK); ride(TWIN1, lean=10); mount(TWIN2, SHARK, 'seat2'); ride(TWIN2, lean=10); cheer(TWIN2, 1, n, jump=False); set_expr(TWIN1, 'laugh'); set_expr(TWIN2, 'cheer')
    for k, fr in enumerate(FLYING[:14]):
        f0 = int(n * 0.35) + k
        a = rnd.uniform(0, 6.28)
        move(fr, f0, f0 + 24, (-9.8 + rnd.uniform(-0.6, 0.6), -13 + rnd.uniform(-1, 1), 1.5), (-9.8 + 6 * math.cos(a), -13 + 6 * math.sin(a), rnd.uniform(4, 8)), lin_=False)
        fr.location = (fr.location.x, fr.location.y, 0.3); fr.keyframe_insert('location', frame=f0 + 40)
        fr.location = STORE; fr.keyframe_insert('location', frame=f0 - 1)
        fr.location = (-9.8, -13, 1.5); fr.keyframe_insert('location', frame=f0)
    used = crowd_at([Vector((x, y, 0)) for x, y in ((-9, -9.5), (8.5, -11), (9, -16), (-8.6, -21), (-3, -22.6), (4, -22.6), (8.5, -21))], 0, 7, expr='shock', act='idle', start=10, nframes=n, look=(-2, -15))
    for i, A in enumerate(used): pose(A, int(n * 0.4) + i, armR=(0, 100, 0), armL=(0, -100, 0))
    cam2(n, (-1, -6.5, 3.4), (-7, -13, 1.6), (1.5, -8, 3.6), (0, -20, 1.6), 22, 22, fstop=6)

@shot(5)
def S5(s, n):
    # the mayor's flying whale over the town hall
    place_b(WHALE, (0, -26, 22), 190); swim(WHALE, 1, n)
    mount(MAYOR, WHALE); ride(MAYOR); wave(MAYOR, 1, n, 'R'); set_expr(MAYOR, 'grin'); set_expr(MAYOR, 'smug', W(s, -1))
    crowd_at(grid_spots((0, -16, 0.12), 14, spacing=2.6, rows=3, depth=2.6), 180, 14, expr='cheer', act='cheer', start=6, nframes=n, look=(0, -26))
    cam2(n, (6, -4, 2.0), (0, -24, 20), (4, -7, 2.2), (0, -25, 23), 20, 22, fstop=16)
    f2 = W(s, -1)
    hp = hp_at(MAYOR, f2); cut(f2, hp + Vector((2.2, 7.5, 0.6)), hp, hp + Vector((1.8, 6.3, 0.5)), hp, n, 30, 34, fstop=3)

@shot(6)
def S6(s, n):
    # baby on a tiny horse in the plaza
    place_b(TINY, (0, -15, 0.12), 200); gallop(TINY, 1, n, period=8); move(TINY['root'], 1, n, (2.5, -14, 0.12), (-2.5, -16, 0.12))
    mount(BABY, TINY); ride(BABY); set_expr(BABY, 'happy'); cheer(BABY, int(n * 0.5), n, jump=False)
    crowd_at([Vector((x, y, 0.12)) for x, y in ((-4, -11), (4, -11), (-6, -13.5), (6, -13.5))], 180, 4, expr='laugh', act='laugh', start=20, nframes=n, look=(0, -15))
    cam2(n, (0.5, -7.5, 1.8), (1.2, -15, 1.1), (-0.5, -9.5, 1.5), (-1.0, -15.5, 1.1), 28, 34, fstop=2.8)

@shot(7)
def S7(s, n):
    # Milo's turn: steps onto the portal, ground shakes, crowd leans in
    hx, hy = 0, 66
    seat_crowd(SEATS_N, 0, 18, expr='surprised', act='idle', nframes=n); seat_crowd(SEATS_W, 18, 10, expr='surprised', act='idle', nframes=n); seat_crowd(SEATS_E, 28, 10, expr='surprised', act='idle', nframes=n)
    walk(MILO, 1, int(n * 0.35), (hx, hy - 7, 4.0), (hx, hy - 0.5, 4.0), rz=180)
    set_expr(MILO, 'grin'); f2 = W(s, 4); set_expr(MILO, 'worried', f2)
    portal_glow(PORTAL, 1, 0.5); portal_glow(PORTAL, f2, 2.5)
    for f in range(f2, n + 1, 2):  # shake
        CAMSHAKE.append(f)
    cam2(n, (hx + 0.3, hy - 14, 5.5), (hx, hy, 5.8), (hx + 0.2, hy - 9, 5.6), (hx, hy, 6.0), 30, 34, fstop=3)

CAMSHAKE = []

@shot(8)
def S8(s, n):
    # silence... the snail emerges slowly
    hx, hy = 0, 66
    place(MILO, (hx + 5.5, hy - 4, 4.0), 210); set_expr(MILO, 'surprised'); set_expr(MILO, 'shock', W(s, -1))
    place_b(SNAIL, (hx, hy + 1, 0.0), 0); slither(SNAIL, 1, n)
    move(SNAIL['root'], 1, n, (hx, hy + 1, -4.5), (hx, hy + 1, 4.0), lin_=False)
    portal_glow(PORTAL, 1, 2.5); portal_glow(PORTAL, n, 0.6)
    seat_crowd(SEATS_N, 0, 18, expr='shock', act='idle', nframes=n)
    cam2(n, (hx + 3, hy - 13, 6.0), (hx, hy, 5.5), (hx + 2, hy - 10.5, 6.2), (hx, hy, 6.5), 26, 28, fstop=4)

@shot(9)
def S9(s, n):
    # close on the snail face + speed HUD (added in compose)
    slither(SNAIL, 1, n, period=50)
    place_b(SNAIL, (0, -18, 0.12), 180); move(SNAIL['root'], 1, n, (0, -18.4, 0.12), (0, -18.0, 0.12))
    mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'deadpan')
    cam2(n, (-2.5, -5.5, 4.0), (0, -13.5, 3.0), (-2.0, -7.0, 3.8), (0, -13.5, 3.1), 30, 34, fstop=2.8)

@shot(10)
def S10(s, n):
    # four hours later: arrives at school at lunch, kids eating at benches look up
    sx, sy = -70, -22
    place_b(SNAIL, (sx + 2, sy + 26, 0), 180); move(SNAIL['root'], 1, n, (sx + 2, sy + 27, 0), (sx + 2, sy + 25.5, 0)); slither(SNAIL, 1, n)
    mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'deadpan'); set_expr(MILO, 'sad', W(s, -4))
    spots = [Vector((sx - 17 + i * 2.6, sy + 18.0, 0)) for i in range(6)]
    used = crowd_at(spots, 0, 6, expr='surprised', act='idle', start=12, nframes=n)
    for A in used: pose(A, 1, legR=(-90, 0, 0), legL=(-90, 0, 0), knR=(90, 0, 0), knL=(90, 0, 0), lift=-0.95); A['root'].location.z = 0.0
    cam2(n, (sx - 10, sy + 34, 3.2), (sx, sy + 22, 3.0), (sx - 7, sy + 31, 3.0), (sx, sy + 22, 3.4), 24, 26, fstop=5)

@shot(11)
def S11(s, n):
    # everybody laughs and points: "Snail Boy"
    sx, sy = -70, -22
    place_b(SNAIL, (sx, sy + 15, 0), 180); slither(SNAIL, 1, n); mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'sad')
    spots = grid_spots((sx, sy + 23, 0), 14, spacing=2.4, rows=2, depth=2.6)
    crowd_at(spots, 0, 14, expr=['laugh', 'smug', 'laugh'], act='laugh', start=0, nframes=n, look=(sx, sy + 15))
    place(REX, (sx + 4.5, sy + 19.5, 0), 0); set_expr(REX, 'laugh'); point(REX, 1, 'R'); idle(REX, n)
    cam2(n, (sx + 13, sy + 11, 4.5), (sx, sy + 19.5, 2.8), (sx + 11, sy + 12, 4.2), (sx, sy + 19.5, 2.8), 24, 26, fstop=6)

@shot(12)
def S12(s, n):
    # mayor announces the Great Race on a stage in the plaza; fireworks
    place_b(WHALE, (0, -30, 15), 180); swim(WHALE, 1, n); mount(MAYOR, WHALE); ride(MAYOR); set_expr(MAYOR, 'grin')
    talk(MAYOR, 1, n, 'grin', 'smug')
    crowd_at(grid_spots((0, -18, 0.12), 20, spacing=2.4, rows=3, depth=2.8), 180, 20, expr='cheer', act='cheer', start=0, nframes=n, look=(0, -30))
    banner(0, -24.8, 3.0, 12, 2.4, 'THE GREAT RACE', '#E53935', '#FFFFFF')
    FIREWORKS.extend([(W(s, 3), (-14, -40, 28)), (W(s, 6), (12, -42, 32)), (W(s, -4), (0, -44, 36))])
    cam2(n, (3, -3, 6.5), (0, -24, 10), (2, -5, 6.2), (0, -26, 14), 20, 22, fstop=16)

FIREWORKS = []

@shot(13)
def S13(s, n):
    # start line: all the beasts lined up, volcano far behind (lens compression)
    x = START_X
    lineup = [(EAGLE, REX, 'seat', -2.9, 0.7), (SHARK, TWIN1, 'seat', 0.2, 1.0), (SNAIL, MILO, 'seat', 3.2, 0.7), (HORSE, FOLK[0], 'seat', -3.6, 0.9),
              (FROG, FOLK[1], 'seat', -1.2, 0.7), (CHICK, FOLK[2], 'seat', 1.2, 0.8), (RHINO, FOLK[3], 'seat', 3.6, 0.7), (HORSE2, FOLK[4], 'seat', 4.0, 0.9)]
    for i, (B, A, seat, y, sc) in enumerate(lineup):
        place_b(B, (x - 3 - (0 if B in (EAGLE, SHARK, SNAIL) else 17 if B is HORSE2 else 9), y if B is not HORSE2 else 0.0, 0), 90, sc)
        mount(A, B, seat); ride(A); set_expr(A, 'determined' if A is MILO else 'smug' if A is REX else 'grin')
    mount(TWIN2, SHARK, 'seat2'); ride(TWIN2); set_expr(TWIN2, 'cheer')
    place_b(WHALE, (x - 14, -26, 18), 90); swim(WHALE, 1, n); mount(MAYOR, WHALE); ride(MAYOR)
    flap(EAGLE, 1, n, period=20, amp=12)
    crowd_at([Vector((xx, y, 0)) for xx in range(-58, -22, 3) for y in (6.6, -6.6)][:22], 0, 22, expr='cheer', act='cheer', start=5, nframes=n, look=(x, 0))
    cam2(n, (x + 22, -3, 3.0), (x - 4, 0, 3), (x + 18, -4, 3.2), (x - 4, 0, 3.5), 26, 30, fstop=6)
    f2 = W(s, -4)
    cut(f2, (60, -6, 6), (230, 0, 40), (70, -5, 6), (230, 0, 42), n, 60, 70, fstop=16)

@shot(14)
def S14(s, n):
    x = START_X
    place_b(EAGLE, (x - 3, -2.9, 0), 90); mount(REX, EAGLE); ride(REX, lean=20); set_expr(REX, 'laugh')
    flap(EAGLE, 1, n, period=10, amp=50)
    f1 = W(s, 1)
    move(EAGLE['root'], f1, f1 + 25, (x - 3, -2.9, 0), (x + 40, -2.9, 25), lin_=False)
    place_b(SHARK, (x - 3, 0.2, 0), 90); mount(TWIN1, SHARK); ride(TWIN1, lean=15); mount(TWIN2, SHARK, 'seat2'); ride(TWIN2, lean=15)
    set_expr(TWIN1, 'laugh'); set_expr(TWIN2, 'cheer')
    move(SHARK['root'], f1 + 4, n, (x - 3, 0.2, 0), (x + 55, 0.2, 0), lin_=False)
    place_b(SNAIL, (x - 3, 3.2, 0), 90); mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'surprised')
    crowd_at([Vector((xx, y, 0)) for xx in range(-58, -22, 3) for y in (6.6, -6.6)][:22], 0, 22, expr='cheer', act='cheer', start=5, nframes=n, look=(x, 0))
    cam2(n, (x + 15, -2.6, 4.5), (x - 3, 0, 3.0), (x + 19, -2.6, 6.0), (x + 14, 0, 6), 22, 22, fstop=8)
    f2 = W(s, -7)
    cut(f2, (4.5, -8, 4.2), (-7, -14, 1.6), (5, -9, 4.2), (-1, -19, 1.6), n, 22, 22, fstop=6)
    SHARK['root'].location = (-10, -4, 0); SHARK['root'].rotation_euler = (0, 0, R(20)); SHARK['root'].keyframe_insert('location', frame=f2); SHARK['root'].keyframe_insert('rotation_euler', frame=f2)
    SHARK['root'].location = (3, -23, 0); SHARK['root'].rotation_euler = (0, 0, R(110)); SHARK['root'].keyframe_insert('location', frame=n); SHARK['root'].keyframe_insert('rotation_euler', frame=n)
    for k, fr in enumerate(FLYING[:14]):
        f0 = f2 + 6 + k; a = rnd.uniform(0, 6.28)
        fr.location = STORE; fr.keyframe_insert('location', frame=f0 - 1)
        move(fr, f0, f0 + 22, (-9.8, -13, 1.5), (-9.8 + 6 * math.cos(a), -13 + 6 * math.sin(a), rnd.uniform(4, 8)), lin_=False)
    crowd_at([Vector((xx, yy, 0.12)) for xx, yy in ((7, -10), (8.5, -16), (4, -26.5), (-4, -26.5))], 0, 4, expr='shock', act='idle', start=30, nframes=n, look=(-4, -14))

@shot(15)
def S15(s, n):
    x = START_X
    place_b(SNAIL, (x - 3, 0, 0), 90); slither(SNAIL, 1, n); mount(MILO, SNAIL); ride(MILO)
    set_expr(MILO, 'deadpan'); f2 = W(s, -1); set_expr(MILO, 'smile', f2); wave(MILO, f2, n, 'L')
    crowd_at([Vector((xx, y, 0)) for xx in range(-58, -22, 3) for y in (6.6, -6.6)][:16], 0, 16, expr='laugh', act='laugh', start=5, nframes=n, look=(x, 0))
    cam2(n, (x + 11, -3.5, 4.2), (x - 3, 0, 3.6), (x + 9, -3.0, 4.2), (x - 3, 0, 3.8), 26, 30, fstop=3.5)

@shot(16, 'storm')
def S16(s, n):
    x = START_X
    place_b(SNAIL, (x - 3, 0, 0), 90); slither(SNAIL, 1, n); mount(MILO, SNAIL); ride(MILO)
    set_expr(MILO, 'sad'); f2 = W(s, 5); set_expr(MILO, 'surprised', f2)
    snail_glow(1, 0.0); snail_glow(f2, 0.0); snail_glow(n, 1.0)
    pose(MILO, 1, neck=(-20, 0, 0)); pose(MILO, f2, neck=(15, 0, 0))
    cam2(n, (x + 10, -5, 3.4), (x - 3, 0, 3.6), (x + 8, -4, 3.6), (x - 3, 0, 3.4), 26, 30, fstop=3)

@shot(17, 'storm')
def S17(s, n):
    place_b(SNAIL, (START_X - 3, 0, 0), 90)
    slither(SNAIL, 1, n, period=12); snail_glow(1, 1.2); mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'smug')
    scene.frame_set(1)
    st = SNAIL['stalks'][0].matrix_world @ Vector((0, -0.15, 1.9))
    cam2(n, st + Vector((3.6, -1.6, 0.3)), st + Vector((0, 0.6, -0.2)), st + Vector((2.8, -1.3, 0.25)), st + Vector((0, 0.6, -0.2)), 34, 40, fstop=2.2)

def track(n, p0, p1, off, toff, lens=20):
    """camera rides along with a moving subject"""
    cam(1, Vector(p0) + Vector(off), Vector(p0) + Vector(toff), lens); cam(n, Vector(p1) + Vector(off), Vector(p1) + Vector(toff), lens)
    for fc in _fcurves(CAM.animation_data.action) + _fcurves(TGT.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

def slime_trail(x0, x1, n, y=0.0):
    tr = box('trail', (1, 3.2, 0.05), (0, 0, 0.09), SLIME); bsdf(SLIME).inputs['Emission Strength'].default_value = 3.0
    tr.location = ((x0 - 30 + x0) / 2, y, 0); tr.scale = (30, 1, 1); tr.keyframe_insert('location', frame=1); tr.keyframe_insert('scale', frame=1)
    tr.location = ((x0 - 30 + x1) / 2, y, 0); tr.scale = (x1 - x0 + 30, 1, 1); tr.keyframe_insert('location', frame=n); tr.keyframe_insert('scale', frame=n)
    for fc in _fcurves(tr.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    TEMP.append(tr)

TEMP = []
CONFETTI = []

@shot(18, 'storm')
def S18(s, n):
    x0, x1 = START_X + 5, START_X + 95
    place_b(SNAIL, (x0, 0, 0), 90); snail_glow(1, 1.4); mount(MILO, SNAIL); ride(MILO, lean=25); set_expr(MILO, 'cheer')
    move(SNAIL['root'], 1, n, (x0, 0, 0), (x1, 0, 0)); slime_trail(x0, x1, n)
    for k in range(10):
        A = FOLK[8 + k]; y = 4.4 if k % 2 else -4.4; xx = x0 + 8 + k * 9
        place(A, (xx, y, 0), 0 if y > 0 else 180); set_expr(A, 'shock'); pose(A, 1, armR=(0, 110, 0), armL=(0, -110, 0)); idle(A, n, k)
    track(n, (x0, 0, 0), (x1, 0, 0), (13, -2.6, 3.4), (0, 0, 3.2), 22)
    cd.dof.aperture_fstop = 8

@shot(19, 'storm')
def S19(s, n):
    x0 = 60
    place_b(SNAIL, (x0, 0, 0), 90); snail_glow(1, 1.4); mount(MILO, SNAIL); ride(MILO, lean=25); set_expr(MILO, 'cheer')
    move(SNAIL['root'], 1, n, (x0, 0, 0), (x0 + 70, 0, 0)); slime_trail(x0, x0 + 70, n)
    f3 = W(s, 10)
    place_b(SHARK, (x0 + 14, 2.6, 0), 90); move(SHARK['root'], 1, n, (x0 + 12, 2.6, 0), (x0 + 36, 2.6, 0))
    mount(TWIN1, SHARK); ride(TWIN1); mount(TWIN2, SHARK, 'seat2'); ride(TWIN2); set_expr(TWIN1, 'shock'); set_expr(TWIN2, 'shock')
    place_b(WHALE, (x0 + 40, -2, 14), 90); swim(WHALE, 1, n); move(WHALE['root'], 1, n, (x0 + 32, -4, 13), (x0 + 50, -4, 13)); mount(MAYOR, WHALE); ride(MAYOR); set_expr(MAYOR, 'shock')
    place_b(EAGLE, (x0 + 60, 0, 8), 90); flap(EAGLE, 1, n, period=9, amp=50); move(EAGLE['root'], 1, n, (x0 + 50, 0, 7.5), (x0 + 64, 0, 7.5))
    mount(REX, EAGLE); ride(REX); set_expr(REX, 'shock')
    bdy = SNAIL['body']
    for fr, ry, z in ((f3 - 2, 0, 0), (f3 + 8, 180, 7.5), (f3 + 22, 360, 0)):
        key_rot(bdy, fr, (0, ry, 0)); bdy.location = (0, 0, z); bdy.keyframe_insert('location', frame=fr)
    track(n, (x0, 0, 0), (x0 + 70, 0, 0), (3, -7.5, 5.5), (3, 0, 4.0), 20)
    cd.dof.aperture_fstop = 8

@shot(20, 'storm')
def S20(s, n):
    cx0 = 150
    place(REX, (cx0 + 0.3, -0.8, -5.0), 90); set_expr(REX, 'shock')
    pose(REX, 1, armR=(0, 170, 0), armL=(0, -170, 0), elR=(0, 0, 0), elL=(0, 0, 0))
    for f in range(1, n + 1, 6): pose(REX, f, legR=(15 * math.sin(f / 4), 0, 0), legL=(-15 * math.sin(f / 4), 0, 0))
    for i, p in enumerate(BRIDGE[6:9]):
        f0 = 4 + i * 3
        key_rot(p, f0, (0, 0, 0)); p.keyframe_insert('location', frame=f0)
        p.location = p.location + Vector((0, 0, -20)); key_rot(p, f0 + 25, (rnd.uniform(-60, 60), rnd.uniform(-40, 40), 30)); p.keyframe_insert('location', frame=f0 + 25)
    place_b(EAGLE, (cx0 + 8, 18, 9), 200); flap(EAGLE, 1, n, period=8, amp=55); move(EAGLE['root'], 1, n, (cx0 + 6, 16, 10), (cx0 + 9, 20, 8), lin_=False)
    cam2(n, (cx0 - 7, -9, 6.0), (cx0 + 0.5, 0, -1.8), (cx0 - 6, -8, 5.2), (cx0 + 0.5, 0, -2.0), 24, 26, fstop=5)
    f2 = W(s, -6)
    cut(f2, (cx0 + 5.5, -4.5, -1.2), (cx0 + 0.3, -0.8, -0.9), (cx0 + 4.8, -4.0, -1.1), (cx0 + 0.3, -0.8, -0.8), n, 28, 32, fstop=2.5)

LEDGE_X = 230 - 24

@shot(21, 'storm')
def S21(s, n):
    place_b(SNAIL, (LEDGE_X - 4, 0, 56.0), 90); move(SNAIL['root'], 1, n, (LEDGE_X - 4, 0, 56.0), (LEDGE_X - 2, 0, 56.0))
    snail_glow(1, 1.4); mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'determined')
    scene.frame_set(1); hp = head_pos(MILO)
    cam2(n, hp + Vector((-4.5, 2.2, 0.8)), Vector((216, 0, 59.0)), hp + Vector((-3.6, 1.8, 0.7)), Vector((216, 0, 59.2)), 30, 36, fstop=4)

@shot(22, 'storm')
def S22(s, n):
    place_b(SNAIL, (LEDGE_X - 2, 0, 56.0), 90); snail_glow(1, 1.4); mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'worried')
    pose(MILO, 1, neck=(0, 0, 0)); pose(MILO, int(n * 0.35), neck=(0, 0, -75))
    set_expr(MILO, 'determined', int(n * 0.4))
    for p in BRIDGE[6:9]: p.location = STORE
    place(REX, (150.3, -0.8, -5.0), 90); set_expr(REX, 'shock'); pose(REX, 1, armR=(0, 170, 0), armL=(0, -170, 0), elR=(0, 0, 0), elL=(0, 0, 0))
    scene.frame_set(1); hp = head_pos(MILO)
    cam2(n, hp + Vector((5.0, -2.5, 0.4)), hp, hp + Vector((4.2, -2.1, 0.35)), hp, 34, 40, fstop=2.4)

@shot(23, 'storm')
def S23(s, n):
    cx0 = 150
    place_b(SNAIL, (cx0 + 5, 0, 0), -90); snail_glow(1, 1.6); mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'determined')
    for p in BRIDGE[6:9]: p.location = STORE
    sb = box('slimebridge', (3.8, 7.0, 0.45), (0, 0, 0), SLIME); sb.location = (cx0 + 0.6, 0, 0); bsdf(SLIME).inputs['Emission Strength'].default_value = 4.0
    sb.scale = (0.01, 1, 1); sb.keyframe_insert('scale', frame=1); sb.scale = (1, 1, 1); sb.keyframe_insert('scale', frame=int(n * 0.4)); TEMP.append(sb)
    walk(REX, int(n * 0.45), n, (cx0 + 0.3, -0.8, -5.0), (cx0 - 2.8, -0.8, 0.1), rz=90); set_expr(REX, 'surprised'); set_expr(REX, 'happy', int(n * 0.8))
    place(REX, (cx0 + 0.3, -0.8, -5.0), 90); pose(REX, 1, armR=(0, 170, 0), armL=(0, -170, 0))
    set_expr(MILO, 'laugh', W(s, -2))
    cam2(n, (cx0 - 2, -14, 7.0), (cx0, 0, -0.5), (cx0 - 1, -12, 6.0), (cx0, 0, 0.0), 24, 26, fstop=6)

@shot(24, 'storm')
def S24(s, n):
    vx = 230
    place_b(EAGLE, (vx - 30, 0, 58), 90); flap(EAGLE, 1, n, period=12, amp=40); move(EAGLE['root'], 1, int(n * 0.6), (vx - 44, 3, 64), (vx - 12, 0, 56.3), lin_=False)
    mount(REX, EAGLE); ride(REX); set_expr(REX, 'cheer'); cheer(REX, int(n * 0.6), n, jump=False)
    CONFETTI.append((int(n * 0.6), Vector((vx - 14, 0, 63))))
    cam2(n, (vx - 44, -12, 63), (vx - 14, 0, 58.5), (vx - 40, -11, 62.5), (vx - 14, 0, 58.5), 28, 30, fstop=8)

@shot(25)
def S25(s, n):
    vx = 230; mx = vx - 18.5
    place(MILO, (mx, 0, 56.0 + 3.0), -130); set_expr(MILO, 'surprised'); set_expr(MILO, 'happy', W(s, -2)); cheer(MILO, W(s, -2), n, jump=False)
    pose(MILO, 1, legR=(0, 0, 0), legL=(0, 0, 0))
    spots = [Vector((mx + dx, dy, 56.0)) for dx, dy in ((-0.4, -1.0), (1.4, -1.0), (-0.4, 1.0), (1.4, 1.0), (3.2, -2.6), (3.8, 0.4), (3.2, 3.0), (1.2, 3.6), (5.6, -1.2), (5.6, 1.8), (-1.6, 3.8), (1.0, -3.9), (-2.0, -4.2))]
    used = crowd_at(spots, 0, 13, expr='cheer', act='cheer', start=0, nframes=n, look=(mx, 0))
    for A in used[:4]: pose(A, 1, armR=(0, 170, 0), armL=(0, -170, 0)); A['root'].keyframe_insert('location', frame=1)
    place(REX, (mx + 2.6, -4.6, 56.0), 330); set_expr(REX, 'cheer'); cheer(REX, 1, n)
    place_b(SNAIL, (mx - 2, 7, 56.0), 160); snail_glow(1, 0.5)
    CONFETTI.append((1, Vector((mx, 0, 66))))
    cam2(n, (mx - 10, -8, 60.5), (mx, 0, 60.5), (mx - 8.5, -7, 60.2), (mx, 0, 60.8), 24, 26, fstop=5)

@shot(26)
def S26(s, n):
    for i in range(6):
        A = FOLK[i]; x = -8 + i * 3.2 + (2.5 if i >= 3 else -2.5)
        place(A, (x, -14.5, 0.12), 180); set_expr(A, ['grin', 'happy', 'cheer'][i % 3]); idle(A, n, i)
        m = MINIS[i]; place_b(m, (x + 1.2, -14.0, 0.12), 180 + rnd.uniform(-20, 20)); slither(m, 1, n, period=20 + i * 3)
    place_b(SNAIL, (0, -21, 0.12), 180); mount(MILO, SNAIL); ride(MILO); set_expr(MILO, 'happy'); slither(SNAIL, 1, n)
    for k, (xx, yy) in zip(range(6, 10), ((-10, -11), (10, -11), (-11, -17), (11, -17))):
        A = FOLK[k]; place(A, (xx, yy, 0.12), 180 + (30 if xx < 0 else -30)); set_expr(A, 'cheer'); cheer(A, 1 + k, n, jump=False)
    place_b(WHALE, (22, -30, 4.5), 120, 0.6)
    banner(0, -26.5, 3.4, 12, 2.4, 'SNAILS: SOLD OUT', '#43A047', '#FFFFFF')
    cam2(n, (0, -1.5, 5.0), (0, -17, 2.8), (0, -3.5, 4.6), (0, -18, 2.8), 22, 24, fstop=8)

@shot(27)
def S27(s, n):
    x = START_X
    place_b(TINY, (x - 12, 0, 0), 90); gallop(TINY, 1, n, period=6); move(TINY['root'], 1, int(n * 0.7), (x - 14, 0, 0), (x + 1, 0, 0))
    mount(BABY, TINY); ride(BABY, lean=15); set_expr(BABY, 'smug'); cheer(BABY, int(n * 0.7), n, jump=False)
    CONFETTI.append((int(n * 0.7), Vector((x, 0, 7))))
    crowd_at([Vector((xx, y, 0)) for xx in range(-58, -22, 3) for y in (6.6, -6.6)][:22], 0, 22, expr='shock', act='cheer', start=5, nframes=n, look=(x, 0))
    cam2(n, (x + 7, -3.5, 1.4), (x - 4, 0, 1.2), (x + 5, -3, 1.3), (x, 0, 1.3), 24, 28, fstop=3)

# ---------------------------------------------------------------- confetti + fireworks (shared pool)
CONF_POOL = [box('conf', (0.18, 0.02, 0.12), (0, 0, 0), M(['#E53935', '#FDD835', '#1E88E5', '#43A047', '#FB8C00', '#F06292'][i % 6], 0.5, emit=0.4)) for i in range(90)]
for c_ in CONF_POOL: c_.location = STORE
FW_POOL = [sph(M(['#FF5252', '#FFD740', '#40C4FF', '#69F0AE', '#FF80AB'][i % 5], 0.3, emit=12.0), STORE, (0.25,) * 3, seg=8) for i in range(60)]

def do_effects(n):
    k = 0
    for f0, p in CONFETTI:
        for i in range(45):
            c_ = CONF_POOL[(k + i) % len(CONF_POOL)]
            c_.location = STORE; c_.keyframe_insert('location', frame=max(1, f0 - 1))
            st = p + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0))
            c_.location = st; c_.keyframe_insert('location', frame=f0)
            c_.location = st + Vector((rnd.uniform(-6, 6), rnd.uniform(-6, 6), rnd.uniform(-8, -2))); c_.keyframe_insert('location', frame=f0 + 45)
            key_rot(c_, f0, (0, 0, 0)); key_rot(c_, f0 + 45, (rnd.uniform(0, 720), rnd.uniform(0, 720), 0))
        k += 45
    k = 0
    for f0, p in FIREWORKS:
        p = Vector(p)
        for i in range(20):
            b_ = FW_POOL[(k + i) % len(FW_POOL)]
            b_.location = STORE; b_.keyframe_insert('location', frame=max(1, f0 - 1))
            b_.location = p; b_.keyframe_insert('location', frame=f0)
            d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized() * 7
            b_.location = p + d; b_.keyframe_insert('location', frame=f0 + 12)
            b_.location = p + d * 1.2 + Vector((0, 0, -3)); b_.keyframe_insert('location', frame=f0 + 24)
            b_.location = STORE; b_.keyframe_insert('location', frame=f0 + 25)
        k += 20
    for f in CAMSHAKE:
        if f % 2 == 0:
            CAM.delta_location = (rnd.uniform(-0.12, 0.12), 0, rnd.uniform(-0.12, 0.12)); CAM.keyframe_insert('delta_location', frame=f)
    CONFETTI.clear(); FIREWORKS.clear(); CAMSHAKE.clear()

def reset_effects():
    for o in TEMP: o.animation_data_clear(); o.location = STORE
    TEMP.clear()
    for c_ in CONF_POOL + FW_POOL: c_.location = STORE
    CAM.delta_location = (0, 0, 0)
    for A in ALL:
        if A['root'].parent is not None: A['root'].parent = None

# ---------------------------------------------------------------- render loop
def parse(sel):
    if sel == 'all': return sorted(SHOTS)
    out = []
    for part in sel.split(','):
        if '-' in part: a, b = part.split('-'); out += list(range(int(a), int(b) + 1))
        else: out.append(int(part))
    return out

def lineup():
    reset_all(); set_time('day')
    cast = [MILO, REX, TWIN1, MAYOR, BABY] + FOLK[:5]
    for i, A in enumerate(cast):
        place(A, (-11.7 + i * 2.6, -15, 0.12), 180); set_expr(A, ['grin', 'smug', 'laugh', 'smug', 'happy'][i % 5])
    pose(MILO, 1, armR=(0, 150, 0)); pose(REX, 1, armL=(-90, 0, 0))
    for B, x, y, rz in ((SNAIL, -7, -22, 200), (EAGLE, 8, -23, 160), (SHARK, 0, -24, 120), (TINY, 3.5, -18, 210), (FROG, -12, -24, 150)):
        place_b(B, (x, y, 0.12), rz)
    cam(1, (-4, -6.5, 3.4), (-5, -17, 3.2), 26)
    scene.frame_set(1); scene.render.filepath = os.path.join(ROOT, 'lineup.jpg'); bpy.ops.render.render(write_still=True)

# ---------------------------------------------------------------- extra cutaways (more cuts per line)
def _set_interp(f, mode):
    for ob in (CAM, TGT, cd):
        ad = ob.animation_data
        if not ad or not ad.action: continue
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - f) < 0.01: kp.interpolation = mode

def cutaway(f, f2, n, view, lens0, lens1=None):
    """insert a hard cut to another view between f and f2, then return to the planned camera"""
    f = max(2, f); f2 = min(n, f2)
    if f2 - f < 8: return
    back = None
    if f2 < n:
        scene.frame_set(f2 + 1); back = (CAM.location.copy(), TGT.location.copy(), cd.lens)
    scene.frame_set(f - 1); hold = (CAM.location.copy(), TGT.location.copy(), cd.lens)
    l0, t0 = view(f); l1, t1 = view(f2)
    cam(f - 1, *hold); cam(f, l0, t0, lens0); cam(f2, l1, t1, lens1 or lens0 * 1.08)
    if back: cam(f2 + 1, *back)
    _set_interp(f - 1, 'CONSTANT'); _set_interp(f, 'LINEAR'); _set_interp(f2, 'CONSTANT')

def v_face(A, dist, side=0.0, up=0.0):
    def v(f):
        scene.frame_set(f); return front(A, dist, side, up), head_pos(A)
    return v

def v_beast(B, dist, side=0.0, up=2.0, tz=1.5):
    def v(f):
        scene.frame_set(f); bpy.context.view_layer.update()
        m = B['root'].matrix_world; o = m.translation.copy(); r = m.to_3x3().normalized()
        fw = r @ Vector((0, -1, 0)); rt = r @ Vector((-1, 0, 0)); fw.z = 0; rt.z = 0; fw.normalize(); rt.normalize()
        sc = B['root'].matrix_world.to_scale()[0]
        t = o + fw * 3.0 * sc + Vector((0, 0, tz * sc / 0.7))
        return t + fw * dist + rt * side + Vector((0, 0, up)), t
    return v

def v_abs(l0, t0, l1=None, t1=None):
    def v(f):
        return (Vector(l0), Vector(t0)) if f == v.f0 else (Vector(l1 or l0), Vector(t1 or t0))
    v.f0 = None
    return v

def v_punch():
    def v(f):
        scene.frame_set(f); return CAM.location.copy(), TGT.location.copy()
    return v

def apply_extra(sid, n):
    for spec in EXTRA().get(sid, []):
        a, b, kind = spec[:3]; f, f2 = int(n * a) + 1, int(n * b)
        if kind == 'face':
            A, dist, side, up, lens = spec[3:]; cutaway(f, f2, n, v_face(A, dist, side, up), lens)
        elif kind == 'beast':
            B, dist, side, up, lens = spec[3:8]; tz = spec[8] if len(spec) > 8 else 1.5
            cutaway(f, f2, n, v_beast(B, dist, side, up, tz), lens)
        elif kind == 'abs':
            l0, t0, l1, t1, lens = spec[3:]; v = v_abs(l0, t0, l1, t1); v.f0 = max(2, f); cutaway(f, f2, n, v, lens)
        elif kind == 'off':
            A, off, lens = spec[3:]
            def v(fr, A=A, off=off):
                scene.frame_set(fr); h = head_pos(A); return h + Vector(off), h
            cutaway(f, f2, n, v, lens)
        elif kind == 'punch':
            fac = spec[3]; scene.frame_set(f); L = cd.lens
            cutaway(f, f2, n, v_punch(), L * fac, L * fac * 1.12)

def EXTRA():
    hx, hy, sx, sy, x, vx, cx0 = 0, 66, -70, -22, START_X, 230, 150
    return {
        1: [(0.34, 0.62, 'face', TWIN2, 6.0, 2.5, 0.5, 30), (0.66, 1.0, 'beast', EAGLE, 9.0, 4.0, 1.5, 30, 2.0)],
        2: [(0.28, 0.52, 'face', REX, 4.5, -1.0, 0.2, 34)],
        3: [(0.62, 1.0, 'face', REX, 5.0, 1.5, 0.4, 32)],
        4: [(0.5, 1.0, 'face', TWIN1, 4.5, 1.6, 0.3, 30)],
        5: [(0.32, 0.6, 'punch', 1.8)],
        6: [(0.5, 1.0, 'face', BABY, 2.6, 0.6, 0.1, 32)],
        7: [(0.4, 0.68, 'face', MILO, 3.8, 0.8, 0.2, 36), (0.72, 1.0, 'abs', (hx + 1, hy + 1, 6.5), (hx, hy + 14, 7.0), (hx + 1.5, hy + 2, 6.4), (hx, hy + 14, 7.0), 30)],
        8: [(0.56, 1.0, 'face', MILO, 4.0, -0.8, 0.2, 34)],
        9: [(0.52, 1.0, 'face', MILO, 3.6, 0.8, 0.3, 34)],
        10: [(0.3, 0.56, 'beast', SNAIL, 6.5, 3.0, 1.5, 30, 2.0), (0.6, 1.0, 'face', MILO, 4.0, 1.0, 0.3, 32)],
        11: [(0.5, 1.0, 'face', REX, 4.2, -1.0, 0.2, 32)],
        12: [(0.34, 0.62, 'face', MAYOR, 6.0, 1.5, 0.6, 32), (0.68, 1.0, 'punch', 1.6)],
        13: [(0.22, 0.46, 'off', MILO, (4.4, -2.2, -1.8), 32), (0.46, 0.68, 'face', REX, 4.8, -1.0, 0.3, 34)],
        14: [(0.14, 0.32, 'face', REX, 5.0, 1.5, 0.5, 30)],
        15: [(0.5, 1.0, 'off', MILO, (4.4, -2.2, -1.8), 32)],
        16: [(0.3, 0.56, 'off', MILO, (4.4, -2.2, -1.8), 32), (0.62, 1.0, 'beast', SNAIL, 7.5, 3.5, 1.5, 30, 2.5)],
        17: [(0.52, 1.0, 'off', MILO, (4.4, -2.2, -1.8), 32)],
        18: [(0.38, 0.64, 'face', MILO, 4.5, 1.6, 0.4, 30)],
        19: [(0.13, 0.33, 'face', MILO, 4.5, 1.5, 0.4, 30), (0.36, 0.5, 'face', TWIN1, 4.2, -1.5, 0.3, 30), (0.66, 0.84, 'face', REX, 5.0, 1.5, 0.3, 30)],
        20: [(0.3, 0.52, 'punch', 1.8)],
        21: [(0.5, 1.0, 'face', MILO, 3.6, 1.0, 0.2, 34)],
        22: [(0.5, 1.0, 'abs', (LEDGE_X - 4, 4, 59.5), (cx0 + 0.3, -0.8, -4.0), (LEDGE_X - 4.5, 4, 59.4), (cx0 + 0.3, -0.8, -4.2), 120)],
        23: [(0.62, 1.0, 'face', REX, 4.0, 1.2, 0.3, 32)],
        24: [(0.62, 1.0, 'face', REX, 4.5, 1.2, 0.4, 32)],
        25: [(0.45, 1.0, 'face', MILO, 3.4, 0.6, 0.2, 34)],
        26: [(0.3, 0.55, 'face', MILO, 3.8, 1.0, 0.3, 32), (0.58, 0.82, 'face', FOLK[1], 3.6, 0.8, 0.2, 32)],
        27: [(0.68, 1.0, 'face', BABY, 2.4, 0.6, 0.1, 32)],
    }

if __name__ == '__main__' or True:
    setup_render(int(os.environ.get('SN_SAMPLES', '16')))
    if SEL == 'lineup':
        lineup(); sys.exit(0)
    for sid in parse(SEL):
        s = SH(sid); fn, tm = SHOTS[sid]
        n = max(2, int(round((s['end'] - s['start'] + (TL[sid]['start'] - s['end'] if sid < len(TL) else 0.5)) * FPS)))
        d = os.path.join(OUT, f'{sid:02d}'); os.makedirs(d, exist_ok=True)
        done = len([x for x in os.listdir(d) if x.endswith('.jpg')])
        if done >= (3 if TEST else n) and not FORCE: print('skip', sid); continue
        reset_all(); reset_effects(); set_time(tm)
        rnd.seed(sid * 7)
        fn(s, n); apply_extra(sid, n); do_effects(n)
        scene.frame_start, scene.frame_end = 1, n
        if TEST:
            bd = sorted({0.0, 1.0} | {v for sp in EXTRA().get(sid, []) for v in sp[:2]})
            frames = sorted({max(1, min(n, int(n * (bd[i] + bd[i + 1]) / 2))) for i in range(len(bd) - 1)} | {2, n - 1})
        elif os.environ.get('SN_FRAMES'):
            fa, fb = (int(v) for v in os.environ['SN_FRAMES'].split('-')); frames = range(max(1, fa), min(n, fb) + 1)
        else: frames = range(1, n + 1)
        for f in frames:
            scene.frame_set(f); scene.render.filepath = os.path.join(d, f'{f:04d}.jpg'); bpy.ops.render.render(write_still=True)
        print('done shot', sid, n, flush=True)
