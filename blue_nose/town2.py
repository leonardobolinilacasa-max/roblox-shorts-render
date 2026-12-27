# "The Blue Nose" - pueblo low-poly + personajes de bloque + 36 planos verticales.
# Uso: Blender -b -P town.py -- <shot ids: all | 1,2,5 | 3-7> [test]   ("test" = solo 3 fotogramas por plano)
import bpy, bmesh, math, random, sys, os, json
from mathutils import Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['all']
SEL, TEST = argv[0], ('test' in argv)
FORCE = ('force' in argv)
TL = json.load(open(os.path.join(ROOT, 'timeline.json')))
FPS = 30
R = math.radians
FONT_PATH = '/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf'

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
rnd = random.Random(11)

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

# ------------------------------------------------------------------ materials
_mats = {}
def M(hexc, rough=0.6, metal=0.0, emit=0.0, alpha=1.0, name=None):
    key = name or f'{hexc}_{rough}_{metal}_{emit}_{alpha}'
    if key in _mats and not name: return _mats[key]
    m = bpy.data.materials.new(key)
    if m.node_tree is None: m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(hexc), 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Emission Color'].default_value = (*lin(hexc), 1)
    b.inputs['Emission Strength'].default_value = emit
    if alpha < 1: b.inputs['Alpha'].default_value = alpha
    _mats[key] = m
    return m

def bsdf(m): return m.node_tree.nodes['Principled BSDF']

# ------------------------------------------------------------------ geometry helpers
def link(ob, parent=None, loc=(0, 0, 0)):
    scene.collection.objects.link(ob)
    if parent: ob.parent = parent
    ob.location = loc
    return ob

def empty(name, parent=None, loc=(0, 0, 0)):
    return link(bpy.data.objects.new(name, None), parent, loc)

def box(name, size, center, mat, parent=None, loc=(0, 0, 0), bevel=0.0, smooth=False):
    sx, sy, sz = size; cx, cy, cz = center
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * sx + cx, v.co.y * sy + cy, v.co.z * sz + cz))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me), parent, loc); ob.data.materials.append(mat)
    if bevel:
        for p in me.polygons: p.use_smooth = True
        md = ob.modifiers.new('bev', 'BEVEL'); md.width = bevel; md.segments = 3; md.harden_normals = True
    return ob

def prism(name, w, d, h, mat, loc):
    """triangular roof prism along X: base w x d, height h, base at z=0"""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in ((-w/2, -d/2, 0), (w/2, -d/2, 0), (w/2, d/2, 0), (-w/2, d/2, 0), (-w/2, 0, h), (w/2, 0, h))]
    for f in ((0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)):
        bm.faces.new([vs[i] for i in f])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me), None, loc); ob.data.materials.append(mat); return ob

def prim(kind, mat, loc, scale=(1, 1, 1), rot=(0, 0, 0), parent=None, smooth=False, **kw):
    getattr(bpy.ops.mesh, f'primitive_{kind}_add')(**kw)
    ob = bpy.context.active_object
    ob.location = loc; ob.scale = scale; ob.rotation_euler = [R(a) for a in rot]
    if parent:
        ob.parent = parent
    ob.data.materials.append(mat)
    if smooth:
        for p in ob.data.polygons: p.use_smooth = True
    return ob

def poly(name, pts, mat, parent, y, z_off=0.0):
    """flat polygon in the XZ plane (head local), facing -Y"""
    bm = bmesh.new(); vs = [bm.verts.new((x, 0, z + z_off)) for x, z in pts]
    bm.faces.new(vs); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me), parent, (0, y, 0)); ob.data.materials.append(mat); return ob

def ell(cx, cz, rx, rz, a0=0, a1=360, n=28):
    return [(cx + rx * math.cos(R(a0 + (a1 - a0) * i / (n - 1 if a1 - a0 < 360 else n))),
             cz + rz * math.sin(R(a0 + (a1 - a0) * i / (n - 1 if a1 - a0 < 360 else n)))) for i in range(n)]

def stroke(name, pts, width, mat, parent, y):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = width; cu.bevel_resolution = 2; cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, (x, z) in enumerate(pts): sp.points[i].co = (x, 0, z, 1)
    ob = link(bpy.data.objects.new(name, cu), parent, (0, y, 0)); ob.scale = (1, 0.2, 1)
    ob.data.materials.append(mat); return ob

FONT = bpy.data.fonts.load(FONT_PATH)
def text(body, size, mat, loc, rot=(90, 0, 0), extrude=0.04, parent=None):
    cu = bpy.data.curves.new('txt', 'FONT'); cu.body = body; cu.font = FONT; cu.size = size
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = extrude
    ob = link(bpy.data.objects.new('txt', cu), parent, loc); ob.rotation_euler = [R(a) for a in rot]
    ob.data.materials.append(mat); return ob

def key(ob, f, rot=None, loc=None, scale=None):
    if rot is not None: ob.rotation_euler = [R(a) for a in rot]; ob.keyframe_insert('rotation_euler', frame=f)
    if loc is not None: ob.location = loc; ob.keyframe_insert('location', frame=f)
    if scale is not None:
        ob.scale = scale if isinstance(scale, (tuple, list)) else (scale,) * 3; ob.keyframe_insert('scale', frame=f)

# ------------------------------------------------------------------ characters
INK = M('#161616', 0.35); WHITE_E = M('#FFFFFF', 0.2, emit=0.3); TEETH = M('#FFFFFF', 0.3)
MOUTH_IN = M('#5A1E1E', 0.5); TONGUE = M('#E86A6A', 0.5)
NOSE_COLORS = {'skin': None, 'blue': ('#2F6BFF', 0.5), 'bluer': ('#2F7BFF', 1.6),
               'electric': ('#00D8FF', 3.2), 'navy': ('#0B2266', 0.15), 'bluest': ('#2F7BFF', 2.2)}

EYES = {'open': 'open', 'big': 'big', 'half': 'half', 'happy': 'happyc', 'narrow': 'narrow', 'side': 'side', 'closed': 'closed'}
EXPR = {  # eyes, brows, mouth
    'neutral': ('open', 'flat', 'smile'), 'happy': ('happyc', 'raised', 'grin'), 'fake': ('open', 'raised', 'fake'),
    'smug': ('half', 'oneup', 'smirk'), 'angry': ('narrow', 'angry', 'frown'), 'shout': ('big', 'angry', 'shout'),
    'surprised': ('big', 'raised', 'o'), 'worried': ('open', 'worried', 'wobbly'), 'deadpan': ('half', 'flat', 'flat'),
    'side': ('side', 'flat', 'flat'), 'determined': ('narrow', 'angry', 'flat'), 'sad': ('open', 'worried', 'frown'),
    'whisper': ('half', 'worried', 'osmall'), 'talk': ('open', 'raised', 'grin'), 'smile': ('open', 'raised', 'smile'),
    'sideworried': ('side', 'worried', 'wobbly'), 'shocked': ('big', 'raised', 'shout'), 'sidesmug': ('side', 'oneup', 'smirk'),
}

def build_face(neck, skin, which):
    y = -0.612; out = {}
    lid = M(skin, 0.5)
    def eyes(kind):
        o = []
        for s in (-1, 1):
            x = 0.25 * s
            if kind in ('open', 'big', 'half', 'narrow', 'side'):
                rx, rz = {'open': (0.1, 0.14), 'big': (0.12, 0.17), 'half': (0.1, 0.14), 'narrow': (0.1, 0.075), 'side': (0.1, 0.13)}[kind]
                z = 0.7 if kind != 'narrow' else 0.68
                o.append(poly('eye', ell(x, z, rx, rz), INK, neck, y))
                hx = 0.035 if kind != 'side' else 0.06
                o.append(poly('hi', ell(x + hx * (1 if kind == 'side' else 1) + (0.0), z + rz * 0.42, rx * 0.36, rx * 0.36), WHITE_E, neck, y - 0.004))
                if kind == 'half':
                    o.append(poly('lid', [(x - rx - 0.02, z + 0.005), (x + rx + 0.02, z + 0.005), (x + rx + 0.02, z + rz + 0.03), (x - rx - 0.02, z + rz + 0.03)], lid, neck, y - 0.008))
                    o.append(stroke('lidline', [(x - rx - 0.01, z + 0.005), (x + rx + 0.01, z + 0.005)], 0.022, INK, neck, y - 0.01))
                if kind == 'side':
                    o[-2].location.x = 0.045  # shift pupils sideways
                    o[-1].location.x = 0.045
            elif kind == 'happyc':
                o.append(stroke('eyeH', ell(x, 0.64, 0.1, 0.1, 20, 160, 14), 0.032, INK, neck, y))
            elif kind == 'closed':
                o.append(stroke('eyeC', ell(x, 0.72, 0.1, 0.05, 200, 340, 12), 0.03, INK, neck, y))
        return o
    def brows(kind):
        o = []
        for s in (-1, 1):
            x = 0.25 * s
            if kind == 'flat': p = [(x - 0.13, 0.93), (x + 0.13, 0.93)]
            elif kind == 'raised': p = [(x - 0.13, 0.95), (x, 0.99), (x + 0.13, 0.95)]
            elif kind == 'angry': p = [(x + 0.14 * s, 0.97), (x - 0.12 * s, 0.86)]
            elif kind == 'worried': p = [(x + 0.14 * s, 0.88), (x - 0.12 * s, 0.97)]
            elif kind == 'oneup': p = [(x - 0.13, 0.99 if s > 0 else 0.92), (x + 0.13, 1.0 if s > 0 else 0.92)]
            o.append(stroke('brow', p, 0.034, INK, neck, y))
        return o
    def mouth(kind):
        o = []
        if kind == 'smile': o.append(stroke('m', ell(0, 0.33, 0.16, 0.08, 200, 340, 16), 0.026, INK, neck, y))
        elif kind == 'grin':
            o.append(poly('m', ell(0, 0.33, 0.22, 0.16, 180, 360, 20), MOUTH_IN, neck, y))
            o.append(poly('t', ell(0, 0.2, 0.1, 0.05, 0, 180, 12), TONGUE, neck, y - 0.004))
        elif kind == 'fake':
            pts = [(-0.24, 0.34), (0.24, 0.34), (0.2, 0.22), (-0.2, 0.22)]
            o.append(poly('m', pts, TEETH, neck, y)); o.append(stroke('mo', pts + [pts[0]], 0.018, INK, neck, y - 0.004))
            o.append(stroke('mt', [(-0.22, 0.28), (0.22, 0.28)], 0.01, INK, neck, y - 0.004))
            for x in (-0.12, 0, 0.12): o.append(stroke('mv', [(x, 0.225), (x, 0.335)], 0.008, INK, neck, y - 0.004))
        elif kind == 'frown': o.append(stroke('m', ell(0, 0.22, 0.15, 0.08, 20, 160, 14), 0.026, INK, neck, y))
        elif kind == 'o': o.append(poly('m', ell(0, 0.28, 0.08, 0.1), MOUTH_IN, neck, y))
        elif kind == 'osmall': o.append(poly('m', ell(0, 0.3, 0.05, 0.055), MOUTH_IN, neck, y))
        elif kind == 'shout':
            o.append(poly('m', ell(0, 0.28, 0.2, 0.17), MOUTH_IN, neck, y))
            o.append(poly('t', ell(0, 0.17, 0.12, 0.05, 0, 180, 12), TONGUE, neck, y - 0.004))
        elif kind == 'flat': o.append(stroke('m', [(-0.13, 0.3), (0.13, 0.3)], 0.024, INK, neck, y))
        elif kind == 'smirk': o.append(stroke('m', [(-0.14, 0.3), (0.02, 0.29), (0.15, 0.36)], 0.024, INK, neck, y))
        elif kind == 'wobbly': o.append(stroke('m', [(-0.15, 0.3), (-0.08, 0.33), (0, 0.29), (0.08, 0.33), (0.15, 0.3)], 0.022, INK, neck, y))
        return o
    for e in which:
        ey, br, mo = EXPR[e]
        out[e] = eyes(ey) + brows(br) + mouth(mo)
    return out

