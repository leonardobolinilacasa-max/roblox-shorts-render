# v2 world: detailed low-poly town, procedural materials, sky, lighting, grass, crowd, render look.
# exec()'d in town2.py right before build_town() (overrides world functions).
from mathutils import noise as mnoise

# ------------------------------------------------------------------ procedural materials
def _new(key):
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; return m, nt, nt.nodes['Principled BSDF']
def _coord(nt):
    tc = nt.nodes.new('ShaderNodeTexCoord'); return tc.outputs['Object']
def _bump(nt, b, h, strength):
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = strength
    nt.links.new(h, bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal']); return bp
def _ramp(nt, fac, c0, c1, p0=0.0, p1=1.0):
    r = nt.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements
    e[0].position, e[1].position = p0, p1; e[0].color = (*lin(c0), 1); e[1].color = (*lin(c1), 1)
    nt.links.new(fac, r.inputs['Fac']); return r.outputs['Color']

def Msiding(hexc, spacing=0.32):
    key = f'siding_{hexc}'
    if key in _mats: return _mats[key]
    m, nt, b = _new(key); co = _coord(nt)
    w = nt.nodes.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.bands_direction = 'Z'; w.wave_profile = 'SAW'
    w.inputs['Scale'].default_value = 6.283 / (20.0 * spacing)
    w.inputs['Distortion'].default_value = 0; w.inputs['Detail'].default_value = 0
    nt.links.new(co, w.inputs['Vector'])
    col = _ramp(nt, w.outputs['Fac'], dk(hexc, 0.78), hexc, 0.0, 0.35)
    nt.links.new(col, b.inputs['Base Color']); _bump(nt, b, w.outputs['Fac'], 0.35)
    b.inputs['Roughness'].default_value = 0.7
    _mats[key] = m; return m

def Mbrick(hexc, mortar='#CFC6BC', scale=2.2):
    key = f'brick_{hexc}'
    if key in _mats: return _mats[key]
    m, nt, b = _new(key); co = _coord(nt)
    mp = nt.nodes.new('ShaderNodeMapping'); nt.links.new(co, mp.inputs['Vector'])
    mp.inputs['Rotation'].default_value = (R(90), 0, 0)
    br = nt.nodes.new('ShaderNodeTexBrick'); nt.links.new(mp.outputs['Vector'], br.inputs['Vector'])
    br.inputs['Color1'].default_value = (*lin(hexc), 1); br.inputs['Color2'].default_value = (*lin(dk(hexc, 0.82)), 1)
    br.inputs['Mortar'].default_value = (*lin(mortar), 1); br.inputs['Scale'].default_value = scale
    br.inputs['Mortar Size'].default_value = 0.025; br.inputs['Brick Width'].default_value = 0.5; br.inputs['Row Height'].default_value = 0.2
    nt.links.new(br.outputs['Color'], b.inputs['Base Color']); _bump(nt, b, br.outputs['Fac'], -0.3)
    b.inputs['Roughness'].default_value = 0.85
    # also map on X-facing walls: use object coords xz + yz blend via box projection is costly; rotation trick is fine for front faces
    _mats[key] = m; return m

def Mslabs(hexc='#C9C6C0', size=1.6, name='slabs'):
    key = f'{name}_{hexc}_{size}'
    if key in _mats: return _mats[key]
    m, nt, b = _new(key); co = _coord(nt)
    br = nt.nodes.new('ShaderNodeTexBrick'); nt.links.new(co, br.inputs['Vector'])
    br.offset = 0.0
    br.inputs['Color1'].default_value = (*lin(hexc), 1); br.inputs['Color2'].default_value = (*lin(dk(hexc, 0.93)), 1)
    br.inputs['Mortar'].default_value = (*lin(dk(hexc, 0.72)), 1); br.inputs['Scale'].default_value = 1.0 / size
    br.inputs['Mortar Size'].default_value = 0.012; br.inputs['Brick Width'].default_value = 1.0; br.inputs['Row Height'].default_value = 1.0
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3; nt.links.new(co, nz.inputs['Vector'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[0].default_value = 0.15
    nt.links.new(br.outputs['Color'], mx.inputs[6]); nt.links.new(nz.outputs['Color'], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs['Base Color']); _bump(nt, b, br.outputs['Fac'], -0.25)
    b.inputs['Roughness'].default_value = 0.8
    _mats[key] = m; return m

def Masphalt():
    key = 'asphalt'
    if key in _mats: return _mats[key]
    m, nt, b = _new(key); co = _coord(nt)
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 40; nz.inputs['Detail'].default_value = 8; nt.links.new(co, nz.inputs['Vector'])
    nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 0.6; nt.links.new(co, nz2.inputs['Vector'])
    c = _ramp(nt, nz2.outputs['Fac'], '#2C2F36', '#43464E', 0.3, 0.7)
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[0].default_value = 0.12
    nt.links.new(c, mx.inputs[6]); nt.links.new(nz.outputs['Color'], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    r = _ramp(nt, nz2.outputs['Fac'], '#B0B0B0', '#E0E0E0'); nt.links.new(r, b.inputs['Roughness'])
    _bump(nt, b, nz.outputs['Fac'], 0.25)
    _mats[key] = m; return m

def Mgrass(c0='#3E8E2E', c1='#6CC24A', name='grass'):
    if name in _mats: return _mats[name]
    m, nt, b = _new(name); co = _coord(nt)
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.35; nz.inputs['Detail'].default_value = 4; nt.links.new(co, nz.inputs['Vector'])
    nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 25; nz2.inputs['Detail'].default_value = 3; nt.links.new(co, nz2.inputs['Vector'])
    c = _ramp(nt, nz.outputs['Fac'], c0, c1, 0.3, 0.75)
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 0.35
    nt.links.new(c, mx.inputs[6]); nt.links.new(nz2.outputs['Color'], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    _bump(nt, b, nz2.outputs['Fac'], 0.5); b.inputs['Roughness'].default_value = 0.9
    _mats[name] = m; return m

def Mroof(hexc):
    key = f'roof_{hexc}'
    if key in _mats: return _mats[key]
    m, nt, b = _new(key); co = _coord(nt)
    w = nt.nodes.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.bands_direction = 'Z'; w.wave_profile = 'SAW'
    w.inputs['Scale'].default_value = 2.6; nt.links.new(co, w.inputs['Vector'])
    br = nt.nodes.new('ShaderNodeTexBrick'); br.inputs['Scale'].default_value = 1.8; br.inputs['Mortar Size'].default_value = 0.02
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (R(90), 0, 0); nt.links.new(co, mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], br.inputs['Vector'])
    br.inputs['Color1'].default_value = (*lin(hexc), 1); br.inputs['Color2'].default_value = (*lin(dk(hexc, 0.85)), 1); br.inputs['Mortar'].default_value = (*lin(dk(hexc, 0.55)), 1)
    nt.links.new(br.outputs['Color'], b.inputs['Base Color']); _bump(nt, b, br.outputs['Fac'], -0.4)
    b.inputs['Roughness'].default_value = 0.8
    _mats[key] = m; return m

def Mwood(hexc='#B07A45', plank=0.25, name='wood'):
    key = f'{name}_{hexc}'
    if key in _mats: return _mats[key]
    m, nt, b = _new(key); co = _coord(nt)
    br = nt.nodes.new('ShaderNodeTexBrick'); nt.links.new(co, br.inputs['Vector'])
    br.inputs['Color1'].default_value = (*lin(hexc), 1); br.inputs['Color2'].default_value = (*lin(dk(hexc, 0.85)), 1)
    br.inputs['Mortar'].default_value = (*lin(dk(hexc, 0.5)), 1); br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = 0.006; br.inputs['Brick Width'].default_value = 1.8; br.inputs['Row Height'].default_value = plank
    nt.links.new(br.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.35
    _mats[key] = m; return m

# windows: lit at night with per-window variation
WIN_ON = M('#FFD9A0', 0.1, name='win_on'); WIN_DIM = M('#FFC27A', 0.1, name='win_dim'); WIN_OFF = M('#22324A', 0.05, name='win_off')
WIN = WIN_ON
WINDOW_MATS = [WIN_ON, WIN_ON, WIN_DIM, WIN_OFF]
FRAME_W = M('#F7F5F0', 0.5)
def window(x, y, zc, w=1.2, h=1.4, frame=FRAME_W, mat=None, mull=True, sill=True, shutter=None, axis='y'):
    """window on a wall facing -Y (axis='y') at plane y; or facing -X/+X with axis='x' (plane x)"""
    mat = mat or rnd.choice(WINDOW_MATS)
    t = 0.09
    def B(name, sx, sz, dx, dz, depth, off, m):
        if axis == 'y': return box(name, (sx, depth, sz), (x + dx, y - off, zc + dz), m)
        return box(name, (depth, sx, sz), (x - off, y + dx, zc + dz), m)
    B('glass', w, h, 0, 0, 0.04, 0.0, mat)
    B('fT', w + 2 * t, t, 0, h / 2 + t / 2, 0.14, 0.05, frame); B('fB', w + 2 * t, t, 0, -h / 2 - t / 2, 0.14, 0.05, frame)
    B('fL', t, h, -w / 2 - t / 2, 0, 0.14, 0.05, frame); B('fR', t, h, w / 2 + t / 2, 0, 0.14, 0.05, frame)
    if mull:
        B('mV', 0.05, h, 0, 0, 0.08, 0.04, frame); B('mH', w, 0.05, 0, 0, 0.08, 0.04, frame)
    if sill: B('sill', w + 0.4, 0.1, 0, -h / 2 - 0.13, 0.28, 0.12, frame)
    if shutter:
        for s in (-1, 1): B('shut', 0.45, h + 0.1, s * (w / 2 + 0.36), 0, 0.06, 0.06, shutter)

# ------------------------------------------------------------------ buildings
def house(x, y, w, d, h, wall, roof, door='#B23A48', porch=False, floors=2):
    wm = Msiding(wall); trimm = M('#FAFAF7', 0.5)
    box('found', (w + 0.2, d + 0.2, 0.5), (x, y, 0.25), Mslabs('#9C978F', 0.6, 'found'))
    box('wall', (w, d, h), (x, y, 0.5 + h / 2), wm)
    for sx in (-1, 1):
        box('corner', (0.22, 0.22, h), (x + sx * w / 2, y - d / 2, 0.5 + h / 2), trimm)
        box('cornerB', (0.22, 0.22, h), (x + sx * w / 2, y + d / 2, 0.5 + h / 2), trimm)
    box('fascia', (w + 0.5, d + 0.5, 0.25), (x, y, 0.5 + h + 0.12), trimm)
    r = prism('roof', w + 1.0, d + 1.3, 2.4, Mroof(roof), (x, y, 0.5 + h + 0.2))
    box('chim', (0.8, 0.8, 2.6), (x + w * 0.28, y + d * 0.15, 0.5 + h + 1.6), Mbrick('#A0473A'))
    box('chimcap', (1.0, 1.0, 0.18), (x + w * 0.28, y + d * 0.15, 0.5 + h + 2.95), Mslabs('#8C8C8C', 0.5, 'cap'))
    fy = y - d / 2
    # door with frame, knob and little roof
    box('door', (1.15, 0.12, 2.25), (x, fy - 0.02, 0.5 + 1.12), Mwood(door, 0.5, 'door'))
    for dx in (-0.66, 0.66): box('dfr', (0.14, 0.18, 2.4), (x + dx, fy - 0.04, 0.5 + 1.2), trimm)
    box('dfrT', (1.46, 0.18, 0.16), (x, fy - 0.04, 0.5 + 2.4), trimm)
    box('knob', (0.1, 0.1, 0.1), (x + 0.4, fy - 0.12, 0.5 + 1.1), M('#E3B341', 0.25, 1.0), bevel=0.03)
    box('dwin', (0.5, 0.05, 0.6), (x, fy - 0.09, 0.5 + 1.75), WIN_DIM)
    box('canopy', (2.0, 1.0, 0.12), (x, fy - 0.5, 0.5 + 2.75), trimm)
    for i in range(3): box('step', (1.8, 0.5, 0.17), (x, fy - 0.35 - i * 0.45 + 0.0, 0.5 - 0.17 * (i + 0.5)), Mslabs('#C8C3BB', 0.5, 'step'))
    zs = [0.5 + h * 0.3] + ([0.5 + h * 0.75] if floors == 2 else [])
    shut = M(dk(roof, 0.9), 0.6)
    for zi, z in enumerate(zs):
        for dx in ((-w / 3.2, w / 3.2) if zi == 0 else (-w / 3.2, 0, w / 3.2)):
            window(x + dx, fy, z, 1.1, 1.3, shutter=shut)
    # side windows
    for sx in (-1, 1):
        window(x + sx * (w / 2), y - 0.6, zs[0], 1.0, 1.2, axis='x', mull=True, sill=False) if sx < 0 else None
    if porch:
        for dx in (-w / 2 + 0.4, w / 2 - 0.4): box('ppost', (0.2, 0.2, 3.6), (x + dx, fy - 1.6, 0.5 + 1.8), trimm)
        box('proof', (w + 0.4, 2.0, 0.15), (x, fy - 0.9, 0.5 + 3.65), trimm)
        box('pdeck', (w, 1.9, 0.12), (x, fy - 0.95, 0.44), Mwood('#9A6B43', 0.2, 'deck'))
        for i in range(int(w / 0.35)):
            xx = x - w / 2 + 0.4 + i * 0.35
            if abs(xx - x) > 1.0: box('bal', (0.08, 0.08, 0.8), (xx, fy - 1.75, 0.9), trimm)
    # mailbox + path
    mx = x + w / 2 + (0.4 if porch else -0.6)
    mb = box('mailpost', (0.12, 0.12, 1.1), (mx, fy - 2.3, 0.55), Mwood('#6D4C2F', 0.3, 'post'))
    box('mailbox', (0.35, 0.6, 0.35), (mx, fy - 2.3, 1.2), M('#3B5BA8', 0.35), bevel=0.08)
    box('path', (1.4, 2.6, 0.05), (x, fy - 2.0, 0.17), Mslabs('#D9D4CA', 0.7, 'path'))

def shop(x, y, w, d, h, wall, sign, sign_col, awn, brick=True):
    h = max(h, 7.4)
    wm = Mbrick(wall) if brick else Msiding(wall)
    trimm = M('#EDE7DC', 0.6); dark = M('#2B2F38', 0.4)
    fy = y - d / 2
    box('swall', (w, d, h), (x, y, h / 2), wm)
    box('cornice', (w + 0.4, d + 0.4, 0.45), (x, y, h + 0.1), trimm)
    box('cornice2', (w + 0.25, d + 0.25, 0.18), (x, y, h - 0.4), trimm)
    box('band', (w + 0.1, 0.2, 0.35), (x, fy - 0.05, 3.9), trimm)
    # storefront
    box('sfront', (w - 0.6, 0.15, 3.2), (x, fy - 0.03, 1.75), dark)
    for dx in (-w * 0.27, w * 0.27):
        box('sglass', (w * 0.34, 0.08, 2.2), (x + dx, fy - 0.1, 1.85), M('#9FC7E0', 0.05, name='shopglass'))
        box('sglassL', (w * 0.34, 0.06, 0.02), (x + dx, fy - 0.15, 2.0), M('#FFFFFF', 0.1, emit=0.0))
        box('sbase', (w * 0.36, 0.2, 0.55), (x + dx, fy - 0.1, 0.45), dark)
    box('sdoor', (1.3, 0.1, 2.5), (x, fy - 0.12, 1.3), M('#9FC7E0', 0.05, name='shopglass'))
    box('sdoorf', (1.5, 0.14, 0.14), (x, fy - 0.14, 2.6), dark)
    box('signb', (w * 0.7, 0.25, 0.95), (x, fy - 0.2, 3.35), M(sign_col, 0.45))
    t = text(sign, 0.62, M('#FFFFFF', 0.4, emit=0.0, name='signtxt'), (x, fy - 0.36, 3.35))
    # awning (striped, sloped)
    n = int(w / 0.7)
    for i in range(n):
        a = box('awn', (w / n + 0.01, 1.7, 0.07), (0, 0, 0), M(awn if i % 2 == 0 else '#FFFFFF', 0.7))
        a.location = (x - w / 2 + w / n * (i + 0.5), fy - 0.8, 3.05); a.rotation_euler = (R(-20), 0, 0)
        v = box('valance', (w / n + 0.01, 0.05, 0.28), (0, 0, 0), M(awn if i % 2 == 0 else '#FFFFFF', 0.7))
        v.location = (x - w / 2 + w / n * (i + 0.5), fy - 1.6, 2.6)
    # upper floor windows with lintels
    for dx in (-w / 3, 0, w / 3):
        window(x + dx, fy, 5.6, 1.1, 1.6, frame=trimm, mull=True)
        box('lintel', (1.6, 0.18, 0.22), (x + dx, fy - 0.07, 6.6), trimm)
    # rooftop AC unit
    box('ac', (1.4, 1.0, 0.8), (x + w * 0.25, y + 1, h + 0.7), M('#BFC3C8', 0.4), bevel=0.05)

def tree_mesh(seed, s=1.0, c0='#3F8F3A'):
    r = random.Random(seed)
    parts = []
    tr = prim('cylinder', M('#6B4A2E', 0.85), (0, 0, 1.2 * s), (0.22 * s, 0.22 * s, 1.2 * s), vertices=8)
    parts.append(tr)
    for k in range(r.randint(4, 6)):
        rr = r.uniform(0.9, 1.4) * s
        p = prim('ico_sphere', Mgrass(c0, dk(c0, 1.35) if False else '#7BC651', name=f'leaf_{c0}'),
                 (r.uniform(-0.8, 0.8) * s, r.uniform(-0.8, 0.8) * s, (2.8 + r.uniform(0, 1.3)) * s), (rr, rr, rr * 0.9), subdivisions=2)
        bm = bmesh.new(); bm.from_mesh(p.data)
        for v in bm.verts:
            n = mnoise.noise(v.co * 2.2 + Vector((seed, k, 0)))
            v.co += v.normal * n * 0.18
        bm.to_mesh(p.data); bm.free()
        for pg in p.data.polygons: pg.use_smooth = True
        parts.append(p)
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts: p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.join()
    t = bpy.context.active_object; t.name = f'treeT{seed}'
    return t

TREE_T = []
def tree(x, y, s=1.0):
    if not TREE_T:
        for i, c in enumerate(('#3F8F3A', '#4C9A30', '#2F7D3B')): TREE_T.append(tree_mesh(100 + i, 1.0, c)); TREE_T[-1].location = STORE
    t = TREE_T[rnd.randrange(3)].copy(); scene.collection.objects.link(t)
    t.location = (x, y, 0); t.scale = (s,) * 3; t.rotation_euler = (0, 0, rnd.uniform(0, 6.28)); return t

def bush(x, y, s=1.0, col='#3E8A35'):
    for k in range(3):
        p = prim('ico_sphere', Mgrass(col, '#6DB548', name=f'bush_{col}'), (x + rnd.uniform(-0.4, 0.4) * s, y + rnd.uniform(-0.3, 0.3) * s, 0.45 * s),
                 (0.6 * s, 0.6 * s, 0.5 * s), subdivisions=2, smooth=True)

def flowers(x0, x1, y, cols=('#FF5A7A', '#FFD23F', '#FFFFFF', '#B07CFF')):
    x = x0
    while x < x1:
        c = rnd.choice(cols)
        prim('ico_sphere', M(c, 0.5), (x, y + rnd.uniform(-0.15, 0.15), 0.35 + rnd.uniform(0, 0.15)), (0.12, 0.12, 0.1), subdivisions=1)
        box('stem', (0.03, 0.03, 0.35), (x, y, 0.18), M('#3E8A35', 0.7))
        x += rnd.uniform(0.18, 0.32)

def palm(x, y, s=1.0): tree(x, y, s)

def lamp(x, y, arm=1.0):
    pm = M('#2D3038', 0.35, 0.6)
    box('lbase', (0.4, 0.4, 0.5), (x, y, 0.25), pm, bevel=0.05)
    box('lpost', (0.16, 0.16, 6.6), (x, y, 3.3), pm)
    box('larm', (0.1, abs(arm), 0.1), (x, y + arm / 2, 6.55), pm)
    lm = M('#FFF1CF', 0.3, emit=0.0, name=f'lamp{len(LAMPS)}')
    box('lhead', (0.55, 0.7, 0.25), (x, y + arm, 6.45), pm, bevel=0.05)
    box('lglass', (0.42, 0.55, 0.06), (x, y + arm, 6.31), lm)
    ld = bpy.data.lights.new('lamp', 'SPOT'); ld.energy = 0; ld.color = lin('#FFC77A'); ld.spot_size = R(110); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.2
    lo = link(bpy.data.objects.new('lamp', ld), None, (x, y + arm, 6.2)); LAMPS.append((lm, ld))

def stop_sign(x, y, rz=0):
    pm = M('#9AA0A6', 0.3, 0.8)
    box('spost', (0.08, 0.08, 2.6), (x, y, 1.3), pm)
    e = empty('stop', None, (x, y, 2.7)); e.rotation_euler = (0, 0, R(rz))
    pts = [(0.42 * math.cos(math.pi / 8 + i * math.pi / 4), 0.42 * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]
    poly('oct', [(a * 1.12, b * 1.12) for a, b in pts], M('#FFFFFF', 0.4), e, -0.05)
    poly('oct2', pts, M('#D32F2F', 0.35), e, -0.06)
    text('STOP', 0.22, M('#FFFFFF', 0.4), (0, -0.07, 0), parent=e, extrude=0.0)

def hydrant(x, y):
    r = M('#D7261E', 0.35)
    prim('cylinder', r, (x, y, 0.45), (0.17, 0.17, 0.45), vertices=12)
    prim('uv_sphere', r, (x, y, 0.92), (0.19, 0.19, 0.15), segments=12, ring_count=6)
    box('noz', (0.5, 0.12, 0.12), (x, y, 0.65), r, bevel=0.03)

def trash(x, y):
    g = M('#3D6B4F', 0.4, 0.3)
    prim('cylinder', g, (x, y, 0.5), (0.32, 0.32, 0.5), vertices=14)
    prim('cylinder', M('#2F5440', 0.4, 0.3), (x, y, 1.03), (0.35, 0.35, 0.04), vertices=14)

def bench(x, y, rz=0):
    e = empty('bench', None, (x, y, 0)); e.rotation_euler = (0, 0, R(rz))
    wd = Mwood('#9B6A3E', 0.12, 'bench'); mt = M('#2D3038', 0.4, 0.6)
    for i in range(3): box('bs', (2.2, 0.16, 0.06), (0, -0.15 + i * 0.18, 0.62), wd, e)
    for i in range(2): box('bb', (2.2, 0.06, 0.14), (0, 0.3, 0.85 + i * 0.2), wd, e)
    for dx in (-0.95, 0.95): box('bl', (0.08, 0.6, 0.62), (dx, 0.05, 0.31), mt, e)

def car(x, y, rz, col):
    e = empty('car', None, (x, y, 0)); e.rotation_euler = (0, 0, R(rz))
    body = Mc(col, 0.25, 0.02, name=f'car_{col}'); b = bsdf(body); b.inputs['Coat Weight'].default_value = 1.0 if 'Coat Weight' in b.inputs else 0
    box('cbody', (4.2, 1.9, 0.8), (0, 0, 0.75), body, e, bevel=0.18)
    box('ccab', (2.3, 1.7, 0.75), (-0.25, 0, 1.45), body, e, bevel=0.15)
    gl = M('#1E2A38', 0.05)
    box('cwf', (0.05, 1.5, 0.55), (0.92, 0, 1.45), gl, e); box('cwb', (0.05, 1.5, 0.55), (-1.42, 0, 1.45), gl, e)
    for s in (-1, 1): box('cws', (2.0, 0.05, 0.5), (-0.25, s * 0.86, 1.47), gl, e)
    for dx in (-1.35, 1.35):
        for s in (-1, 1):
            w = prim('cylinder', M('#15171B', 0.6), (dx, s * 0.85, 0.38), (0.38, 0.38, 0.16), rot=(90, 0, 0), parent=e, vertices=16)
            w.location = (dx, s * 0.85, 0.38)
            h = prim('cylinder', M('#C9CDD2', 0.25, 0.9), (dx, s * 0.94, 0.38), (0.2, 0.2, 0.04), rot=(90, 0, 0), parent=e, vertices=12)
            h.location = (dx, s * 0.95, 0.38)
    for s in (-1, 1):
        box('hl', (0.06, 0.35, 0.18), (2.1, s * 0.6, 0.85), M('#FFF6D8', 0.2, emit=1.5), e)
        box('tl', (0.06, 0.35, 0.16), (-2.1, s * 0.6, 0.88), M('#D0201C', 0.3, emit=1.0), e)

def fence(x0, x1, y):
    fm = M('#FFFFFF', 0.6)
    x = x0
    while x <= x1:
        box('picket', (0.14, 0.07, 1.0), (x, y, 0.5), fm)
        prism('ptip', 0.14, 0.07, 0.12, fm, (x, y, 1.0)).rotation_euler = (0, 0, R(90))
        x += 0.32
    for z in (0.35, 0.75): box('rail', (x1 - x0, 0.06, 0.1), ((x0 + x1) / 2, y + 0.06, z), fm)

def power_line(x0, x1, y, step=16):
    pole = Mwood('#6B4A2E', 0.6, 'pole'); xs = list(range(int(x0), int(x1) + 1, step))
    for x in xs:
        box('pole', (0.28, 0.28, 8.5), (x, y, 4.25), pole)
        box('cross', (0.14, 2.2, 0.16), (x, y, 7.9), pole)
        for dy in (-0.9, 0, 0.9): box('ins', (0.1, 0.1, 0.18), (x, y + dy, 8.05), M('#E0E0E0', 0.3))
    wm = M('#111111', 0.5)
    for dy in (-0.9, 0, 0.9):
        cu = bpy.data.curves.new('wire', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.018
        sp = cu.splines.new('POLY'); pts = []
        for a, b in zip(xs[:-1], xs[1:]):
            for k in range(8):
                t = k / 8; pts.append((a + (b - a) * t, y + dy, 8.1 - 0.7 * math.sin(math.pi * t)))
        pts.append((xs[-1], y + dy, 8.1))
        sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
        ob = link(bpy.data.objects.new('wire', cu)); ob.data.materials.append(wm)

def joined(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in objs if o.type in ('MESH', 'CURVE', 'FONT')]
    for o in objs:
        if o.type != 'MESH':
            o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.convert(target='MESH'); o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join()
    j = bpy.context.active_object; j.name = name; return j

def hills():
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=90, y_segments=90, size=260)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y)
        k = max(0.0, (d - 60) / 60.0)
        v.co.z = min(1.0, k) * (10 + 16 * (mnoise.noise(Vector((v.co.x / 70, v.co.y / 70, 0.3))) * 0.5 + 0.5)) - 0.35
    me = bpy.data.meshes.new('hills'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = link(bpy.data.objects.new('hills', me)); ob.data.materials.append(Mgrass('#3B8A2E', '#79C650', 'grass'))
    # forest on hills (instanced trees)
    for i in range(420):
        a = rnd.uniform(0, 6.28); d = rnd.uniform(68, 160)
        x, y = d * math.cos(a), d * math.sin(a)
        k = min(1.0, max(0.0, (d - 60) / 60))
        z = k * (10 + 16 * (mnoise.noise(Vector((x / 70, y / 70, 0.3))) * 0.5 + 0.5)) - 0.5
        t = tree(x, y, rnd.uniform(1.2, 2.2)); t.location.z = z

def grass_patch(x0, x1, y0, y1, density=420):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    for v in bm.verts: v.co.x = x0 + (x1 - x0) * (v.co.x + 0.5); v.co.y = y0 + (y1 - y0) * (v.co.y + 0.5); v.co.z = 0.13
    me = bpy.data.meshes.new('gp'); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new('grasspatch', me)); ob.data.materials.append(Mgrass('#3E8E2E', '#6CC24A', 'grass'))
    gm = GRASS_BLADE
    ob.data.materials.append(gm)
    ps = ob.modifiers.new('grass', 'PARTICLE_SYSTEM').particle_system; st = ps.settings
    st.type = 'HAIR'; st.count = int(abs((x1 - x0) * (y1 - y0)) * density); st.hair_length = 0.16
    st.material = 2; st.render_type = 'PATH'; st.use_advanced_hair = False
    st.length_random = 0.6; st.factor_random = 0.25; st.normal_factor = 1.0
    st.root_radius = 1.0; st.tip_radius = 0.0; st.radius_scale = 0.07
    st.display_step = 2; st.render_step = 2
    st.use_advanced_hair = False; st.hair_length = 0.16
    st.use_rotations = True; st.rotation_factor_random = 0.3
    return ob

def _grass_blade():
    m, nt, b = _new('grassblade')
    hi = nt.nodes.new('ShaderNodeHairInfo')
    c = _ramp(nt, hi.outputs['Intercept'], '#24591A', '#7DCB45', 0.0, 1.0)
    nt.links.new(c, b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.6
    return m
GRASS_BLADE = _grass_blade()

def build_town():
    box('ground', (600, 600, 0.2), (0, 0, -0.1), Mgrass())
    hills()
    box('road', (220, 6, 0.06), (0, 0, 0.03), Masphalt())
    for x in range(-100, 102, 5): box('dash', (2.2, 0.16, 0.02), (x, 0, 0.07), M('#F2C230', 0.6))
    for s in (-1, 1): box('edge', (220, 0.12, 0.02), (0, s * 2.75, 0.07), M('#EDEDED', 0.6))
    # crosswalk plaza <-> shops
    for i in range(7): box('zebra', (0.55, 5.2, 0.02), (-1.6 + i * 0.55 * 1.0 + (i * 0.0), 0, 0.075), M('#F4F4F4', 0.6)) if i % 2 == 0 else None
    for y in (4, -4):
        box('walk', (220, 2.2, 0.16), (0, y, 0.08), Mslabs('#CFCBC4', 1.1, 'walk'))
        box('curb', (220, 0.18, 0.2), (0, y - (1.15 if y > 0 else -1.15), 0.1), Mslabs('#B9B5AE', 2.0, 'curb'))
    box('shopwalk', (27, 2.0, 0.16), (-5, 6.0, 0.08), Mslabs('#CFCBC4', 1.1, 'walk'))
    # plaza
    box('plaza', (28, 22, 0.12), (0, -17, 0.06), Mslabs('#D8CDBB', 1.4, 'plaza'))
    for s in (-1, 1):
        box('plazabord', (0.4, 22, 0.25), (s * 14.2, -17, 0.12), Mslabs('#B9B0A2', 1.0, 'curb'))
        for yy in (-10, -17, -24):
            box('planter', (2.0, 2.0, 0.7), (s * 11.5, yy, 0.35), Mbrick('#A0473A'))
            bush(s * 11.5, yy, 0.9, '#3E8A35'); flowers(s * 11.5 - 0.8, s * 11.5 + 0.8, yy - 0.95)
        bench(s * 9.0, -13, 90 * s); bench(s * 9.0, -21, 90 * s)
        lamp(s * 12.6, -14, arm=-1.0 * s * 0 + 0.0001); lamp(s * 12.6, -21, arm=0.0001)
    # town hall
    th = Msiding('#F3EFE6', 0.4); trim = M('#FFFFFF', 0.55)
    box('hall', (18, 9, 8), (0, -32.5, 4.0), Mbrick('#B5573F'))
    box('hall_top', (19, 10, 0.7), (0, -32.5, 8.35), trim)
    prim('uv_sphere', M('#3A7BD5', 0.3, 0.4), (0, -32.5, 8.7), (3.2, 3.2, 3.2), segments=24, ring_count=12, smooth=True)
    box('drum', (4.4, 4.4, 1.2), (0, -32.5, 9.0), trim)
    box('cap', (0.3, 0.3, 1.4), (0, -32.5, 12.3), M('#E3B341', 0.25, 1.0))
    for i in range(6):
        cx = -6.25 + i * 2.5
        prim('cylinder', trim, (cx, -27.3, 3.6), (0.42, 0.42, 3.2), vertices=16, smooth=True)
        box('cbase', (1.1, 1.1, 0.35), (cx, -27.3, 0.55), trim); box('ccap', (1.1, 1.1, 0.3), (cx, -27.3, 6.95), trim)
    box('ent', (16.5, 1.4, 0.7), (0, -27.3, 7.4), trim)
    prism('ped', 16.5, 1.6, 2.0, trim, (0, -27.4, 7.75))
    text('TOWN HALL', 0.72, M('#24305E', 0.5), (0, -28.05, 7.4), extrude=0.02)
    for k in range(4): box('steps', (13 - k * 0.6, 1.0, 0.25), (0, -25.6 - k * 0.45, 0.12 + k * 0.25), Mslabs('#E2DDD3', 0.9, 'steps'))
    for i in range(4): box('hdoor', (1.6, 0.1, 3.0), (-4.5 + i * 3, -28.0, 1.7), Mwood('#3B2A20', 0.4, 'hdoor'))
    for dx in (-7.8, -5.5, 5.5, 7.8):
        window(dx, -28.0, 2.4, 1.3, 2.0, frame=trim); window(dx, -28.0, 5.8, 1.3, 1.8, frame=trim)
    for s in (-1, 1):
        box('flagpole', (0.12, 0.12, 9), (s * 8.5, -25.5, 4.5), M('#D0D0D0', 0.2, 0.9))
        fl = box('flag', (1.8, 0.03, 1.1), (s * 8.5 + 0.95, -25.5, 8.3), Mc('#2F6BE0' if s < 0 else '#F2C230', 0.7))
    # clock
    prim('cylinder', M('#FFFFFF', 0.4, emit=0.3), (0, -27.25, 9.0), (0.9, 0.9, 0.08), rot=(90, 0, 0), vertices=24)
    # statue pedestal
    box('pedestal', (2.6, 2.6, 1.4), (0, -14, 0.7), Mslabs('#EAE5DA', 0.8, 'ped'), bevel=0.05)
    box('pedtrim', (2.9, 2.9, 0.2), (0, -14, 1.4), M('#E3B341', 0.25, 1.0))
    box('pedbase', (3.2, 3.2, 0.25), (0, -14, 0.12), Mslabs('#BFB8AC', 0.8, 'ped2'))
    # north side buildings
    shop(-14, 10, 8, 6, 7.5, '#B65A4A', 'PHONES', '#E91E63', '#FF6FB5')
    shop(-5, 10, 8, 6, 7.5, '#7E8C9A', 'GYM', '#263238', '#E53935', brick=False)
    shop(4, 10, 8, 6, 7.5, '#C47A4A', 'BAKERY', '#FB8C00', '#FFB74D')
    house(15, 10, 7, 6, 5.6, '#8EC9F0', '#3F51B5', porch=True)
    house(25, 10, 7, 6, 5.6, '#F6B59C', '#6D4C41', '#2E7D32')
    house(-24, 10, 7, 6, 5.6, '#C9E4A8', '#7A5C4F')
    house(-33, 10, 7, 6, 5.6, '#FFF0A8', '#B23A3A')
    house(34, 10, 7, 6, 5.6, '#D3B0E6', '#37474F')
    house(-24, -10, 7, 6, 5.6, '#FFD29A', '#5D4037')
    house(24, -10, 7, 6, 5.6, '#BFEFF5', '#455A64')
    # front-yard details
    for x0 in (21.6, -27.4): fence(x0, x0 + 2.4, 5.3); fence(x0 + 4.4, x0 + 6.8, 5.3)
    for x0 in (21.8, -27.2): flowers(x0, x0 + 2.2, 5.6); flowers(x0 + 4.4, x0 + 6.6, 5.6)
    for x in (12.4, 17.6, 22.4, 27.6): bush(x, 7.4, 0.7)
    # street furniture
    for x in range(-40, 44, 12):
        if x != -4: lamp(x, 5.0, arm=-1.0)
        if abs(x + 6) > 14: lamp(x + 6, -5.0, arm=1.0)
    stop_sign(-3.2, 5.1, 0); stop_sign(-15.5, -5.1, 180)
    hydrant(-9.5, 4.9); hydrant(19.5, -4.9)
    trash(-1.0, 5.6); trash(7.7, 5.6); trash(-10.2, -5.6)
    bench(-9.5, 6.2, 180)
    power_line(-56, 56, -6.4)
    for x, y, rz, c in ((-28, 2.0, 0, '#D84343'), (-20, 2.0, 0, '#F2F2F2'), (28, 2.0, 0, '#3A6FD8'), (-30, -2.0, 180, '#2E2E33'), (31, -2.0, 180, '#F2C230'), (40, 2.0, 0, '#5BB56B')):
        car(x, y, rz, c)
    # trees along streets and around
    for x in (-19.5, -9.5 + 0.01, 9.5, 20.5, 29.5, -28.5, 38.5):
        if x not in (-9.5 + 0.01,): tree(x, 7.0, 0.95)
    for x, y in ((-18, -24), (18, -24), (-18, -12), (18, -12), (-40, -8), (40, -8), (-45, 18), (45, 20), (0, 24), (12, 26), (-12, 27), (6, 30), (-6, 34)):
        tree(x, y, rnd.uniform(0.9, 1.4))
    # second row of houses behind (instanced)
    base = [o for o in scene.objects]
    for x in (-20, -6, 8, 22, 36):
        house(x, 24, 7, 6, 5.6, rnd.choice(['#F6D7A7', '#B7D8F2', '#E8B9C9', '#C9E4A8']), rnd.choice(['#5D4037', '#37474F', '#7A3B3B']))
    for x in (-38, -30, 30, 38):
        house(x, -22, 7, 6, 5.6, rnd.choice(['#F6D7A7', '#B7D8F2', '#E8B9C9']), '#455A64')
    # clouds: soft puffy
    cl = M('#FFFFFF', 0.95)
    for i in range(16):
        cx, cy, cz = rnd.uniform(-110, 110), rnd.uniform(-90, 140), rnd.uniform(40, 60)
        for k in range(6):
            prim('ico_sphere', cl, (cx + k * 3 - 7, cy + rnd.uniform(-2, 2), cz + rnd.uniform(-1, 2)), (3.5 + rnd.random() * 2, 2.8, 2 + rnd.random()), subdivisions=2, smooth=True)
    # grass blades where cameras get close
    grass_patch(21.6, 28.4, 5.15, 6.35, 520); grass_patch(-27.4, -20.6, 5.15, 6.35, 520)
    grass_patch(14.4, 22, -28, -6, 300); grass_patch(-22, -14.4, -28, -6, 300)

def build_kitchen(o=Vector((200, 0, 0))):
    box('kfloor', (14, 12, 0.2), o + Vector((0, 0, -0.1)), Mslabs('#E9D7B9', 1.0, 'ktile'))
    wallm = M('#FFE7B8', 0.85); wain = Mwood('#F7F1E6', 0.3, 'wain')
    for name, sz, c in (('kwall', (14, 0.3, 8), (0, 6, 4)), ('kwallL', (0.3, 12, 8), (-7, 0, 4)), ('kwallR', (0.3, 12, 8), (7, 0, 4))):
        box(name, sz, o + Vector(c), wallm)
    box('wainB', (14, 0.1, 1.4), o + Vector((0, 5.82, 0.7)), wain); box('wainL', (0.1, 12, 1.4), o + Vector((-6.82, 0, 0.7)), wain)
    box('crown', (14, 0.25, 0.25), o + Vector((0, 5.8, 7.8)), M('#FFFFFF', 0.5))
    window(o.x - 2.6, o.y + 5.84, o.z + 4.4, 2.6, 2.0, mat=M('#CFE8FF', 0.1, emit=2.5, name='kwinout'), mull=True)
    for s in (-1, 1): box('curtain', (0.8, 0.1, 2.6), o + Vector((-2.6 + s * 1.7, 5.7, 4.6)), Mc('#E57373', 0.8))
    cab = Mc('#5FB7E8', 0.5, 0.03); top = Mslabs('#F2F2F2', 0.6, 'counter')
    box('kcab', (6, 1.6, 2.6), o + Vector((3.5, 5.0, 1.3)), cab, bevel=0.04)
    for i in range(4): box('kdoorline', (0.03, 0.05, 2.2), o + Vector((0.5 + i * 1.5 + 1.5 - 1.5, 4.18, 1.3)), M('#3C8DBE', 0.5))
    for i in range(4): box('khandle', (0.4, 0.08, 0.08), o + Vector((1.25 + i * 1.5, 4.15, 2.15)), M('#C9CDD2', 0.25, 0.9))
    box('kcabtop', (6.2, 1.8, 0.2), o + Vector((3.5, 5.0, 2.7)), top)
    box('upcab', (6, 1.0, 1.8), o + Vector((3.5, 5.4, 5.8)), cab, bevel=0.04)
    box('fridge', (1.8, 1.6, 4.6), o + Vector((-5.6, 5.0, 2.3)), M('#E8ECEF', 0.25, 0.3), bevel=0.1)
    box('fhandle', (0.1, 0.1, 1.6), o + Vector((-4.85, 4.15, 3.0)), M('#B0B5BA', 0.2, 0.9))
    prim('cylinder', M('#FFFFFF', 0.4, emit=0.4), o + Vector((5.5, 5.82, 6.9)), (0.45, 0.45, 0.05), rot=(90, 0, 0), vertices=24)
    box('ktable', (4.5, 2.6, 0.25), o + Vector((0, 0, 2.3)), Mwood('#A1683A', 0.4, 'table'), bevel=0.04)
    for dx in (-2, 2):
        for dy in (-1.1, 1.1): box('kleg', (0.2, 0.2, 2.2), o + Vector((dx, dy, 1.1)), Mwood('#7B4A26', 0.4, 'leg'))
    box('cloth', (3.6, 1.9, 0.03), o + Vector((0, 0, 2.44)), Mc('#E53935', 0.8, 0.1))
    prim('cylinder', M('#FFFFFF', 0.3), o + Vector((0, -0.2, 2.5)), (0.95, 0.95, 0.05), vertices=24)
    box('meatloaf', (1.3, 0.75, 0.55), o + Vector((0, -0.2, 2.82)), Mc('#7B4421', 0.7, 0.4, 20), bevel=0.15)
    box('sauce', (1.25, 0.7, 0.08), o + Vector((0, -0.2, 3.1)), M('#C62828', 0.25), bevel=0.04)
    for dx in (-1.6, 1.6): prim('cylinder', M('#9AD0F5', 0.05, alpha=0.6), o + Vector((dx, 0.6, 2.75)), (0.2, 0.2, 0.3), vertices=16)
    # pendant lamp
    box('cord', (0.04, 0.04, 2.4), o + Vector((0, 0, 6.8)), M('#222222'))
    prim('cone', M('#F2C230', 0.4), o + Vector((0, 0, 5.5)), (0.8, 0.8, 0.5), vertices=20, depth=1)
    ld = bpy.data.lights.new('klight', 'AREA'); ld.energy = 700; ld.size = 6; ld.color = lin('#FFE6C4')
    link(bpy.data.objects.new('klight', ld), None, o + Vector((0, -2, 7.5)))
    pl = bpy.data.lights.new('kpend', 'POINT'); pl.energy = 250; pl.color = lin('#FFC57A'); pl.shadow_soft_size = 0.3
    link(bpy.data.objects.new('kpend', pl), None, o + Vector((0, 0, 5.0)))
    # plant
    prim('cylinder', M('#C1663F', 0.7), o + Vector((6.0, 4.6, 3.1)), (0.3, 0.3, 0.3), vertices=12)
    bush(o.x + 6.0, o.y + 4.6, 0.6); bpy.context.active_object.location.z = 3.6

# ------------------------------------------------------------------ sky, sun, moon, look
def world_v2():
    w = bpy.data.worlds.new('W2'); scene.world = w; w.use_nodes = True
    nt = w.node_tree; n, l = nt.nodes, nt.links
    for x in list(n): n.remove(x)
    out = n.new('ShaderNodeOutputWorld'); bg = n.new('ShaderNodeBackground')
    sky = n.new('ShaderNodeTexSky')
    try: sky.sky_type = 'MULTIPLE_SCATTERING'
    except Exception: pass
    for k, v in (('sun_disc', False), ('sun_elevation', R(24)), ('sun_rotation', R(200)), ('altitude', 100.0), ('air_density', 1.2), ('dust_density', 2.5), ('aerosol_density', 2.5), ('ozone_density', 2.0)):
        try: setattr(sky, k, v)
        except Exception: pass
    # night: gradient + stars
    tc = n.new('ShaderNodeTexCoord'); sep = n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Generated'], sep.inputs[0])
    rp = n.new('ShaderNodeValToRGB'); e = rp.color_ramp.elements
    e[0].position, e[1].position = 0.48, 0.75; e[0].color = (*lin('#3A3F9A'), 1); e[1].color = (*lin('#070B2A'), 1)
    l.new(sep.outputs['Z'], rp.inputs['Fac'])
    vor = n.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 260; l.new(tc.outputs['Generated'], vor.inputs['Vector'])
    st = n.new('ShaderNodeMath'); st.operation = 'LESS_THAN'; st.inputs[1].default_value = 0.035; l.new(vor.outputs['Distance'], st.inputs[0])
    up = n.new('ShaderNodeMath'); up.operation = 'GREATER_THAN'; up.inputs[1].default_value = 0.52; l.new(sep.outputs['Z'], up.inputs[0])
    sm = n.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; l.new(st.outputs[0], sm.inputs[0]); l.new(up.outputs[0], sm.inputs[1])
    sm2 = n.new('ShaderNodeMath'); sm2.operation = 'MULTIPLY'; sm2.inputs[1].default_value = 6.0; l.new(sm.outputs[0], sm2.inputs[0])
    add = n.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'; add.inputs[0].default_value = 1.0
    l.new(rp.outputs['Color'], add.inputs[6]); l.new(sm2.outputs[0], add.inputs[7])
    rpd = n.new('ShaderNodeValToRGB'); ed = rpd.color_ramp.elements
    ed[0].position, ed[1].position = 0.5, 0.78; ed[0].color = (*lin('#A8D8FF'), 1); ed[1].color = (*lin('#1C5ED8'), 1)
    l.new(sep.outputs['Z'], rpd.inputs['Fac'])
    sel = n.new('ShaderNodeMix'); sel.data_type = 'RGBA'
    l.new(rpd.outputs['Color'], sel.inputs[6]); l.new(add.outputs[2], sel.inputs[7])
    l.new(sel.outputs[2], bg.inputs['Color']); l.new(bg.outputs[0], out.inputs['Surface'])
    vol = n.new('ShaderNodeVolumePrincipled'); vol.inputs['Density'].default_value = 0.0035
    vol.inputs['Color'].default_value = (*lin('#DCE8FF'), 1); vol.inputs['Anisotropy'].default_value = 0.3
    return dict(sel=sel, bg=bg, vol=vol, sky=sky)
WV2 = world_v2()

rd = bpy.data.lights.new('rim', 'SUN'); RIM = link(bpy.data.objects.new('rim', rd)); rd.use_shadow = False
RIM.rotation_euler = (R(60), 0, R(160))
moon_m = M('#F2F4FF', 0.5, emit=6.0, name='moon')
MOON = prim('uv_sphere', moon_m, (-60, 160, 70), (7, 7, 7), segments=32, ring_count=16, smooth=True)
MOON_HALO = prim('uv_sphere', M('#8FA8FF', 0.5, emit=0.0, alpha=0.0, name='halo'), (-60, 160, 70), (1, 1, 1), segments=8, ring_count=4)
MOON_HALO.hide_render = True

def set_time(t):
    sel, bg, vol = WV2['sel'], WV2['bg'], WV2['vol']
    if t == 'day':
        sel.inputs[0].default_value = 0.0; bg.inputs['Strength'].default_value = 0.8
        sd.energy = 5.2; sd.color = lin('#FFE3BF'); sd.angle = R(3)
        SUN.rotation_euler = (R(62), 0, R(-28))
        rd.energy = 1.4; rd.color = lin('#BFD8FF')
        vol.inputs['Density'].default_value = 0.0035; vol.inputs['Color'].default_value = (*lin('#E7EEFF'), 1)
        for m in (WIN_ON, WIN_DIM):
            bsdf(m).inputs['Base Color'].default_value = (*lin('#2C3E57'), 1); bsdf(m).inputs['Emission Strength'].default_value = 0.0
            bsdf(m).inputs['Roughness'].default_value = 0.04
        bsdf(WIN_OFF).inputs['Base Color'].default_value = (*lin('#2C3E57'), 1)
        for lm, ld in LAMPS: bsdf(lm).inputs['Emission Strength'].default_value = 0; ld.energy = 0
        MOON.hide_render = True
        try: fd.energy = 0; pd_.energy = 0
        except Exception: pass
        (bsdf(bpy.data.materials['signtxt']).inputs['Emission Strength'].__setattr__('default_value', 0.0) if 'signtxt' in bpy.data.materials else None)
    else:
        sel.inputs[0].default_value = 1.0; bg.inputs['Strength'].default_value = 1.1
        sd.energy = 1.8; sd.color = lin('#8FA8FF'); sd.angle = R(2)
        SUN.rotation_euler = (R(55), 0, R(150))
        rd.energy = 2.6; rd.color = lin('#B48CFF')
        vol.inputs['Density'].default_value = 0.006; vol.inputs['Color'].default_value = (*lin('#7F8CFF'), 1)
        for m, s in ((WIN_ON, 5.0), (WIN_DIM, 2.0)):
            bsdf(m).inputs['Base Color'].default_value = (*lin('#FFD9A0'), 1)
            bsdf(m).inputs['Emission Color'].default_value = (*lin('#FFC983'), 1); bsdf(m).inputs['Emission Strength'].default_value = s
        for lm, ld in LAMPS: bsdf(lm).inputs['Emission Color'].default_value = (*lin('#FFD89A'), 1); bsdf(lm).inputs['Emission Strength'].default_value = 12; ld.energy = 900
        MOON.hide_render = False
        try: fd.energy = 650; pd_.energy = 2500
        except Exception: pass
        (bsdf(bpy.data.materials['signtxt']).inputs['Emission Strength'].__setattr__('default_value', 3.0) if 'signtxt' in bpy.data.materials else None)

# ------------------------------------------------------------------ background crowd
EXTRAS = []
_EX_SHIRTS = ['#C62828', '#1565C0', '#2E7D32', '#6A1B9A', '#EF6C00', '#00838F', '#4E342E', '#AD1457', '#283593', '#F9A825']
_EX_HAIR = [('short', '#2B1B10'), ('messy', '#6B3E26'), ('long', '#E0B070'), ('bun', '#1C1C1C'), ('curly', '#3E2723'), ('short', '#C0392B')]
for i in range(26):
    hs, hc = _EX_HAIR[i % len(_EX_HAIR)]
    EXTRAS.append(actor(f'ex{i}', skin=FOLK_SKIN[(i * 3) % 5], shirt=_EX_SHIRTS[i % 10], pants=['#263238', '#30365A', '#5D4037', '#2F4F8A'][i % 4],
                        hair=hc, hairstyle=hs, top=['hoodie', 'jacket', 'tee'][i % 3], scale=1.0 if i % 5 else 0.75,
                        exprs=['fake', 'side', 'happy', 'surprised'], nose='blue', iris=['#6B4423', '#3D8BFF', '#2E8B57'][i % 3]))
ALL.extend(EXTRAS)

def bg_crowd(center, n, rz, spread=(9, 5), expr='fake', avoid=(), cheer=False, nframes=None):
    cx, cy = center[0], center[1]
    for i in range(min(n, len(EXTRAS))):
        A = EXTRAS[i]
        for _ in range(20):
            x = cx + rnd.uniform(-spread[0], spread[0]); y = cy + rnd.uniform(-spread[1], spread[1])
            if all(math.hypot(x - ax, y - ay) > 1.9 for ax, ay in avoid): break
        avoid = tuple(avoid) + ((x, y),)
        place(A, (x, y, center[2]), rz + rnd.uniform(-15, 15)); set_expr(A, expr)
        if nframes:
            idle(A, nframes, phase=i * 0.7)
            if cheer:
                for f in range(4 + i % 5, nframes + 1, 7):
                    up = ((f // 7) + i) % 2 == 0
                    pose(A, f, armR=(0, -160 if up else -120, 0), armL=(0, 160 if up else 120, 0))

# ------------------------------------------------------------------ render look
def render_v2(samples=24):
    r = scene.render
    scene.eevee.taa_render_samples = samples
    for k, v in (('use_raytracing', True), ('ray_tracing_method', 'SCREEN'), ('use_shadows', True), ('shadow_ray_count', 2), ('shadow_step_count', 8),
                 ('use_volumetric_shadows', True), ('volumetric_end', 180.0), ('volumetric_tile_size', '8'), ('volumetric_samples', 48),
                 ('use_fast_gi', True), ('fast_gi_method', 'GLOBAL_ILLUMINATION'), ('fast_gi_distance', 6.0)):
        try: setattr(scene.eevee, k, v)
        except Exception as ex: print('eevee skip', k, ex)
    try:
        scene.eevee.ray_tracing_options.resolution_scale = '2'
    except Exception: pass
    vs = scene.view_settings
    try: vs.view_transform = 'AgX'
    except Exception: pass
    for look in ('AgX - Punchy', 'AgX - Medium High Contrast', 'Punchy'):
        try: vs.look = look; break
        except Exception: pass
    vs.exposure = 0.15
    scene.render.resolution_percentage = int(os.environ.get('BN_PCT', '100'))
    if os.environ.get('BN_NOCOMP'): return
    # compositor: fog glow
    ng = bpy.data.node_groups.new('comp', 'CompositorNodeTree')
    try: ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    except Exception: pass
    rl = ng.nodes.new('CompositorNodeRLayers'); gl = ng.nodes.new('CompositorNodeGlare'); go = ng.nodes.new('NodeGroupOutput')
    for k, v in (('Type', 'Fog Glow'), ('Type', 'FOG_GLOW'), ('Quality', 'High'), ('Threshold', 0.9), ('Strength', 0.55), ('Size', 0.6), ('Saturation', 1.1)):
        try: gl.inputs[k].default_value = v
        except Exception: pass
    hs = ng.nodes.new('CompositorNodeHueSat'); bc = ng.nodes.new('CompositorNodeBrightContrast')
    for node, k, v in ((hs, 'Saturation', 1.28), (hs, 'Value', 1.0), (bc, 'Contrast', 14.0), (bc, 'Bright', 1.0)):
        try: node.inputs[k].default_value = v
        except Exception as ex: print('comp skip', k, ex)
    ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs[0], hs.inputs['Image'])
    ng.links.new(hs.outputs[0], bc.inputs['Image']); ng.links.new(bc.outputs[0], go.inputs[0])
    scene.compositing_node_group = ng
    r.use_compositing = True

# ------------------------------------------------------------------ add background crowds to crowd shots
EXTRA_CROWD = {
    1: ((0, -18, 0.1), 26, 0, dict(spread=(11, 8), expr='happy')),
    2: ((0, -15.5, 0.1), 22, 180, dict(spread=(8, 3.5))),
    23: ((0, -3.2, 0.16), 16, 0, dict(spread=(10, 1.2))),
    24: ((0, -3.2, 0.16), 16, 0, dict(spread=(10, 1.2), expr='side')),
    25: ((0, -21.5, 0.1), 22, 180, dict(spread=(10, 2.5), expr='side')),
    29: ((0, -21.5, 0.1), 22, 180, dict(spread=(10, 2.5), expr='surprised')),
    30: ((0, -21.5, 0.1), 22, 180, dict(spread=(10, 2.5), expr='happy', cheer=True)),
}
def _wrap(sid, f):
    def g(s, n):
        f(s, n)
        spec = EXTRA_CROWD.get(sid)
        if spec:
            bpy.context.view_layer.update()
            av = [(A['root'].location.x, A['root'].location.y) for A in ALL if (A['root'].location - STORE).length > 100]
            bg_crowd(spec[0], spec[1], spec[2], avoid=av, nframes=n, **spec[3])
    return g
SHOTS = {k: _wrap(k, v) for k, v in SHOTS.items()}
