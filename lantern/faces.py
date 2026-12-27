# Roblox-style face decals (transparent PNG). Classic look: black oval eyes + thin curved mouth.
from PIL import Image, ImageDraw
import math
S = 1024; K = '#121212'
def base(): return Image.new('RGBA', (S, S), (0, 0, 0, 0))
def eyes(d, kind='open', look=0):
    for cx in (S*0.36, S*0.64):
        cx += look * S * 0.02
        if kind == 'open':
            d.ellipse([cx-46, S*0.40-78, cx+46, S*0.40+78], fill=K)
            d.ellipse([cx-24+8, S*0.40-58, cx+2+8, S*0.40-26], fill='white')
        elif kind == 'big':
            d.ellipse([cx-60, S*0.39-96, cx+60, S*0.39+96], fill=K)
            d.ellipse([cx-30+10, S*0.39-74, cx+4+10, S*0.39-36], fill='white')
            d.ellipse([cx+10, S*0.39+30, cx+26, S*0.39+46], fill='white')
        elif kind == 'happy':   # ^ ^
            d.arc([cx-56, S*0.38-40, cx+56, S*0.38+70], 200, 340, fill=K, width=26)
        elif kind == 'closed':
            d.arc([cx-52, S*0.36, cx+52, S*0.36+70], 20, 160, fill=K, width=24)
        elif kind == 'half':
            d.chord([cx-46, S*0.40-60, cx+46, S*0.40+70], 0, 180, fill=K)
            d.line([cx-56, S*0.40+2, cx+56, S*0.40+2], fill=K, width=20)
        elif kind == 'narrow':
            d.ellipse([cx-46, S*0.41-44, cx+46, S*0.41+50], fill=K)
            d.ellipse([cx-20+8, S*0.41-30, cx+4+8, S*0.41-8], fill='white')
def brows(d, kind):
    if kind is None: return
    for s, cx in ((-1, S*0.36), (1, S*0.64)):
        if kind == 'raised': d.arc([cx-62, S*0.22, cx+62, S*0.31], 200, 340, fill=K, width=22)
        if kind == 'angry': d.line([cx-60*s*-1 if False else cx-60, S*0.25 + (-30 if s > 0 else 30) * -1 * -1 if False else 0, 0, 0], fill=K) if False else d.line([cx-60, S*0.24 + (34 if s < 0 else -0) - (0 if s < 0 else -34)*0, cx+60, S*0.24 + (0 if s < 0 else 34)][:2] + [cx+60, S*0.24 + (34 if s > 0 else 0)] if False else [cx-60, S*0.23 + (0 if s < 0 else 36), cx+60, S*0.23 + (36 if s < 0 else 0)], fill=K, width=24)
        if kind == 'worried': d.line([cx-60, S*0.25 + (36 if s < 0 else 0), cx+60, S*0.25 + (0 if s < 0 else 36)][::1] if False else [cx-60, S*0.27 - (0 if s < 0 else 34), cx+60, S*0.27 - (34 if s < 0 else 0)], fill=K, width=22)
        if kind == 'oneup' and s > 0: d.arc([cx-62, S*0.19, cx+62, S*0.28], 200, 340, fill=K, width=22)
        if kind == 'oneup' and s < 0: d.line([cx-60, S*0.27, cx+60, S*0.27], fill=K, width=22)
def mouth(d, kind):
    cx, cy = S*0.5, S*0.66
    if kind == 'smile': d.arc([cx-150, cy-150, cx+150, cy+40], 25, 155, fill=K, width=24)
    elif kind == 'grin':
        d.chord([cx-150, cy-110, cx+150, cy+110], 0, 180, fill=K)
        d.chord([cx-118, cy-80, cx+118, cy+20], 0, 180, fill='white')
        d.rectangle([cx-150, cy-112, cx+150, cy-2], fill=(0, 0, 0, 0))
        d.chord([cx-150, cy-110, cx+150, cy+110], 0, 180, fill=K)
        d.pieslice([cx-128, cy-90, cx+128, cy+40], 0, 180, fill='white')
        d.ellipse([cx-60, cy+40, cx+60, cy+96], fill='#E35D6A')
    elif kind == 'laugh':
        d.chord([cx-170, cy-130, cx+170, cy+140], 0, 180, fill=K)
        d.pieslice([cx-140, cy-100, cx+140, cy+40], 0, 180, fill='white')
        d.ellipse([cx-70, cy+50, cx+70, cy+120], fill='#E35D6A')
    elif kind == 'o': d.ellipse([cx-52, cy-20, cx+52, cy+100], fill=K)
    elif kind == 'shout':
        d.ellipse([cx-110, cy-40, cx+110, cy+130], fill=K)
        d.ellipse([cx-50, cy+70, cx+50, cy+122], fill='#E35D6A')
    elif kind == 'frown': d.arc([cx-120, cy+10, cx+120, cy+170], 205, 335, fill=K, width=24)
    elif kind == 'flat': d.line([cx-90, cy+30, cx+90, cy+30], fill=K, width=24)
    elif kind == 'wobbly':
        pts = [(cx-110+i*10, cy+40+14*math.sin(i*0.9)) for i in range(23)]; d.line(pts, fill=K, width=22, joint='curve')
    elif kind == 'smirk': d.arc([cx-60, cy-120, cx+170, cy+50], 30, 120, fill=K, width=24)
    elif kind == 'creepy':
        d.arc([cx-230, cy-260, cx+230, cy+60], 20, 160, fill=K, width=20)
        for t in range(-3, 4): d.line([cx+t*48, cy+20+abs(t)*-6, cx+t*48, cy+48+abs(t)*-8], fill=K, width=10)
    elif kind == 'small': d.arc([cx-80, cy-60, cx+80, cy+40], 30, 150, fill=K, width=22)
EXPR = {
    'smile': ('open', None, 'smile'), 'grin': ('open', 'raised', 'grin'), 'happy': ('happy', 'raised', 'grin'),
    'laugh': ('closed', 'raised', 'laugh'), 'surprised': ('big', 'raised', 'o'), 'shock': ('big', 'raised', 'shout'),
    'sad': ('open', 'worried', 'frown'), 'worried': ('open', 'worried', 'wobbly'), 'angry': ('narrow', 'angry', 'frown'),
    'shout': ('narrow', 'angry', 'shout'), 'smug': ('half', 'oneup', 'smirk'), 'deadpan': ('half', None, 'flat'),
    'determined': ('narrow', 'angry', 'flat'), 'scared': ('big', 'worried', 'wobbly'), 'terrified': ('big', 'worried', 'shout'), 'sleep': ('closed', None, 'small'), 'creepy': ('half', None, 'creepy'), 'relief': ('closed', 'worried', 'smile'), 'cheer': ('happy', 'raised', 'laugh'), 'baby': ('open', None, 'small'),
}
for name, (e, b, m) in EXPR.items():
    im = base(); d = ImageDraw.Draw(im); eyes(d, e); brows(d, b); mouth(d, m)
    im = im.resize((512, 512), Image.LANCZOS); im.save(f'faces/{name}.png')
# preview sheet
sheet = Image.new('RGBA', (512 * 5, 512 * 4), '#F2C29B')
for i, n in enumerate(EXPR):
    sheet.alpha_composite(Image.open(f'faces/{n}.png'), ((i % 5) * 512, (i // 5) * 512))
sheet.convert('RGB').resize((1280, 1024)).save('/private/tmp/claude-501/s/649120964796/scratchpad/lantern_faces.jpg')
print(len(EXPR))