def actor(name, skin='#F2C29B', shirt='#3BAA4A', pants='#2F4F8A', shoes='#F2F2F2', hair='#5A3620',
          hairstyle='messy', leg_len=1.0, arm_th=1.0, torso_w=2.0, head=1.2, scale=1.0, exprs=None, nose='skin',
          sleeves=None, hood=True, extras=None):
    A = {'name': name, 'skin': skin}
    root = empty(name); body = empty(name + '_body', root); A['root'], A['body'] = root, body
    LH = 2.0 * leg_len
    sk, sh_m, pa, so = M(skin, 0.5), M(shirt, 0.55), M(pants, 0.6), M(shoes, 0.5)
    hips = {}
    for side, x in (('R', -0.5), ('L', 0.5)):
        h = empty(name + 'hip' + side, body, (x * torso_w / 2, 0, LH)); hips[side] = h
        box('leg', (0.97, 1.0, LH - 0.3), (0, 0, -(LH - 0.3) / 2), pa, h, bevel=0.07)
        box('shoe', (1.03, 1.1, 0.32), (0, -0.04, -LH + 0.16), so, h, bevel=0.09)
    box('torso', (torso_w, 1.0, 2.0), (0, 0, LH + 1.0), sh_m, body, bevel=0.08)
    if hood:
        box('hood', (torso_w * 0.78, 0.42, 0.5), (0, 0.42, LH + 1.95), M(shirt, 0.6), body, bevel=0.14)
        for x in (-0.25, 0.25): box('str', (0.07, 0.07, 0.55), (x, -0.53, LH + 1.55), M('#F4F4F4'), body, bevel=0.02)
        box('pocket', (1.2 * torso_w / 2, 0.06, 0.5), (0, -0.52, LH + 0.45), M(shirt, 0.75), body, bevel=0.03)
    sh = {}
    sl = M(sleeves or shirt, 0.55)
    for side, sgn in (('R', -1), ('L', 1)):
        s = empty(name + 'sh' + side, body, (sgn * (torso_w / 2 + 0.5 * arm_th), 0, LH + 1.5)); sh[side] = s
        box('arm', (0.97 * arm_th, 1.0 * arm_th, 1.6), (0, 0, -0.3), sl, s, bevel=0.07)
        box('hand', (0.93 * arm_th, 0.95 * arm_th, 0.36), (0, 0, -1.28), sk, s, bevel=0.08)
    neck = empty(name + '_neck', body, (0, 0, LH + 2.0)); neck.scale = (head / 1.2,) * 3
    box('head', (1.2, 1.2, 1.2), (0, 0, 0.62), sk, neck, bevel=0.17)
    # nose: own material so it can change colour
    nm = M(skin, 0.4, name=name + '_nose'); A['nose_mat'] = nm
    box('nose', (0.2, 0.13, 0.19), (0, -0.66, 0.47), nm, neck, bevel=0.05)
    hm = M(hair, 0.6)
    def hb(sz, c, bev=0.08): return box('hair', sz, c, hm, neck, bevel=bev)
    if hairstyle in ('messy', 'short', 'headband', 'pigtails', 'long', 'bun', 'tophat'):
        hb((1.32, 1.3, 0.32), (0, 0.03, 1.2), 0.12); hb((1.32, 0.3, 0.9), (0, 0.52, 0.85))
        for x in (-0.63, 0.63): hb((0.1, 1.05, 0.45), (x, 0.08, 1.02), 0.04)
    if hairstyle == 'messy':
        for i, (x, w, h) in enumerate(((-0.38, 0.4, 0.26), (0.03, 0.44, 0.3), (0.42, 0.36, 0.22))):
            hb((w, 0.18, h), (x, -0.6, 1.12 - h / 2 + 0.08), 0.06)
        for x, rz in ((-0.3, 20), (0.15, -10), (0.45, -25)):
            b = hb((0.3, 0.3, 0.32), (0, 0, 0)); b.location = (x, 0.1, 1.42); b.rotation_euler = (0, R(rz), R(30))
    if hairstyle == 'bun':
        hb((0.6, 0.6, 0.5), (0, 0.15, 1.55), 0.2)
    if hairstyle == 'pigtails':
        for x in (-0.78, 0.78): hb((0.35, 0.35, 0.55), (x, 0.2, 0.85), 0.15)
        hb((1.0, 0.16, 0.2), (0, -0.6, 1.08), 0.06)
    if hairstyle == 'long':
        hb((1.36, 0.35, 1.5), (0, 0.5, 0.55)); hb((1.0, 0.16, 0.2), (0, -0.6, 1.08), 0.06)
    if hairstyle == 'headband':
        box('band', (1.3, 1.28, 0.16), (0, 0, 1.02), M('#E53935', 0.5), neck, bevel=0.05)
    if hairstyle == 'tophat':
        hat = M('#1C1C24', 0.4)
        box('brim', (1.6, 1.6, 0.08), (0, 0, 1.28), hat, neck, bevel=0.04)
        box('hat', (1.0, 1.0, 0.95), (0, 0, 1.78), hat, neck, bevel=0.05)
        box('hband', (1.03, 1.03, 0.16), (0, 0, 1.4), M('#C62828', 0.5), neck, bevel=0.02)
    if hairstyle == 'baby':
        b = hb((0.22, 0.22, 0.3), (0, 0, 0)); b.location = (0.05, -0.1, 1.32); b.rotation_euler = (R(-20), 0, R(15))
    A.update(dict(hips=hips, sh=sh, neck=neck, faces=build_face(neck, skin, exprs or ['neutral']), LH=LH))
    root.scale = (scale,) * 3
    A['extras'] = {}
    if extras: extras(A)
    set_nose(A, nose)
    return A

def set_nose(A, kind, f=None):
    b = bsdf(A['nose_mat'])
    if kind == 'skin': col, em = A['skin'], 0.0
    else: col, em = NOSE_COLORS[kind]
    b.inputs['Base Color'].default_value = (*lin(col), 1); b.inputs['Emission Color'].default_value = (*lin(col), 1)
    b.inputs['Emission Strength'].default_value = em
    if f is not None:
        b.inputs['Base Color'].keyframe_insert('default_value', frame=f)
        b.inputs['Emission Color'].keyframe_insert('default_value', frame=f)
        b.inputs['Emission Strength'].keyframe_insert('default_value', frame=f)

def nose_change(A, f, a, b):
    set_nose(A, a, f - 1); set_nose(A, b, f)

def set_expr(A, e, f=None):
    for k, objs in A['faces'].items():
        for o in objs:
            o.hide_render = (k != e)
            if f is not None: o.keyframe_insert('hide_render', frame=f)

def talk(A, f0, f1, a='talk', b='smile', step=4):
    for i, f in enumerate(range(f0, f1, step)): set_expr(A, a if i % 2 == 0 else b, f)

# ------------------------------------------------------------------ cast
def mayor_extras(A):
    neck, body = A['neck'], A['body']
    poly('stache', [(-0.28, 0.4), (-0.05, 0.43), (0, 0.4), (0.05, 0.43), (0.28, 0.4), (0.2, 0.35), (0, 0.375), (-0.2, 0.35)], M('#EEEEEE', 0.5), neck, -0.625)
    s = box('sash', (0.35, 1.06, 2.3), (0, 0, 0), M('#C62828', 0.5), body); s.location = (0, 0, A['LH'] + 1.0); s.rotation_euler = (0, R(35), 0)
    box('medal', (0.3, 0.08, 0.3), (0.35, -0.56, A['LH'] + 1.2), M('#F2B826', 0.25, 1.0), body, bevel=0.05)
