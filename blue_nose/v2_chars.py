# v2 characters: Roblox-like proportions, glossy irises, chunky hair, detailed clothes.
# exec()'d inside town2.py right before the cast is built (overrides build_face / actor).

def Mc(hexc, rough=0.75, bump=0.12, scale=60.0, name=None):
    """cloth: subtle noise bump + tiny colour variation"""
    key = name or f'cloth_{hexc}_{rough}_{bump}'
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 6
    tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    c = lin(hexc); mix.inputs[6].default_value = (*[x * 0.86 for x in c], 1); mix.inputs[7].default_value = (*c, 1)
    nt.links.new(nz.outputs['Fac'], mix.inputs[0]); nt.links.new(mix.outputs[2], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Emission Color'].default_value = (*c, 1)
    _mats[key] = m; return m

def Mskin(hexc):
    key = f'skin_{hexc}'
    if key in _mats: return _mats[key]
    m = M(hexc, 0.45, name=key)
    b = bsdf(m)
    try:
        b.inputs['Subsurface Weight'].default_value = 0.06; b.inputs['Subsurface Radius'].default_value = (0.6, 0.3, 0.2)
    except Exception: pass
    b.inputs['Specular IOR Level'].default_value = 0.35 if 'Specular IOR Level' in b.inputs else 0
    _mats[key] = m; return m

def dk(hexc, f=0.7):
    h = hexc.lstrip('#'); c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return '#%02X%02X%02X' % tuple(int(x * f) for x in c)

INK = M('#15181F', 0.35); SCLERA = M('#FBFBFD', 0.15, emit=0.25, name='sclera')
HILITE = M('#FFFFFF', 0.1, emit=3.0, name='hilite'); PUPIL = M('#0A0C12', 0.1, name='pupil')
MOUTH_IN = M('#4A1A20', 0.5); TONGUE = M('#E0646C', 0.5); TEETH = M('#FFFFFF', 0.3)
_IRIS = {}
def iris_mat(hexc):
    if hexc in _IRIS: return _IRIS[hexc]
    m = bpy.data.materials.new('iris_' + hexc); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.08; b.inputs['Coat Weight'].default_value = 1.0 if 'Coat Weight' in b.inputs else 0
    # radial gradient: dark rim -> bright centre ring
    tc = nt.nodes.new('ShaderNodeTexCoord'); gr = nt.nodes.new('ShaderNodeTexGradient'); gr.gradient_type = 'SPHERICAL'
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (9.0, 9.0, 9.0)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], gr.inputs['Vector'])
    rp = nt.nodes.new('ShaderNodeValToRGB'); e = rp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (*lin(dk(hexc, 0.35)), 1); e[1].position = 0.55; e[1].color = (*lin(hexc), 1)
    nt.links.new(gr.outputs['Fac'], rp.inputs['Fac']); nt.links.new(rp.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Emission Color'].default_value = (*lin(hexc), 1); b.inputs['Emission Strength'].default_value = 0.35
    _IRIS[hexc] = m; return m

CUR = {'iris': '#3D8BFF'}

def disc(name, cx, cz, rx, rz, mat, parent, y, n=30):
    """ellipse whose object origin is at its centre (so the iris radial gradient works)"""
    pts = [(rx * math.cos(2 * math.pi * i / n), rz * math.sin(2 * math.pi * i / n)) for i in range(n)]
    ob = poly(name, pts, mat, parent, y); ob.location = (cx, y, cz); return ob

def build_face(neck, skin, which):
    y0 = -0.606; out = {}
    lid = Mskin(skin)
    IR = iris_mat(CUR['iris'])
    def eye(x, kind, s):
        o = []
        rx, rz, cz = 0.125, 0.16, 0.66
        if kind == 'big': rx, rz = 0.14, 0.18
        dx = 0.045 if kind == 'side' else 0.0
        if kind in ('happyc', 'closed'):
            if kind == 'happyc': o.append(stroke('eyeH', ell(x, 0.6, 0.11, 0.1, 15, 165, 16), 0.034, INK, neck, y0))
            else: o.append(stroke('eyeC', ell(x, 0.7, 0.11, 0.05, 195, 345, 14), 0.032, INK, neck, y0))
            return o
        o.append(disc('eyeline', x, cz, rx + 0.028, rz + 0.028, INK, neck, y0))
        o.append(disc('sclera', x, cz, rx, rz, SCLERA, neck, y0 - 0.003))
        ir = 0.092 if kind != 'big' else 0.078
        o.append(disc('iris', x + dx, cz - 0.01, ir, ir * 1.12, IR, neck, y0 - 0.006))
        o.append(disc('pupil', x + dx, cz - 0.01, ir * 0.5, ir * 0.56, PUPIL, neck, y0 - 0.009))
        o.append(disc('hi', x + dx + 0.03, cz + 0.04, 0.034, 0.038, HILITE, neck, y0 - 0.012))
        o.append(disc('hi2', x + dx - 0.035, cz - 0.05, 0.014, 0.014, HILITE, neck, y0 - 0.012))
        # upper lash line (thicker on the outer side)
        o.append(stroke('lash', ell(x, cz, rx + 0.02, rz + 0.02, 25, 155, 14), 0.03, INK, neck, y0 - 0.013))
        if kind in ('half', 'narrow'):
            top = cz + rz + 0.05
            cut = cz + (0.0 if kind == 'half' else -0.02)
            if kind == 'narrow':
                a, b = (cut + 0.06 * s, cut - 0.03 * s)
                pts = [(x - rx - 0.04, a if s > 0 else b), (x + rx + 0.04, b if s > 0 else a), (x + rx + 0.04, top), (x - rx - 0.04, top)]
            else:
                pts = [(x - rx - 0.04, cut), (x + rx + 0.04, cut), (x + rx + 0.04, top), (x - rx - 0.04, top)]
            o.append(poly('lid', pts, lid, neck, y0 - 0.016))
            o.append(stroke('lidline', [pts[0], pts[1]], 0.026, INK, neck, y0 - 0.018))
        return o
    def eyes(kind): return eye(-0.225, kind, -1) + eye(0.225, kind, 1)
    def brows(kind):
        o = []
        for s in (-1, 1):
            x = 0.225 * s
            if kind == 'flat': p = [(x - 0.12, 0.94), (x + 0.12, 0.945)]
            elif kind == 'raised': p = [(x - 0.12, 0.96), (x, 1.0), (x + 0.12, 0.965)]
            elif kind == 'angry': p = [(x + 0.13 * s, 0.98), (x - 0.11 * s, 0.88)]
            elif kind == 'worried': p = [(x + 0.13 * s, 0.9), (x - 0.11 * s, 0.98)]
            elif kind == 'oneup': p = [(x - 0.12, 1.0 if s > 0 else 0.93), (x + 0.12, 1.01 if s > 0 else 0.93)]
            o.append(stroke('brow', p, 0.042, INK, neck, y0))
        return o
    def mouth(kind):
        o = []; z = 0.3
        if kind == 'smile': o.append(stroke('m', ell(0, z + 0.03, 0.12, 0.06, 200, 340, 16), 0.024, INK, neck, y0))
        elif kind == 'grin':
            pts = ell(0, z + 0.05, 0.17, 0.13, 180, 360, 20)
            o.append(poly('m', pts, MOUTH_IN, neck, y0)); o.append(stroke('mo', pts + [pts[0]], 0.016, INK, neck, y0 - 0.003))
            o.append(poly('t', ell(0, z - 0.05, 0.08, 0.04, 0, 180, 12), TONGUE, neck, y0 - 0.004))
            o.append(poly('tt', [(-0.14, z + 0.05), (0.14, z + 0.05), (0.12, z + 0.01), (-0.12, z + 0.01)], TEETH, neck, y0 - 0.004))
        elif kind == 'fake':
            pts = [(-0.2, z + 0.05), (0.2, z + 0.05), (0.17, z - 0.05), (-0.17, z - 0.05)]
            o.append(poly('m', pts, TEETH, neck, y0)); o.append(stroke('mo', pts + [pts[0]], 0.016, INK, neck, y0 - 0.004))
            o.append(stroke('mt', [(-0.185, z), (0.185, z)], 0.009, INK, neck, y0 - 0.004))
            for x in (-0.1, 0, 0.1): o.append(stroke('mv', [(x, z - 0.045), (x, z + 0.045)], 0.007, INK, neck, y0 - 0.004))
        elif kind == 'frown': o.append(stroke('m', ell(0, z - 0.06, 0.11, 0.06, 25, 155, 14), 0.024, INK, neck, y0))
        elif kind == 'o':
            o.append(disc('m', 0, z - 0.01, 0.07, 0.085, MOUTH_IN, neck, y0)); o.append(stroke('mo', ell(0, z - 0.01, 0.07, 0.085), 0.014, INK, neck, y0 - 0.003))
        elif kind == 'osmall': o.append(disc('m', 0, z, 0.04, 0.045, MOUTH_IN, neck, y0))
        elif kind == 'shout':
            pts = ell(0, z - 0.01, 0.16, 0.14)
            o.append(poly('m', pts, MOUTH_IN, neck, y0)); o.append(stroke('mo', pts + [pts[0]], 0.016, INK, neck, y0 - 0.003))
            o.append(poly('t', ell(0, z - 0.1, 0.1, 0.045, 0, 180, 12), TONGUE, neck, y0 - 0.004))
        elif kind == 'flat': o.append(stroke('m', [(-0.1, z), (0.1, z)], 0.022, INK, neck, y0))
        elif kind == 'smirk': o.append(stroke('m', [(-0.11, z), (0.02, z - 0.01), (0.13, z + 0.05)], 0.022, INK, neck, y0))
        elif kind == 'wobbly': o.append(stroke('m', [(-0.12, z), (-0.06, z + 0.025), (0, z - 0.01), (0.06, z + 0.025), (0.12, z)], 0.02, INK, neck, y0))
        return o
    for e in which:
        ey, br, mo = EXPR[e]
        out[e] = eyes(ey) + brows(br) + mouth(mo)
    return out

def actor(name, skin='#F2C29B', shirt='#3BAA4A', pants='#2F4F8A', shoes='#F2F2F2', hair='#5A3620',
          hairstyle='messy', leg_len=1.0, arm_th=1.0, torso_w=2.0, head=1.2, scale=1.0, exprs=None, nose='skin',
          sleeves=None, hood=True, extras=None, top=None, iris='#3D8BFF', sole='#2E6BE6'):
    CUR['iris'] = iris
    top = top or ('hoodie' if hood else 'tee')
    A = {'name': name, 'skin': skin}
    root = empty(name); body = empty(name + '_body', root); A['root'], A['body'] = root, body
    LH = 2.0 * leg_len
    sk, sh_m, pa = Mskin(skin), Mc(shirt), Mc(pants, 0.8, 0.18, 45)
    trim = Mc(dk(shirt, 0.82)); white = Mc('#F4F4F6', 0.6, 0.05)
    hips = {}
    for side, x in (('R', -0.5), ('L', 0.5)):
        h = empty(name + 'hip' + side, body, (x * torso_w / 2, 0, LH)); hips[side] = h
        box('leg', (0.97, 1.0, LH - 0.32), (0, 0, -(LH - 0.32) / 2), pa, h, bevel=0.07)
        if shoes != skin:
            box('shoe', (1.02, 1.12, 0.26), (0, -0.05, -LH + 0.2), Mc(shoes, 0.55, 0.05), h, bevel=0.09)
            box('sole', (1.05, 1.16, 0.1), (0, -0.05, -LH + 0.05), Mc(sole, 0.5, 0.03), h, bevel=0.03)
            box('toe', (0.9, 0.08, 0.1), (0, -0.62, -LH + 0.2), Mc(dk(shoes, 0.85)), h, bevel=0.02)
            for k in range(3): box('lace', (0.5, 0.06, 0.03), (0, -0.4 + k * 0.1, -LH + 0.34 + k * 0.01), INK, h)
        else:
            box('foot', (1.0, 1.1, 0.3), (0, -0.04, -LH + 0.15), sk, h, bevel=0.1)
    box('torso', (torso_w, 1.0, 2.0), (0, 0, LH + 1.0), sh_m, body, bevel=0.09)
    if top in ('jacket', 'suit'): box('belt', (torso_w + 0.02, 1.02, 0.16), (0, 0, LH + 0.08), Mc(dk(pants, 0.75)), body, bevel=0.03)
    fz = -0.505
    if top == 'hoodie':
        box('hood', (torso_w * 0.8, 0.5, 0.55), (0, 0.38, LH + 1.95), trim, body, bevel=0.16)
        box('hoodrim', (torso_w * 0.62, 0.3, 0.18), (0, -0.22, LH + 2.02), trim, body, bevel=0.08)
        for x in (-0.22, 0.22):
            box('str', (0.06, 0.06, 0.6), (x, fz - 0.03, LH + 1.55), white, body, bevel=0.02)
            box('aglet', (0.08, 0.08, 0.08), (x, fz - 0.03, LH + 1.22), Mc('#BBBBBB', 0.3), body, bevel=0.02)
        box('pocket', (0.62 * torso_w, 0.06, 0.55), (0, fz, LH + 0.5), trim, body, bevel=0.04)
        box('hem', (torso_w + 0.03, 1.03, 0.2), (0, 0, LH + 0.12), trim, body, bevel=0.04)
    elif top == 'jacket':
        box('zip', (0.05, 0.04, 1.85), (0, fz - 0.02, LH + 1.0), Mc('#D8D8D8', 0.25), body)
        box('pull', (0.09, 0.05, 0.16), (0, fz - 0.05, LH + 1.75), Mc('#D8D8D8', 0.25), body, bevel=0.02)
        box('collarL', (0.5, 0.25, 0.35), (-0.36, -0.38, LH + 1.95), trim, body, bevel=0.08)
        box('collarR', (0.5, 0.25, 0.35), (0.36, -0.38, LH + 1.95), trim, body, bevel=0.08)
        box('collarB', (torso_w * 0.8, 0.3, 0.3), (0, 0.32, LH + 1.98), trim, body, bevel=0.08)
        for x in (-0.55, 0.55): box('jpock', (0.45, 0.05, 0.05), (x, fz - 0.01, LH + 0.65), trim, body)
        box('stripe', (torso_w + 0.02, 1.02, 0.08), (0, 0, LH + 1.35), white, body)
        box('hem', (torso_w + 0.03, 1.03, 0.2), (0, 0, LH + 0.12), trim, body, bevel=0.04)
    elif top == 'suit':
        box('shirtV', (0.6, 0.04, 1.1), (0, fz - 0.01, LH + 1.45), Mc('#F5F5F5', 0.5), body)
        box('tie', (0.18, 0.05, 0.95), (0, fz - 0.035, LH + 1.42), Mc('#B71C1C', 0.45), body, bevel=0.02)
        for s in (-1, 1):
            l = box('lapel', (0.22, 0.06, 1.0), (0, 0, 0), trim, body, bevel=0.02)
            l.location = (0.28 * s, fz - 0.03, LH + 1.45); l.rotation_euler = (0, R(-14 * s), 0)
        for z in (0.55, 0.85): box('btn', (0.1, 0.05, 0.1), (0.12, fz - 0.02, LH + z), Mc('#E0B03A', 0.25, 0.0), body, bevel=0.03)
    elif top == 'tee':
        box('hem', (torso_w + 0.03, 1.03, 0.14), (0, 0, LH + 0.1), trim, body, bevel=0.03)
    sh = {}
    sl = Mc(sleeves) if sleeves else sh_m
    for side, sgn in (('R', -1), ('L', 1)):
        s = empty(name + 'sh' + side, body, (sgn * (torso_w / 2 + 0.5 * arm_th), 0, LH + 1.5)); sh[side] = s
        box('arm', (0.97 * arm_th, 1.0 * arm_th, 1.55), (0, 0, -0.27), sl, s, bevel=0.08)
        if not sleeves:
            box('cuff', (1.0 * arm_th, 1.03 * arm_th, 0.18), (0, 0, -0.98), trim, s, bevel=0.04)
        box('hand', (0.92 * arm_th, 0.94 * arm_th, 0.42), (0, 0, -1.3), sk, s, bevel=0.12)
    neck = empty(name + '_neck', body, (0, 0, LH + 2.0)); neck.scale = (head / 1.2,) * 3
    box('neckpc', (0.6, 0.6, 0.2), (0, 0, 0.02), sk, neck, bevel=0.05)
    box('head', (1.2, 1.2, 1.2), (0, 0, 0.64), sk, neck, bevel=0.2)
    nm = M(skin, 0.35, name=name + '_nose'); A['nose_mat'] = nm
    box('nose', (0.17, 0.11, 0.15), (0, -0.655, 0.47), nm, neck, bevel=0.05)
    hm = Mc(hair, 0.55, 0.25, 30, name=name + '_hair')
    def hb(sz, c, bev=0.07, rot=None):
        b = box('hair', sz, (0, 0, 0), hm, neck, bevel=bev); b.location = c
        if rot: b.rotation_euler = [R(a) for a in rot]
        return b
    cap = lambda: (hb((1.3, 1.3, 0.36), (0, 0.03, 1.2), 0.14), hb((1.3, 0.34, 1.0), (0, 0.5, 0.82), 0.1),
                   [hb((0.12, 1.0, 0.5), (x, 0.08, 0.98), 0.05) for x in (-0.62, 0.62)])
    if hairstyle in ('messy', 'short', 'headband', 'long', 'bun', 'pigtails', 'tophat', 'curly'): cap()
    if hairstyle == 'messy':   # chunky fringe falling on the forehead (big-eye cartoon look)
        for i, (x, w, h, rz) in enumerate(((-0.45, 0.32, 0.26, -12), (-0.15, 0.34, 0.3, -4), (0.15, 0.34, 0.28, 6), (0.44, 0.32, 0.24, 14))):
            hb((w, 0.2, h), (x, -0.6, 1.16 - h / 2 + 0.06), 0.07, (8, rz, 0))
        for x, y, rz in ((-0.35, 0.0, 25), (0.05, -0.15, -15), (0.38, 0.1, 30), (-0.1, 0.35, 10)):
            hb((0.36, 0.36, 0.3), (x, y, 1.42), 0.1, (20, rz, 35))
        for x in (-0.63, 0.63): hb((0.1, 0.25, 0.4), (x, -0.42, 0.85), 0.03)
    if hairstyle == 'short':
        hb((1.1, 0.16, 0.22), (0, -0.6, 1.1), 0.06)
    if hairstyle == 'curly':
        for i in range(10):
            a = i / 10 * 2 * math.pi; hb((0.4, 0.4, 0.4), (0.5 * math.cos(a), 0.45 * math.sin(a), 1.35), 0.15)
    if hairstyle == 'bun':
        hb((0.62, 0.62, 0.5), (0, 0.15, 1.58), 0.22); hb((1.0, 0.16, 0.22), (0, -0.6, 1.1), 0.06, (10, 0, 4))
    if hairstyle == 'pigtails':
        for x in (-0.8, 0.8):
            hb((0.34, 0.34, 0.62), (x, 0.22, 0.88), 0.15); box('tie', (0.36, 0.36, 0.1), (x, 0.22, 1.12), Mc('#E5546B'), neck, bevel=0.04)
        for x, rz in ((-0.32, -8), (0.0, 0), (0.32, 8)): hb((0.36, 0.18, 0.36), (x, -0.6, 1.02), 0.06, (6, rz, 0))
    if hairstyle == 'long':
        hb((1.36, 0.4, 1.6), (0, 0.48, 0.5), 0.12)
        for x in (-0.64, 0.64): hb((0.14, 0.5, 1.2), (x, -0.05, 0.6), 0.06)
        for x, rz in ((-0.3, -10), (0.3, 10)): hb((0.55, 0.18, 0.3), (x, -0.6, 1.06), 0.06, (6, rz, 0))
    if hairstyle == 'headband':
        box('band', (1.32, 1.3, 0.17), (0, 0, 1.02), Mc('#E53935'), neck, bevel=0.05)
    if hairstyle == 'tophat':
        hat = Mc('#1C1C24', 0.4, 0.05)
        box('brim', (1.65, 1.65, 0.08), (0, 0, 1.3), hat, neck, bevel=0.04)
        box('hat', (1.02, 1.02, 0.98), (0, 0, 1.8), hat, neck, bevel=0.06)
        box('hband', (1.05, 1.05, 0.17), (0, 0, 1.42), Mc('#C62828', 0.5), neck, bevel=0.02)
    if hairstyle == 'baby':
        hb((0.22, 0.22, 0.3), (0.05, -0.1, 1.32), 0.08, (-20, 0, 15))
    A.update(dict(hips=hips, sh=sh, neck=neck, faces=build_face(neck, skin, exprs or ['neutral']), LH=LH))
    root.scale = (scale,) * 3
    A['extras'] = {}
    if extras: extras(A)
    set_nose(A, nose)
    return A