def phone_extras(A):
    s = A['sh']['R']
    ph = empty('phone', s, (0, -0.55, -1.25)); A['extras']['phone'] = ph
    top = box('ph_top', (0.55, 0.08, 0.5), (0, 0, 0.25), M('#20232B', 0.3), ph, bevel=0.03)
    bot = box('ph_bot', (0.55, 0.08, 0.5), (0, 0, -0.25), M('#20232B', 0.3), ph, bevel=0.03)
    box('scr1', (0.47, 0.02, 0.44), (0, -0.05, 0.25), M('#5FD3FF', 0.2, emit=2.0), top)
    box('scr2', (0.47, 0.02, 0.44), (0, -0.05, -0.25), M('#5FD3FF', 0.2, emit=2.0), bot)
    A['extras']['ph_top'], A['extras']['ph_bot'] = top, bot
def pip_extras(A):
    glue = []
    for side in ('R', 'L'):
        for dx, dz, r in ((0.2, -1.4, 0.16), (-0.25, -1.3, 0.12), (0.05, -1.5, 0.14)):
            glue.append(prim('uv_sphere', M('#FFFFFF', 0.15), (dx, -0.4, dz), (r, r, r), parent=A['sh'][side], smooth=True, segments=12, ring_count=8))
    A['extras']['glue'] = glue
def baby_extras(A):
    box('diaper', (2.1, 1.1, 0.8), (0, 0, A['LH'] + 0.2), M('#FFFFFF', 0.5), A['body'], bevel=0.15)
    hm = empty('hammer', A['sh']['R'], (0, -0.55, -1.3)); A['extras']['hammer'] = hm
    g = M('#F2B826', 0.2, 1.0)
    box('hh', (0.18, 0.18, 1.2), (0, 0, 0.3), M('#8B5A2B', 0.5), hm, bevel=0.04)
    box('hhead', (0.75, 0.38, 0.38), (0, 0, 0.95), g, hm, bevel=0.06)
    crumbs = [box('crumb', (s, s, s), (x, -0.64, z), g, A['neck'], bevel=0.01) for x, z, s in ((-0.3, 0.3, 0.07), (0.28, 0.2, 0.06), (0.12, 0.12, 0.05), (-0.15, 0.95, 0.05), (0.35, 0.5, 0.06))]
    A['extras']['crumbs'] = crumbs

exec(open(os.path.join(ROOT, 'v2_chars.py')).read())
CAST = {}
CAST['ollie'] = actor('ollie', shirt='#3BAA4A', exprs=['neutral', 'happy', 'deadpan', 'determined', 'surprised', 'worried', 'smile', 'talk', 'fake', 'shocked', 'sideworried', 'sad', 'whisper', 'side'], nose='skin')
CAST['mayor'] = actor('mayor', skin='#F0BE9A', shirt='#24305E', pants='#1B2347', shoes='#202020', hair='#E8E8E8', hairstyle='tophat', hood=False, torso_w=2.3,
                      exprs=['fake', 'shout', 'angry', 'happy', 'side', 'neutral', 'talk', 'surprised'], nose='blue', extras=mayor_extras)
CAST['phone'] = actor('phone', skin='#F5CBA7', shirt='#FF6FB5', pants='#5B3C88', hair='#F4D35E', hairstyle='bun', hood=False,
                      exprs=['happy', 'talk', 'fake', 'worried', 'smile', 'neutral'], nose='blue', extras=phone_extras)
CAST['gym'] = actor('gym', skin='#C68A5E', shirt='#9EA7B3', sleeves='#C68A5E', pants='#1E1E1E', hair='#2B1B10', hairstyle='headband', hood=False,
                    torso_w=2.5, arm_th=1.55, leg_len=0.5, exprs=['happy', 'smug', 'worried', 'fake', 'neutral'], nose='blue')
CAST['baby'] = actor('baby', skin='#F7D1B5', shirt='#9AD4FF', pants='#FFFFFF', shoes='#F7D1B5', hair='#E0B070', hairstyle='baby', hood=False,
                     leg_len=0.45, head=1.7, scale=0.55, exprs=['smug', 'sidesmug', 'neutral', 'happy'], nose='blue', extras=baby_extras)
CAST['pip'] = actor('pip', skin='#F2C29B', shirt='#FFD23F', pants='#E5546B', hair='#5A3620', hairstyle='pigtails', hood=False,
                    head=1.35, scale=0.72, exprs=['worried', 'whisper', 'sad', 'neutral', 'happy', 'sideworried'], nose='skin', extras=pip_extras)
CAST['mom'] = actor('mom', skin='#F2C29B', shirt='#8E5BD8', pants='#30365A', hair='#6B3E26', hairstyle='long', hood=False,
                    exprs=['happy', 'smile', 'talk', 'neutral'], nose='blue')
CAST['statue'] = actor('statue', skin='#F2B826', shirt='#F2B826', pants='#F2B826', shoes='#F2B826', hair='#F2B826', hairstyle='tophat', hood=False,
                       torso_w=2.3, exprs=['happy'], nose='skin', extras=mayor_extras)
# statue: everything gold & metallic
for o in CAST['statue']['root'].children_recursive:
    if o.type in ('MESH', 'CURVE') and o.data.materials:
        o.data.materials[0] = M('#F2B826', 0.25, 1.0) if o.name not in ('eye', 'hi') else o.data.materials[0]
FOLK_SHIRTS = ['#E53935', '#1E88E5', '#FB8C00', '#8E24AA', '#00ACC1', '#FDD835', '#6D4C41', '#43A047', '#F06292', '#5C6BC0']
FOLK_HAIR = [('short', '#2B1B10'), ('long', '#F4D35E'), ('messy', '#C0392B'), ('bun', '#3E2723'), ('short', '#9E9E9E'), ('pigtails', '#111111'),
             ('short', '#E0B070'), ('long', '#5A3620'), ('headband', '#111111'), ('bun', '#F4D35E')]
FOLK_SKIN = ['#F2C29B', '#C68A5E', '#8D5524', '#F7D1B5', '#E0AC69']
FOLK = []
for i in range(12):
    hs, hc = FOLK_HAIR[i % len(FOLK_HAIR)]
    FOLK.append(actor(f'folk{i}', skin=FOLK_SKIN[i % 5], shirt=FOLK_SHIRTS[i % 10], pants=['#2F4F8A', '#30365A', '#5D4037', '#263238'][i % 4],
                      hair=hc, hairstyle=hs, hood=(i % 3 == 0), scale=1.0 if i < 9 else 0.7,
                      exprs=['fake', 'side', 'surprised', 'happy', 'shout', 'neutral', 'smug', 'talk'], nose='blue'))
ALL = list(CAST.values()) + FOLK
STORE = Vector((3000, 0, 0))

# ------------------------------------------------------------------ props
PROPS = {}
def make_props():
    g = M('#F2B826', 0.25, 1.0)
    # magnifying glass
    mg = empty('magnifier'); PROPS['magnifier'] = mg
    prim('torus', g, (0, 0, 0.55), rot=(90, 0, 0), parent=mg, major_radius=0.42, minor_radius=0.06, major_segments=32, minor_segments=8)
    lens = prim('cylinder', M('#BFE8FF', 0.05, alpha=0.25), (0, 0, 0.55), (0.42, 0.42, 0.02), rot=(90, 0, 0), parent=mg, vertices=32)
    box('mhandle', (0.12, 0.12, 0.7), (0, 0, -0.2), M('#6B3E1F', 0.5), mg, bevel=0.04)
    # podium with sign
    pd = empty('podium'); PROPS['podium'] = pd
    box('pod', (1.8, 1.0, 2.2), (0, 0, 1.1), M('#7B4A26', 0.5), pd, bevel=0.06)
    box('podsign', (1.7, 0.06, 0.9), (0, -0.53, 1.35), M('#FFFFFF', 0.4), pd, bevel=0.02)
    text('BLUE SINCE', 0.24, M('#1E4FD8', 0.4), (0, -0.58, 1.5), parent=pd, extrude=0.01)
    text('1998', 0.36, M('#1E4FD8', 0.4), (0, -0.58, 1.17), parent=pd, extrude=0.01)
    # kitchen table + meatloaf (inside kitchen)
    # sparkle star (reused)
    st = empty('sparkle'); PROPS['sparkle'] = st
    pts = []
    for i in range(16):
        r = 0.6 if i % 2 == 0 else 0.16; a = i / 16 * 2 * math.pi
        pts.append((r * math.cos(a), r * math.sin(a)))
    PROPS['spark_mat'] = M('#FFFFFF', 0.2, emit=6.0, name='spark')
    poly('star', pts, PROPS['spark_mat'], st, 0)
    st.rotation_euler = (R(90), 0, 0); st.scale = (0, 0, 0)
    # confetti
    conf = []
    cols = ['#FF5252', '#FFD740', '#40C4FF', '#69F0AE', '#E040FB', '#FFFFFF']
    for i in range(140):
        c = box('conf', (0.18, 0.02, 0.12), (0, 0, 0), M(cols[i % 6], 0.4, emit=0.3)); c.location = STORE; conf.append(c)
    PROPS['confetti'] = conf

# ------------------------------------------------------------------ town
WIN = M('#BFE6FF', 0.15, emit=0.0, name='window')
LAMPS = []
def tree(x, y, s=1.0):
    box('trunk', (0.5 * s, 0.5 * s, 2.2 * s), (x, y, 1.1 * s), M('#7A4E2D', 0.8))
    o = prim('ico_sphere', M(rnd.choice(['#4CAF50', '#5DBB4C', '#43A047']), 0.8), (x, y, 3.0 * s), (1.6 * s, 1.6 * s, 1.5 * s), subdivisions=1)
def palm(x, y, s=1.0):
    trunk = M('#9C6B3F', 0.8); leaf = M('#3FAE49', 0.7)
    for i in range(6):
        box('pseg', (0.42 * s, 0.42 * s, 0.75 * s), (x + i * 0.08 * s, y, 0.38 * s + i * 0.72 * s), trunk)
    tx, tz = x + 0.45 * s, 4.6 * s
    for k in range(7):
        a = k / 7 * 360
        l = box('leaf', (2.4 * s, 0.55 * s, 0.1 * s), (1.1 * s, 0, 0), leaf); l.location = (tx, y, tz)
        l.rotation_euler = (0, R(18), R(a))
def lamp(x, y):
    box('lpost', (0.18, 0.18, 4.2), (x, y, 2.1), M('#2D3038', 0.4))
    lm = M('#FFF3C4', 0.3, emit=0.0, name=f'lamp{len(LAMPS)}')
    box('lhead', (0.6, 0.6, 0.45), (x, y, 4.35), lm)
    ld = bpy.data.lights.new('lamp', 'POINT'); ld.energy = 0; ld.color = lin('#FFD58A'); ld.shadow_soft_size = 0.3
    lo = link(bpy.data.objects.new('lamp', ld), None, (x, y, 4.0)); LAMPS.append((lm, ld))
def house(x, y, w, d, h, wall, roof, door='#B23A48'):
    box('wall', (w, d, h), (x, y, h / 2), M(wall, 0.8))
    prism('roof', w + 0.6, d + 0.8, 2.2, M(roof, 0.7), (x, y, h))
    box('door', (1.2, 0.1, 2.2), (x, y - d / 2 - 0.03, 1.1), M(door, 0.6))
    for dx in (-w / 3.2, w / 3.2):
        box('win', (1.2, 0.1, 1.1), (x + dx, y - d / 2 - 0.03, h * 0.62), WIN)
        box('wtrim', (1.4, 0.06, 1.3), (x + dx, y - d / 2 - 0.01, h * 0.62), M('#FFFFFF', 0.6))
    box('step', (2.4, 1.0, 0.3), (x, y - d / 2 - 0.5, 0.15), M('#D9D4CC', 0.8))
def shop(x, y, w, d, h, wall, sign, sign_col, awn):
    box('swall', (w, d, h), (x, y, h / 2), M(wall, 0.8))
    box('sroof', (w + 0.4, d + 0.4, 0.35), (x, y, h + 0.17), M('#FFFFFF', 0.7))
    box('sdoor', (1.4, 0.1, 2.4), (x, y - d / 2 - 0.03, 1.2), M('#3B3F4A', 0.4))
    box('swin', (w * 0.32, 0.1, 1.8), (x - w * 0.28, y - d / 2 - 0.03, 1.6), WIN)
    box('swin2', (w * 0.32, 0.1, 1.8), (x + w * 0.28, y - d / 2 - 0.03, 1.6), WIN)
    box('signb', (w * 0.75, 0.25, 1.1), (x, y - d / 2 - 0.15, h - 0.8), M(sign_col, 0.5))
    text(sign, 0.75, M('#FFFFFF', 0.4, emit=0.3), (x, y - d / 2 - 0.3, h - 0.8))
    for i in range(int(w / 0.8)):
        a = box('awn', (0.8, 1.6, 0.08), (0, 0, 0), M(awn if i % 2 == 0 else '#FFFFFF', 0.6))
        a.location = (x - w / 2 + 0.4 + i * 0.8, y - d / 2 - 0.7, 3.25); a.rotation_euler = (R(-22), 0, 0)
def fence(x0, x1, y):
    fm = M('#FFFFFF', 0.6)
    x = x0
    while x <= x1:
        box('picket', (0.16, 0.08, 1.0), (x, y, 0.5), fm); x += 0.4
    box('rail', (x1 - x0, 0.06, 0.12), ((x0 + x1) / 2, y + 0.06, 0.7), fm)

def build_town():
    box('ground', (600, 600, 0.2), (0, 0, -0.1), M('#69C64B', 0.9))
    box('road', (200, 6, 0.04), (0, 0, 0.02), M('#4A4F5A', 0.8))
    for x in range(-90, 92, 4): box('dash', (1.8, 0.18, 0.02), (x, 0, 0.05), M('#FFD23F', 0.6))
    for y in (4, -4): box('walk', (200, 2.2, 0.16), (0, y, 0.08), M('#E3E1DC', 0.85))
    # plaza south of the road
    box('plaza', (28, 22, 0.1), (0, -17, 0.05), M('#D9CFBE', 0.85))
    for i in range(-6, 7):
        box('pl', (0.06, 22, 0.02), (i * 2.2, -17, 0.11), M('#D6CEBF', 0.9))
    # town hall
    th = M('#FFFFFF', 0.7)
    box('hall', (16, 8, 7), (0, -32, 3.5), th)
    box('hall_top', (17, 9, 0.6), (0, -32, 7.3), M('#E9E9E9', 0.7))
    prim('uv_sphere', M('#4C8DFF', 0.4), (0, -32, 7.6), (3, 3, 3), segments=16, ring_count=8)
    box('cap', (0.3, 0.3, 1.2), (0, -32, 11.0), M('#F2B826', 0.3, 1.0))
    for i in range(6):
        prim('cylinder', th, (-6.25 + i * 2.5, -27.4, 3.3), (0.45, 0.45, 3.3), vertices=10)
    prism('ped', 16.5, 1.6, 2.0, th, (0, -27.6, 6.6)).rotation_euler = (0, 0, 0)
    box('band', (16.5, 1.4, 0.6), (0, -27.4, 6.4), M('#F0F0F0', 0.7))
    text('TOWN HALL', 0.75, M('#24305E', 0.5), (0, -28.15, 6.42), extrude=0.02)
    for k in range(3): box('steps', (12 - k * 0.6, 1.2, 0.3), (0, -26.2 + k * 0.5 - 1.0, 0.15 + k * 0.3), M('#E7E3DA', 0.8))
    for i in range(4):
        box('door', (1.6, 0.1, 2.8), (-4.5 + i * 3, -27.96, 1.5), M('#24305E', 0.5))
    # statue pedestal at plaza center (statue actor placed per shot)
    box('pedestal', (2.6, 2.6, 1.4), (0, -14, 0.7), M('#F4F1EA', 0.7), bevel=0.05)
    box('pedtrim', (2.8, 2.8, 0.2), (0, -14, 1.4), M('#F2B826', 0.3, 1.0))
    # north side: shops & houses facing the road
    shop(-14, 10, 8, 6, 5, '#FFC1DC', 'PHONES', '#E91E63', '#FF6FB5')
    shop(-5, 10, 8, 6, 5, '#B0BEC5', 'GYM', '#263238', '#E53935')
    shop(4, 10, 8, 6, 5, '#FFE082', 'BAKERY', '#FB8C00', '#FFB74D')
    house(15, 10, 7, 6, 4.5, '#81D4FA', '#3F51B5')   # Ollie's house
    house(25, 10, 7, 6, 4.5, '#FFAB91', '#6D4C41', '#2E7D32')
    house(-24, 10, 7, 6, 4.5, '#C5E1A5', '#8D6E63')
    house(-33, 10, 7, 6, 4.5, '#FFF59D', '#C62828')
    house(34, 10, 7, 6, 4.5, '#CE93D8', '#37474F')
    # south side beyond the plaza
    house(-24, -10, 7, 6, 4.5, '#FFCC80', '#5D4037'); bpy.context.view_layer.update()
    house(24, -10, 7, 6, 4.5, '#B2EBF2', '#455A64')
    for o in list(scene.objects)[-12:]:
        pass
    for x in (-20, -10, 10, 20, 30, -30): palm(x, 6.2, 0.9)
    for x, y in ((-16, -22), (16, -22), (-16, -12), (16, -12), (-40, -6), (40, -6), (-45, 18), (45, 20), (0, 22), (12, 24), (-12, 26)):
        tree(x, y, rnd.uniform(0.9, 1.3))
    for x in range(-36, 40, 12):
        lamp(x, 5.4); lamp(x + 6, -5.4)
    fence(11.5, 18.5, 6.6); fence(21.5, 28.5, 6.6)
    # mountains & clouds
    for i in range(18):
        a = i / 18 * 2 * math.pi; r = rnd.uniform(110, 140)
        prim('cone', M(rnd.choice(['#5CB85C', '#4CAF50', '#66BB6A']), 0.9), (r * math.cos(a), r * math.sin(a), 0),
             (rnd.uniform(18, 30), rnd.uniform(18, 30), rnd.uniform(14, 28)), vertices=7, depth=2)
    cl = M('#FFFFFF', 0.9, emit=0.4)
    for i in range(14):
        cx, cy, cz = rnd.uniform(-80, 80), rnd.uniform(-60, 80), rnd.uniform(28, 45)
        for k in range(4):
            prim('ico_sphere', cl, (cx + k * 2.2 - 3, cy + rnd.uniform(-1, 1), cz + rnd.uniform(-0.5, 1)), (2.2 + rnd.random(), 1.8, 1.4 + rnd.random()), subdivisions=1)

def build_kitchen(o=Vector((200, 0, 0))):
    box('kfloor', (14, 12, 0.2), o + Vector((0, 0, -0.1)), M('#F4E1C1', 0.8))
    for i in range(-3, 4):
        for j in range(-3, 3):
            if (i + j) % 2 == 0: box('tile', (2, 2, 0.02), o + Vector((i * 2, j * 2, 0.01)), M('#E8C99A', 0.8))
    box('kwall', (14, 0.3, 8), o + Vector((0, 6, 4)), M('#FFE9A8', 0.8))
    box('kwallL', (0.3, 12, 8), o + Vector((-7, 0, 4)), M('#FFE0B2', 0.8))
    box('kwallR', (0.3, 12, 8), o + Vector((7, 0, 4)), M('#FFE0B2', 0.8))
    box('kwin', (3, 0.1, 2.2), o + Vector((-2.5, 5.84, 4.4)), WIN)
    box('kcab', (5, 1.6, 2.6), o + Vector((3.5, 5.0, 1.3)), M('#4FC3F7', 0.6), bevel=0.05)
    box('kcabtop', (5.2, 1.8, 0.2), o + Vector((3.5, 5.0, 2.7)), M('#FFFFFF', 0.5))
    box('ktable', (4.5, 2.6, 0.25), o + Vector((0, 0, 2.3)), M('#A1683A', 0.6), bevel=0.04)
    for dx in (-2, 2):
        for dy in (-1.1, 1.1): box('kleg', (0.2, 0.2, 2.2), o + Vector((dx, dy, 1.1)), M('#7B4A26', 0.6))
    box('cloth', (3.6, 1.9, 0.03), o + Vector((0, 0, 2.44)), M('#E53935', 0.7))
    prim('cylinder', M('#FFFFFF', 0.3), o + Vector((0, -0.2, 2.5)), (0.95, 0.95, 0.05), vertices=24)
    box('meatloaf', (1.3, 0.75, 0.55), o + Vector((0, -0.2, 2.82)), M('#7B4421', 0.7), bevel=0.15)
    box('sauce', (1.25, 0.7, 0.08), o + Vector((0, -0.2, 3.1)), M('#C62828', 0.4), bevel=0.04)
    ld = bpy.data.lights.new('klight', 'AREA'); ld.energy = 900; ld.size = 8; ld.color = lin('#FFF1DA')
    link(bpy.data.objects.new('klight', ld), None, o + Vector((0, -2, 7.5)))

# ------------------------------------------------------------------ world / lights / camera
def world_setup():
    w = bpy.data.worlds.new('W'); scene.world = w
    if w.node_tree is None: w.use_nodes = True
    n, l = w.node_tree.nodes, w.node_tree.links
    bg = n['Background']; tc = n.new('ShaderNodeTexCoord'); sep = n.new('ShaderNodeSeparateXYZ'); ramp = n.new('ShaderNodeValToRGB')
    l.new(tc.outputs['Generated'], sep.inputs[0]); l.new(sep.outputs['Z'], ramp.inputs[0]); l.new(ramp.outputs['Color'], bg.inputs['Color'])
    return ramp, bg
RAMP, BG = world_setup()
sd = bpy.data.lights.new('sun', 'SUN'); SUN = link(bpy.data.objects.new('sun', sd))
SUN.rotation_euler = (R(38), 0, R(70))
def set_time(t):
    e0, e1 = RAMP.color_ramp.elements
    e0.position, e1.position = 0.0, 0.55
    if t == 'day':
        e0.color = (*lin('#CFEFFF'), 1); e1.color = (*lin('#3E98FF'), 1); BG.inputs['Strength'].default_value = 0.75
        sd.energy = 4.2; fd.energy = 0; pd_.energy = 0; sd.color = lin('#FFF4E0'); sd.angle = R(6)
        bsdf(WIN).inputs['Emission Strength'].default_value = 0.0
        for lm, ld in LAMPS: bsdf(lm).inputs['Emission Strength'].default_value = 0; ld.energy = 0
    else:
        e0.color = (*lin('#2B3F8C'), 1); e1.color = (*lin('#0A1035'), 1); BG.inputs['Strength'].default_value = 0.6
        sd.energy = 1.4; sd.color = lin('#9DB8FF'); sd.angle = R(3); fd.energy = 90; pd_.energy = 500
        bsdf(WIN).inputs['Emission Color'].default_value = (*lin('#FFD27A'), 1)
        bsdf(WIN).inputs['Emission Strength'].default_value = 2.2
        for lm, ld in LAMPS: bsdf(lm).inputs['Emission Strength'].default_value = 8; ld.energy = 250

cd = bpy.data.cameras.new('cam'); CAM = link(bpy.data.objects.new('cam', cd)); scene.camera = CAM
fd = bpy.data.lights.new('camfill', 'POINT'); fd.energy = 0; fd.color = lin('#FFE2B8'); fd.shadow_soft_size = 1.0
CAMFILL = link(bpy.data.objects.new('camfill', fd), CAM, (0.6, 0.8, 0))
pd_ = bpy.data.lights.new('porch', 'POINT'); pd_.energy = 0; pd_.color = lin('#FFC977'); pd_.shadow_soft_size = 0.6
PORCH = link(bpy.data.objects.new('porch', pd_), None, (15, 6.0, 3.6))
TGT = empty('tgt')
c = CAM.constraints.new('TRACK_TO'); c.target = TGT; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
cd.dof.use_dof = True; cd.dof.focus_object = TGT; cd.clip_end = 800
def cam(f, loc, tgt, lens=None, roll=0):
    CAM.location = loc; CAM.keyframe_insert('location', frame=f)
    TGT.location = tgt; TGT.keyframe_insert('location', frame=f)
    if lens: cd.lens = lens; cd.keyframe_insert('lens', frame=f)
def cam2(n, l0, t0, l1, t1, lens0=35, lens1=None, fstop=4.0):
    cd.dof.aperture_fstop = fstop
    cam(1, l0, t0, lens0); cam(n, l1, t1, lens1 or lens0)

# ------------------------------------------------------------------ per-shot helpers
def place(A, loc, rz=0, scale=None):
    A['root'].location = loc; A['root'].rotation_euler = (0, 0, R(rz))
    if scale: A['root'].scale = (scale,) * 3
def reset_all():
    for o in scene.objects: o.animation_data_clear()
    for m in bpy.data.materials:
        if m.node_tree: m.node_tree.animation_data_clear()
    cd.animation_data_clear()
    for A in ALL:
        A['root'].location = STORE; A['root'].rotation_euler = (0, 0, 0)
        for p in [A['body'], A['neck']] + list(A['hips'].values()) + list(A['sh'].values()):
            p.rotation_euler = (0, 0, 0)
        A['body'].location = (0, 0, 0)
        set_expr(A, list(A['faces'])[0])
    for k in ('magnifier', 'podium'): PROPS[k].location = STORE; PROPS[k].rotation_euler = (0, 0, 0); PROPS[k].parent = None
    PROPS['sparkle'].scale = (0, 0, 0); PROPS['sparkle'].location = STORE
    for c in PROPS['confetti']: c.location = STORE
    for o in CAST['pip']['extras']['glue']: o.hide_render = True
    for o in CAST['baby']['extras']['crumbs']: o.hide_render = True
    for o in CAST['baby']['extras']['hammer'].children: o.hide_render = True
    ph = CAST['phone']['extras']
    ph['ph_top'].location = (0, 0, 0); ph['ph_top'].rotation_euler = (0, 0, 0)
    ph['ph_bot'].location = (0, 0, 0); ph['ph_bot'].rotation_euler = (0, 0, 0)
    for o in ph['phone'].children_recursive: o.hide_render = True
    for A in ALL: set_nose(A, 'skin' if A['name'] in ('ollie', 'pip', 'statue') else 'blue')
    set_nose(CAST['mayor'], 'blue')
    cd.lens = 35; cd.dof.aperture_fstop = 4.0

STATUE_PIECES = []
def set_statue(state, f=None):
    S = CAST['statue']
    if state == 'none':
        S['root'].location = STORE; return
    S['root'].scale = (1.25,) * 3
    S['sh']['R'].rotation_euler = (R(-160), 0, R(-10))  # pointing to the sky
    if state == 'intact':
        S['root'].location = (0, -14, 1.5); S['root'].rotation_euler = (0, 0, R(180)); S['neck'].rotation_euler = (0, 0, 0)
    else:  # smashed: lying next to the pedestal, head twisted
        S['root'].location = (-3.2, -15.8, 0.75); S['root'].rotation_euler = (R(90), R(10), R(160)); S['neck'].rotation_euler = (R(60), R(30), 0)

def sparkle(loc, f, size=1.0, col='#FFFFFF'):
    st = PROPS['sparkle']; st.location = loc
    bsdf(PROPS['spark_mat']).inputs['Emission Color'].default_value = (*lin(col), 1)
    st.rotation_euler = (R(90), 0, 0)
    key(st, f - 1, scale=0.0); key(st, f + 3, scale=size, rot=(90, 0, 40)); key(st, f + 9, scale=0.0, rot=(90, 0, 90))

def idle(A, n, amp=0.04, phase=0.0, speed=9.0):
    for f in range(1, n + 1, 6):
        key(A['body'], f, loc=(0, 0, amp * math.sin(f / speed + phase)))
        key(A['neck'], f, rot=(3 * math.sin(f / (speed * 1.3) + phase), 0, 4 * math.sin(f / (speed * 1.7) + phase)))

def pose(A, f, armR=None, armL=None, legR=None, legL=None, neck=None, body=None):
    if armR is not None: key(A['sh']['R'], f, rot=armR)
    if armL is not None: key(A['sh']['L'], f, rot=armL)
    if legR is not None: key(A['hips']['R'], f, rot=legR)
    if legL is not None: key(A['hips']['L'], f, rot=legL)
    if neck is not None: key(A['neck'], f, rot=neck)
    if body is not None: key(A['body'], f, loc=body)

def walk(A, f0, f1, p0, p1, rz, period=16, amp=30):
    key(A['root'], f0, loc=p0, rot=(0, 0, rz)); key(A['root'], f1, loc=p1, rot=(0, 0, rz))
    for f in range(f0, f1 + 1, 4):
        s = math.sin((f - f0) / period * 2 * math.pi)
        pose(A, f, armR=(amp * s, 0, 0), armL=(-amp * s, 0, 0), legR=(-amp * s, 0, 0), legL=(amp * s, 0, 0), body=(0, 0, 0.1 * abs(s)))

def W(shot, word_idx):
    """frame (1-based, shot-local) where word number word_idx starts (negative = from end)"""
    w = shot['words'][word_idx]
    return max(1, int(round((w[1] - shot['start']) * FPS)) + 1)

def face_rz(frm, to):
    return math.degrees(math.atan2(to[0] - frm[0], -(to[1] - frm[1])))
def front(A, dist, side=0.0, up=0.0):
    """camera point in front of A's face"""
    bpy.context.view_layer.update()
    hp = head_pos(A); m = A['root'].matrix_world.to_3x3().normalized()
    f = m @ Vector((0, -1, 0)); rgt = m @ Vector((-1, 0, 0))
    f.z = 0; f.normalize(); rgt.z = 0; rgt.normalize()
    return hp + f * dist + rgt * side + Vector((0, 0, up))
def head_pos(A):
    bpy.context.view_layer.update()
    return A['neck'].matrix_world @ Vector((0, -0.6, 0.55))

# ------------------------------------------------------------------ SHOTS
def crowd(n, center, spacing=2.6, rows=1, rz=0, exprs='fake', start=0, depth=2.4):
    out = []
    for i in range(n):
        A = FOLK[(start + i) % len(FOLK)]
        r, c = divmod(i, math.ceil(n / rows))
        per = math.ceil(n / rows)
        x = center[0] + (c - (per - 1) / 2) * spacing + (r % 2) * spacing / 2
        y = center[1] + r * depth
        place(A, (x, y, center[2]), rz); set_expr(A, exprs); out.append(A)
    return out

DAY = 'day'
def S1(s, n):
    for i, A in enumerate(crowd(6, (0, -8, 0), spacing=3.2, rows=2, exprs='happy')):
        walk(A, 1, n, A['root'].location.copy(), A['root'].location + Vector(((i % 2) * 2 - 1, 0, 0)), rz=90 if i % 2 else -90)
    cam2(n, (-26, 34, 30), (0, -10, 0), (-12, 16, 13), (0, -14, 1), 24, 24, fstop=16)
def S2(s, n):
    fl = crowd(8, (0, -9.6, 0.1), spacing=2.4, rows=2, exprs='fake', rz=180, depth=-2.2)
    for i, A in enumerate(fl): idle(A, n, phase=i)
    f = W(s, -1)
    for i, A in enumerate(fl):
        set_nose(A, 'blue', f - 1); set_nose(A, 'bluer', f + 2); set_nose(A, 'blue', f + 10)
    cam2(n, (0, 2.5, 4.6), (0, -12, 4.0), (0, 0.5, 4.6), (0, -12, 4.2), 30, 34, fstop=4)
def S3(s, n):
    A = CAST['mayor']; place(A, (0, -24.2, 0.1), 180); set_expr(A, 'fake'); idle(A, n)
    pd = PROPS['podium']; pd.location = (0, -22.9, 0.1); pd.rotation_euler = (0, 0, R(180))
    pose(A, 1, armR=(-30, 0, -10), armL=(-30, 0, 10))
    cam2(n, (3.0, -14.0, 2.2), (0, -23, 3.6), (1.8, -16.5, 2.6), (0, -23, 4.0), 32, 38, fstop=3.5)
def S4(s, n):
    A = CAST['mayor']; place(A, (0, -24.2, 0.1), 180); idle(A, n)
    PROPS['podium'].location = (0, -22.9, 0.1); PROPS['podium'].rotation_euler = (0, 0, R(180))
    talk(A, 1, n, 'fake', 'talk', 5)
    pose(A, 1, armR=(-30, 0, -10), armL=(-30, 0, 10)); pose(A, 10, armL=(-60, 0, 25))
    h = head_pos(A) + Vector((0, 0, 0.1))
    cam2(n, front(A, 4.6, 0.5, 0.1), h, front(A, 3.8, 0.35, 0.1), h, 50, 55, fstop=2.0)
def S5(s, n):
    A = CAST['mayor']; place(A, (0, -24.2, 0.1), 180); set_expr(A, 'fake')
    PROPS['podium'].location = (0, -22.9, 0.1); PROPS['podium'].rotation_euler = (0, 0, R(180))
    nose_change(A, 3, 'blue', 'bluer')
    hp = head_pos(A)
    sparkle(front(A, 0.5, -0.35, 0.25), 3, 0.5, '#9FD0FF')
    cam2(n, front(A, 3.0, 0.1), hp, front(A, 2.4, 0.05), hp, 60, 70, fstop=1.8)
def S6(s, n):
    A = CAST['phone']; place(A, (-14, 5.8, 0.16), -10); idle(A, n)
    for o in A['extras']['phone'].children_recursive: o.hide_render = False
    pose(A, 1, armR=(-85, 0, 0), armL=(-20, 0, 15))
    f = W(s, -2); talk(A, W(s, 4), f + 6, 'talk', 'happy', 4)
    set_expr(A, 'worried', f + 8)
    top, bot = A['extras']['ph_top'], A['extras']['ph_bot']
    key(top, f + 6, loc=(0, 0, 0), rot=(0, 0, 0)); key(top, f + 18, loc=(0.25, -0.3, 0.4), rot=(0, 25, 0))
    key(bot, f + 6, loc=(0, 0, 0), rot=(0, 0, 0)); key(bot, f + 18, loc=(-0.2, -0.2, -0.8), rot=(0, -30, 0))
    hp = head_pos(A)
    cam2(n, front(A, 7.5, 0.8, -0.8), hp - Vector((0, 0, 0.9)), front(A, 6.2, 0.6, -0.7), hp - Vector((0, 0, 0.8)), 36, 38, fstop=2.8)
def S7(s, n):
    A = CAST['phone']; place(A, (-14, 5.8, 0.16), -10); set_expr(A, 'fake'); idle(A, n, amp=0.02)
    nose_change(A, 6, 'blue', 'electric')
    hp = head_pos(A)
    sparkle(hp + Vector((0.4, -0.5, 0.2)), 6, 0.6, '#B8F7FF')
    cam2(n, (-13.4, 1.6, 5.4), hp + Vector((0, 0, 0.2)), (-13.6, 2.4, 5.4), hp + Vector((0, 0, 0.2)), 50, 55, fstop=2.0)
def S8(s, n):
    A = CAST['gym']; place(A, (-5, 5.8, 0.16), 5); set_expr(A, 'smug')
    for f in range(1, n + 1, 10):
        k = (f // 10) % 2
        pose(A, f, armR=(0, -95 if k else -80, -40 if k else -55), armL=(0, 95 if k else 80, 40 if k else 55))
    idle(A, n, amp=0.02)
    cam2(n, (-3.6, -1.8, 2.4), (-5, 5.8, 3.0), (-4.2, -0.6, 2.2), (-5, 5.8, 2.6), 30, 32, fstop=3.5)
def S9(s, n):
    A = CAST['gym']; place(A, (-5, 5.8, 0.16), 5); set_expr(A, 'worried')
    pose(A, 1, armR=(0, -80, -55), armL=(0, 80, 55))
    nose_change(A, 4, 'blue', 'navy')
    hp = head_pos(A)
    for f in range(1, n + 1, 2): key(A['body'], f, loc=(0.03 * (-1) ** f, 0, 0))
    cam2(n, (-4.7, 2.1, 3.7), hp, (-4.75, 2.6, 3.7), hp, 50, 58, fstop=2.0)
def S10(s, n):
    A = CAST['baby']; place(A, (4, 4.6, 0.16), 0); set_expr(A, 'smug')
    pose(A, 1, legR=(-90, 0, 0), legL=(-90, 0, 0), body=(0, 0, -0.9), armR=(-20, 0, -15), armL=(-20, 0, 15))
    set_expr(A, 'sidesmug', W(s, 5))
    hp = head_pos(A)
    cam2(n, (4.4, 0.6, 1.3), hp, (4.2, 2.0, 1.25), hp, 32, 40, fstop=2.2)
def S11(s, n):
    A = CAST['ollie']; place(A, (15, 4.2, 0.16), 0); set_expr(A, 'smile'); idle(A, n)
    hp = head_pos(A)
    cam2(n, (15.5, -8, 3.8), hp - Vector((0, 0, 1.2)), (15.2, -2.0, 4.6), hp - Vector((0, 0, 0.6)), 28, 34, fstop=2.8)
def S12(s, n):
    A = CAST['ollie']; place(A, (15, 4.2, 0.16), 0); idle(A, n)
    talk(A, 1, W(s, 4), 'talk', 'happy', 5); set_expr(A, 'happy', W(s, 4))
    for i, f in enumerate(range(1, 24, 6)): pose(A, f, armR=(0, -150 if i % 2 == 0 else -125, 0))
    pose(A, 30, armR=(0, -10, 0))
    hp = head_pos(A)
    cam2(n, (15.4, -0.6, 4.8), hp - Vector((0, 0, 0.5)), (15.3, 0.4, 4.8), hp - Vector((0, 0, 0.4)), 34, 36, fstop=2.5)
def S13(s, n):
    A = CAST['ollie']; place(A, (15, 4.2, 0.16), 0); set_expr(A, 'happy'); idle(A, n, amp=0.02)
    set_expr(A, 'deadpan', W(s, 3))
    hp = head_pos(A)
    cam(1, front(A, 4.6, 0.2), hp, 45); cam(W(s, 3) - 1, front(A, 4.4, 0.2), hp, 45)
    cam(W(s, 3), front(A, 3.6, 0.1), hp, 58); cam(n, front(A, 3.5, 0.1), hp, 58); cd.dof.aperture_fstop = 2.0

def S14(s, n):
    A = CAST['ollie']; walk(A, 1, n, (14, 4.2, 0.16), (9.5, 4.2, 0.16), -90, period=18, amp=22); set_expr(A, 'worried')
    for i, (x, y, rz) in enumerate(((8, 6.1, 180), (10.5, 6.1, 180), (13, 6.1, 180), (7.5, 2.4, 0), (11, 2.3, 0))):
        F = FOLK[i]; place(F, (x, y, 0.16), rz); set_expr(F, 'side'); idle(F, n, phase=i)
        key(F['neck'], 1, rot=(0, 0, 0)); key(F['neck'], n, rot=(0, 0, (35 if rz == 0 else -35)))
    cam2(n, (5.0, 4.0, 4.4), (14, 4.2, 3.4), (2.5, 4.0, 4.2), (9.5, 4.2, 3.4), 30, 32, fstop=4)

def S15(s, n):
    O = CAST['ollie']; place(O, (2, -12, 0.1), 180); set_expr(O, 'deadpan'); idle(O, n, amp=0.01)
    Mx = CAST['mayor']; place(Mx, (3.9, -12, 0.1), -90); set_expr(Mx, 'side')
    pose(Mx, 1, armR=(-108, 0, 0), neck=(15, 0, 0), body=(0, 0, -0.1))
    mg = PROPS['magnifier']; mg.parent = Mx['sh']['R']; mg.location = (0, -0.6, -1.6); mg.rotation_euler = (R(90), 0, R(180))
    for f in range(1, n + 1, 8): key(Mx['root'], f, loc=(3.9 + 0.15 * math.sin(f / 6), -12, 0.1), rot=(0, 0, -90))
    hp = head_pos(O)
    cam2(n, front(O, 6.5, -1.5, 0.6), hp + Vector((0.8, 0, 0)), front(O, 5.6, -1.2, 0.5), hp + Vector((0.8, 0, 0)), 32, 36, fstop=2.8)
def S16(s, n):
    A = CAST['ollie']; place(A, (15, 4.2, 0.16), 0); set_expr(A, 'determined')
    pose(A, 1, armR=(0, 0, 0), armL=(0, 0, 0)); pose(A, 10, armR=(-70, 0, 20), armL=(-70, 0, -20))
    hp = head_pos(A)
    cam(1, front(A, 5.0, 0, -0.3), hp - Vector((0, 0, 0.5)), 38); cam(n, front(A, 3.8, 0, -0.2), hp - Vector((0, 0, 0.3)), 46); cd.dof.aperture_fstop = 2.2

def S17(s, n):
    A = CAST['ollie']; place(A, (15, 4.2, 0.16), 0); set_expr(A, 'fake'); idle(A, n, amp=0.02)
    f = W(s, 2)
    pose(A, f - 2, body=(0, 0, 0)); pose(A, f + 6, body=(0, 0, 0.35), armR=(0, -40, 0), armL=(0, 40, 0), legR=(0, 0, 0))
    hp = head_pos(A)
    cam2(n, (15.0, -4.5, 3.4), hp - Vector((0, 0, 1.5)), (15.0, -3.8, 3.4), hp - Vector((0, 0, 1.3)), 32, 34, fstop=3)
def S18(s, n):
    A = CAST['ollie']; f = W(s, 2)
    kids = [FOLK[9], FOLK[10], FOLK[11]]
    place(A, (15, 4.2, 0.16), 0); set_expr(A, 'deadpan')
    for i, K in enumerate(kids): place(K, (12.6 + i * 1.6 + (i > 0) * 2.4, 4.4, 0.16), 0); set_expr(K, 'happy'); idle(K, n, phase=i)
    hp = head_pos(A)
    cam(1, (15.05, 1.3, 5.2), hp, 70); cam(f - 1, (15.05, 1.2, 5.2), hp, 70)
    cam(f, (15.0, -7.0, 3.0), (15, 4.2, 2.2), 30); cam(n, (15.0, -6.4, 3.0), (15, 4.2, 2.2), 30); cd.dof.aperture_fstop = 5
def S19(s, n):
    o = Vector((200, 0, 0))
    O = CAST['ollie']; place(O, o + Vector((-2.0, -1.4, 0)), 60); set_expr(O, 'fake')
    Mo = CAST['mom']; place(Mo, o + Vector((2.0, -0.8, 0)), -60); set_expr(Mo, 'happy'); idle(Mo, n)
    pose(O, 1, armR=(0, 0, 0)); pose(O, W(s, -1), armR=(-95, 0, -10))
    pose(Mo, 1, armR=(-50, 0, 0), armL=(-50, 0, 0))
    cam2(n, o + Vector((0.3, -9.0, 4.6)), o + Vector((0, -1, 3.4)), o + Vector((0.2, -7.8, 4.5)), o + Vector((0, -1, 3.4)), 28, 30, fstop=4)

def S20(s, n):
    o = Vector((200, 0, 0))
    O = CAST['ollie']; place(O, o + Vector((0.3, -2.3, 0)), 180); set_expr(O, 'surprised')
    pose(O, 1, armR=(-60, 0, 0)); pose(O, 10, armR=(-125, 0, -15)); pose(O, 18, armR=(-60, 0, 0))
    set_expr(O, 'happy', W(s, 1))
    hp = head_pos(O)
    cam2(n, front(O, 3.6, 0.3, 0.6), hp, front(O, 3.1, 0.25, 0.55), hp, 40, 44, fstop=2.2)

def S21(s, n):
    f = W(s, 6) if len(s['words']) > 6 else n // 2
    set_statue('intact')
    S = CAST['statue']
    # smash at f: statue topples, head & arm fly
    key(S['root'], f - 1, loc=(0, -14, 1.5), rot=(0, 0, 180)); key(S['root'], f + 8, loc=(0.8, -12.6, 1.5), rot=(70, 15, 200))
    key(S['neck'], f - 1, rot=(0, 0, 0)); key(S['neck'], f + 10, rot=(60, 30, 0))
    sparkle(Vector((0, -12.5, 6.0)), f, 1.6, '#FFE38A')
    for i, c in enumerate(PROPS['confetti'][:24]):  # golden debris
        a = i / 24 * 2 * math.pi
        c.data.materials[0] = M('#F2B826', 0.25, 1.0)
        key(c, f - 1, loc=(0, -14.2, 5.0)); key(c, f + 14, loc=(4 * math.cos(a), -14.2 + 4 * math.sin(a), 0.2), rot=(rnd.uniform(0, 360), rnd.uniform(0, 360), 0))
    cam2(n, (5.5, -2.0, 4.0), (0, -14, 4.5), (4.8, -3.5, 3.6), (0, -14, 4.2), 30, 32, fstop=5)
def S22(s, n):
    A = CAST['mayor']; place(A, (0, -17.5, 0.1), 180); set_expr(A, 'shout')
    pose(A, 1, armR=(-150, 0, -30), armL=(-150, 0, 30))
    for f in range(1, n + 1, 4): pose(A, f, armR=(-150 + 20 * ((f // 4) % 2), 0, -30))
    hp = head_pos(A)
    for f in range(1, n + 1, 2): cam(f, (0.1 * (-1) ** f, -11.0, 4.6 + 0.08 * (-1) ** (f // 2)), hp, 34)
    cd.dof.aperture_fstop = 2.5
def S23(s, n):
    fl = crowd(7, (0, -6.5, 0.16), spacing=2.4, rows=1, exprs='fake', rz=0)
    for i, A in enumerate(fl):
        talk(A, W(s, 2), n, 'talk', 'fake', 5)
        for f in range(1, n + 1, 5): key(A['neck'], f, rot=(0, 0, 22 * math.sin(f / 2.5 + i)))
        pose(A, 6, armR=(0, -40, 0), armL=(0, 40, 0))
    cam2(n, (0, -17, 4.0), (0, -6.5, 3.5), (0, -14.5, 4.0), (0, -6.5, 3.6), 26, 30, fstop=4)
def S24(s, n):
    fl = crowd(7, (0, -6.5, 0.16), spacing=2.2, rows=1, exprs='fake', rz=0)
    for i, A in enumerate(fl): idle(A, n, phase=i)
    f = W(s, -4)
    for A in fl: pose(A, f, armR=(0, 0, 0), armL=(0, 0, 0)); pose(A, f + 8, armR=(-40, -60, 0), armL=(-40, 60, 0)); set_expr(A, 'side', f)
    cam2(n, (-7.5, -9.6, 5.3), (-6.6, -6.5, 5.3), (6.6, -9.6, 5.3), (7.5, -6.5, 5.3), 40, 40, fstop=2.5)
def S25(s, n):
    O = CAST['ollie']; place(O, (0, -10, 0.1), 0); set_expr(O, 'surprised'); idle(O, n, amp=0.02)
    fl = []
    for i, (x, y) in enumerate(((-6, -16), (-3, -18), (0, -19), (3, -18), (6, -16), (-8, -12), (8, -12))):
        F = FOLK[i]; place(F, (x, y, 0.1), 0); set_expr(F, 'side'); fl.append(F)
        ang = face_rz((x, y), (0, -10))
        key(F['root'], 1, rot=(0, 0, ang + 100)); key(F['root'], 6 + i, rot=(0, 0, ang + 100)); key(F['root'], 9 + i, rot=(0, 0, ang))
    set_expr(O, 'worried', W(s, 6))
    hp = head_pos(O)
    cam(1, (0, -24, 7.0), (0, -12, 3.0), 26); cam(W(s, 6) - 1, (0, -22, 6.4), (0, -11, 3.4), 26)
    cam(W(s, 6), (0, -16.2, 4.6), hp, 50); cam(n, (0, -15.4, 4.6), hp, 55); cd.dof.aperture_fstop = 2.2
def S26(s, n):
    O = CAST['ollie']; place(O, (0, -10, 0.1), 0); set_expr(O, 'worried')
    P = CAST['pip']; place(P, (2.3, -8.6, 0.1), 15); set_expr(P, 'worried')
    for o in P['extras']['glue']: o.hide_render = False
    pose(P, 1, armR=(-50, 0, 10), armL=(-50, 0, -10))
    for f in range(1, n + 1, 2): key(P['body'], f, loc=(0.035 * (-1) ** f, 0, 0))
    cam(1, (-1.5, -15.5, 3.6), (0, -10, 3.8), 34); cam(int(n * 0.45), (2.4, -14.5, 2.8), (1.4, -9, 2.6), 34)
    cam(n, (3.6, -12.6, 2.0), (2.3, -8.6, 2.4), 45); cd.dof.aperture_fstop = 2.4
def S27(s, n):
    O = CAST['ollie']; place(O, (0, -10, 0.1), 0); set_expr(O, 'determined')
    key(O['root'], 1, loc=(0, -10, 0.1), rot=(0, 0, 0)); key(O['root'], 14, loc=(0, -11.2, 0.1), rot=(0, 0, 0))
    f = W(s, -3); pose(O, f - 2, armR=(0, 0, 0)); pose(O, f + 4, armR=(-170, 0, -5))
    talk(O, f, n, 'talk', 'determined', 4)
    hp = Vector((0, -11.3, 5.0))
    cam2(n, (1.2, -17.5, 3.0), hp, (0.8, -16.0, 3.2), hp, 34, 40, fstop=2.5)
def S28(s, n):
    O = CAST['ollie']; place(O, (0, -11.2, 0.1), 0); set_expr(O, 'surprised')
    pose(O, 1, armR=(-170, 0, -5))
    nose_change(O, 6, 'skin', 'blue')
    set_expr(O, 'shocked', 9)
    hp = head_pos(O)
    sparkle(front(O, 0.6, -0.45, 0.3), 6, 0.7, '#9FD0FF')
    cam(1, front(O, 3.4), hp, 50); cam(5, front(O, 3.3), hp, 50)
    cam(8, front(O, 2.2), hp, 62); cam(n, front(O, 2.1), hp, 62); cd.dof.aperture_fstop = 1.8
def S29(s, n):
    O = CAST['ollie']; place(O, (0, -11.2, 0.1), 0); set_expr(O, 'worried'); set_nose(O, 'blue')
    for i, (x, y) in enumerate(((-6, -16), (-3, -18), (0, -19), (3, -18), (6, -16), (-8, -12), (8, -12))):
        F = FOLK[i]; ang = face_rz((x, y), (0, -11.2)); place(F, (x, y, 0.1), ang); set_expr(F, 'surprised')
    cam2(n, (-14, -2, 14), (0, -14, 1.5), (-13, -3, 13.4), (0, -14, 1.5), 28, 28, fstop=8)
def S30(s, n):
    O = CAST['ollie']; place(O, (0, -11.2, 0.1), 0); set_expr(O, 'surprised'); set_nose(O, 'blue')
    set_expr(O, 'happy', W(s, 3))
    for i, (x, y) in enumerate(((-6, -16), (-3, -18), (0, -19), (3, -18), (6, -16), (-8, -12), (8, -12))):
        F = FOLK[i]; ang = face_rz((x, y), (0, -11.2)); place(F, (x, y, 0.1), ang)
        set_expr(F, 'surprised'); set_expr(F, 'happy', 6)
        for f in range(6, n + 1, 6):
            up = ((f // 6) + i) % 2 == 0
            pose(F, f, armR=(0, -160 if up else -130, 0), armL=(0, 160 if up else 130, 0), body=(0, 0, 0.5 if up else 0))
    for i, c in enumerate(PROPS['confetti']):
        x, y = rnd.uniform(-9, 9), rnd.uniform(-20, -6); f0 = rnd.randint(1, 20)
        key(c, f0, loc=(x, y, 14), rot=(0, 0, 0)); key(c, n, loc=(x + rnd.uniform(-1, 1), y, 14 - (n - f0) * 0.18), rot=(rnd.uniform(200, 700), rnd.uniform(200, 700), 0))
    cam2(n, (0, -1.6, 3.4), (0, -14, 4.0), (0, -3.4, 3.8), (0, -14, 4.2), 24, 26, fstop=5)
def S31(s, n):
    O = CAST['ollie']; place(O, (0, -11.2, 0.1), 0); set_expr(O, 'surprised'); set_nose(O, 'blue')
    Mx = CAST['mayor']; key(Mx['root'], 1, loc=(0, -14.5, 0.1), rot=(0, 0, 180)); key(Mx['root'], 16, loc=(0, -12.9, 0.1), rot=(0, 0, 180))
    pose(Mx, 1, armR=(-20, 0, 0), armL=(-20, 0, 0)); pose(Mx, 16, armR=(-90, 0, 35), armL=(-90, 0, -35))
    set_expr(Mx, 'happy'); talk(Mx, W(s, -3), n, 'talk', 'fake', 4)
    set_expr(O, 'deadpan', 20)
    cam2(n, (7.5, -9.0, 4.4), (0, -12, 4.0), (6.4, -9.6, 4.4), (0, -12, 4.2), 32, 36, fstop=3)
def S32(s, n):
    O = CAST['ollie']; place(O, (0, -11.2, 0.1), 0); set_expr(O, 'deadpan'); set_nose(O, 'blue')
    Mx = CAST['mayor']; place(Mx, (0, -12.9, 0.1), 180); pose(Mx, 1, armR=(-90, 0, 35), armL=(-90, 0, -35)); set_expr(Mx, 'fake')
    nose_change(Mx, 4, 'blue', 'bluest')
    hp = head_pos(Mx)
    sparkle(front(Mx, 0.5, -0.4, 0.2), 4, 0.5, '#B8E0FF')
    cam2(n, front(Mx, 1.2, 3.6, 0.5), hp, front(Mx, 1.0, 3.0, 0.45), hp, 50, 56, fstop=1.8)
def S33(s, n):
    O = CAST['ollie']; place(O, (14.2, 6.6, 0.3), 0); set_expr(O, 'sad'); set_nose(O, 'blue')
    P = CAST['pip']; place(P, (16.0, 6.6, 0.3), 0); set_expr(P, 'whisper')
    for A in (O, P): pose(A, 1, legR=(-90, 0, 0), legL=(-90, 0, 0), body=(0, 0, -1.55), armR=(-40, 0, 0), armL=(-40, 0, 0))
    pose(P, 8, neck=(0, -8, -25)); talk(P, W(s, 3), n, 'whisper', 'sad', 5)
    set_expr(O, 'side', W(s, -4))
    cam2(n, (15.1, -3.4, 2.6), (15.1, 6.6, 2.6), (15.1, -1.6, 2.6), (15.1, 6.6, 2.7), 34, 38, fstop=2.4)
def S34(s, n):
    O = CAST['ollie']; place(O, (14.2, 6.6, 0.3), 0); set_expr(O, 'sideworried'); set_nose(O, 'blue')
    pose(O, 1, legR=(-90, 0, 0), legL=(-90, 0, 0), body=(0, 0, -1.55), armR=(-40, 0, 0), armL=(-120, 0, 10))
    hp = head_pos(O)
    cam2(n, hp + Vector((0.3, -3.4, 0.2)), hp, hp + Vector((0.2, -2.6, 0.2)), hp, 50, 55, fstop=1.8)
def S35(s, n):
    B = CAST['baby']; place(B, (6, 4.6, 0.16), 0); set_expr(B, 'smug')
    pose(B, 1, legR=(-90, 0, 0), legL=(-90, 0, 0), body=(0, 0, -0.9), armR=(-20, 0, -15), armL=(-20, 0, 15))
    hp = head_pos(B)
    cam(1, hp + Vector((-4, -6, 1.0)), hp + Vector((-3, 0, 0)), 30); cam(6, hp + Vector((-0.4, -3.4, 0.4)), hp, 34); cam(n, hp + Vector((-0.3, -3.0, 0.35)), hp, 36)
    cd.dof.aperture_fstop = 2.2
def S36(s, n):
    B = CAST['baby']; place(B, (6, 4.6, 0.16), 0); set_expr(B, 'sidesmug')
    pose(B, 1, legR=(-90, 0, 0), legL=(-90, 0, 0), body=(0, 0, -0.9), armR=(-65, 0, -25), armL=(-20, 0, 15))
    for o in B['extras']['hammer'].children: o.hide_render = False
    for o in B['extras']['crumbs']: o.hide_render = False
    f = W(s, -2)
    nose_change(B, f, 'blue', 'bluest')
    hp = head_pos(B)
    sparkle(hp + Vector((0.3, -0.4, 0.15)), f, 0.4, '#B8E0FF')
    cam2(n, hp + Vector((1.2, -4.6, 0.3)), hp + Vector((0.5, 0, -0.4)), hp + Vector((1.0, -3.9, 0.3)), hp + Vector((0.45, 0, -0.35)), 32, 36, fstop=2.4)

NIGHT = {33, 34}
SHOTS = {i: globals()[f'S{i}'] for i in range(1, 37)}

# ------------------------------------------------------------------ build & render
exec(open(os.path.join(ROOT, 'v2_world.py')).read())
build_town(); build_kitchen(); make_props()
r = scene.render; r.engine = 'BLENDER_EEVEE'; r.resolution_x, r.resolution_y = 720, 1280; r.resolution_percentage = 100
r.fps = FPS; r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 92; r.use_motion_blur = False
scene.eevee.taa_render_samples = 12
try: scene.eevee.use_raytracing = False
except Exception: pass
scene.view_settings.view_transform = 'Standard'
try: scene.view_settings.look = 'Medium High Contrast'
except Exception: pass

render_v2(int(os.environ.get('BN_SAMPLES', '24')))
def parse(sel):
    if sel == 'all': return list(range(1, 37))
    out = []
    for p in sel.split(','):
        if '-' in p: a, b = p.split('-'); out += list(range(int(a), int(b) + 1))
        else: out.append(int(p))
    return out

for sid in parse(SEL):
    s = TL[sid - 1]; n = max(2, int(round((s['end'] - s['start']) * FPS)))
    outdir = os.path.join(ROOT, 'shots2', f'{sid:02d}')
    if not TEST and not FORCE and os.path.isdir(outdir) and len([x for x in os.listdir(outdir) if x.endswith('.jpg')]) >= n:
        print('skip', sid); continue
    os.makedirs(outdir, exist_ok=True)
    reset_all(); set_statue('intact' if sid <= 21 else 'smashed'); set_time('night' if sid in NIGHT else 'day')
    SHOTS[sid](s, n)
    scene.frame_start, scene.frame_end = 1, n
    if TEST:
        for f in sorted({1, max(1, n // 2), n}):
            scene.frame_set(f); r.filepath = os.path.join(ROOT, 'test2', f'{sid:02d}_{f:03d}.jpg')
            bpy.ops.render.render(write_still=True)
    else:
        r.filepath = os.path.join(outdir, '')
        bpy.ops.render.render(animation=True)
    print('done shot', sid, n)
