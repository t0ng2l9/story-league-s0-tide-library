#!/usr/bin/env python3
"""
THE TIDE LIBRARY — original AI-assisted story trailer for
2026-27 STORY LEAGUE AI Video Trailer Contest Season 0 (TNJ International).

Fully local, no-cost build:
  - Procedural 2D animation rendered frame-by-frame with Pillow/NumPy
  - Synthesized score + sound design with NumPy
  - English narration synthesized locally with FFmpeg's libflite filter
  - Burned-in English subtitles
Output: the-tide-library-trailer.mp4  (1920x1080, H.264, ~102 s)
IMPORTANT: the finished film must stay unpublished until submission.
Do not upload the .mp4 to any public platform / GitHub before entering.
"""
import math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "the-tide-library-trailer.mp4")
POSTER = os.path.join(HERE, "poster-frame.jpg")
W, H, FPS, DUR = 1920, 1080, 24, 102.0
SR = 44100
random.seed(20261225); np.random.seed(20261225)

SERIF_B = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SANS_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
def font(p, s): return ImageFont.truetype(p, s)

# ---------------------------------------------------------------- script
# (start_sec, speaker, line)  speaker: juno | mother
LINES = [
    (3.0,  "juno",   "Every tide returns something the sea was never meant to keep."),
    (11.0, "juno",   "For thirteen minutes, a library rises where no map has ever found land."),
    (21.5, "juno",   "Its books hold the days we almost lived."),
    (28.5, "juno",   "The apology never spoken. The train never taken. The life behind the other door."),
    (40.0, "mother", "Juno... if you find my name, do not open it."),
    (49.0, "juno",   "But tomorrow, my mother's book will be finished."),
    (56.5, "juno",   "And its last page is still blank."),
    (64.0, "juno",   "To save her, I must trade the only day I cannot lose..."),
    (72.5, "juno",   "today."),
    (78.0, "juno",   "Some stories are not written to be read."),
    (85.0, "juno",   "They are written to be returned."),
    (91.5, "mother", "Write me back."),
]
# trailer text cards (start, end, text)
CARDS = [
    (36.0, 39.6, "EVERY UNLIVED DAY\nIS KEPT SOMEWHERE"),
    (74.0, 77.6, "ONE BOOK.\nTHIRTEEN MINUTES."),
]

# ---------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def ease(t): t = clamp(t); return t * t * (3 - 2 * t)
def seg(t, a, b): return ease((t - a) / (b - a))
def mixc(c1, c2, t): return tuple(int(lerp(c1[i], c2[i], clamp(t))) for i in range(3))

_grad_cache = {}
def vgrad(top, bottom):
    key = (top, bottom)
    if key not in _grad_cache:
        arr = np.zeros((H, W, 3), dtype=np.uint8)
        for i in range(3):
            arr[:, :, i] = np.linspace(top[i], bottom[i], H, dtype=np.float32)[:, None]
        _grad_cache[key] = Image.fromarray(arr)
    return _grad_cache[key].copy()

def glow_sprite(radius, color, peak=140):
    s = radius * 2
    y, x = np.mgrid[0:s, 0:s]
    d = np.sqrt((x - radius) ** 2 + (y - radius) ** 2) / radius
    a = (np.clip(1 - d, 0, 1) ** 2 * peak).astype(np.uint8)
    img = Image.new("RGBA", (s, s), color + (0,))
    img.putalpha(Image.fromarray(a))
    return img
GLOW_WARM = glow_sprite(160, (255, 196, 110))
GLOW_COOL = glow_sprite(160, (150, 200, 255))
GLOW_SMALL = glow_sprite(48, (255, 214, 150), 170)

def paste_glow(img, cx, cy, scale, sprite=GLOW_WARM, alpha=1.0):
    s = max(8, int(sprite.width * scale))
    g = sprite.resize((s, s))
    if alpha < 1.0:
        g.putalpha(g.getchannel("A").point(lambda v: int(v * alpha)))
    img.paste(g, (int(cx - s / 2), int(cy - s / 2)), g)

STARS = [(random.uniform(0, W), random.uniform(0, 620), random.uniform(0.6, 2.2),
          random.uniform(0, 6.28)) for _ in range(260)]
def stars(d, t, alpha=1.0, ymax=620):
    for x, y, r, ph in STARS:
        if y > ymax: continue
        tw = 0.55 + 0.45 * math.sin(t * 1.7 + ph)
        v = int(235 * tw * alpha)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(v, v, int(v * 0.96)))

def moon(img, d, cx, cy, r, t):
    paste_glow(img, cx, cy, r / 95, GLOW_COOL, 0.85)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(238, 242, 240))
    for dx, dy, rr in [(-0.3, -0.15, 0.16), (0.25, 0.3, 0.12), (0.05, -0.45, 0.09)]:
        d.ellipse([cx + dx * r - rr * r, cy + dy * r - rr * r,
                   cx + dx * r + rr * r, cy + dy * r + rr * r], fill=(214, 220, 218))

def waves(d, t, base_y, color, amp=10, layers=5, spacing=46, width=3):
    for L in range(layers):
        y0 = base_y + L * spacing
        pts = []
        for x in range(-40, W + 41, 40):
            y = y0 + math.sin(x * 0.004 + t * (0.9 + L * 0.16) + L * 1.7) * amp \
                  + math.sin(x * 0.011 - t * 1.3 + L) * amp * 0.4
            pts.append((x, y))
        c = mixc(color, (10, 26, 44), L / max(1, layers))
        d.line(pts, fill=c, width=width)

def girl(d, cx, base_y, h, color=(8, 12, 22), sway=0.0, arm_up=0.0, run=0.0, t=0.0):
    """Elegant silhouette: head, flowing hair, dress, legs, one arm."""
    u = h / 100.0
    hip_y = base_y - 46 * u
    sh_y = base_y - 78 * u
    head_r = 9.5 * u
    head_cy = sh_y - head_r - 3 * u
    lean = sway * 4 * u + run * 6 * u
    # hair (behind body, flowing left)
    flow = math.sin(t * 2.1) * 3 * u + run * 14 * u
    d.polygon([(cx + lean, head_cy - head_r), (cx - 13 * u - flow, head_cy + 16 * u),
               (cx - 8 * u - flow * 0.6, sh_y + 22 * u), (cx + 4 * u, sh_y + 10 * u),
               (cx + 9 * u + lean, head_cy + 2 * u)], fill=color)
    # dress
    hem = 24 * u + math.sin(t * 2.6) * 2 * u + run * 6 * u
    d.polygon([(cx - 8 * u + lean, sh_y), (cx + 8 * u + lean, sh_y),
               (cx + hem, base_y - 18 * u), (cx - hem, base_y - 18 * u)], fill=color)
    # legs
    if run > 0.05:
        ph = math.sin(t * 9.0)
        d.line([(cx - 4 * u, hip_y), (cx - 4 * u + ph * 20 * u, base_y - 20 * u),
                (cx - 2 * u + ph * 30 * u, base_y)], fill=color, width=max(2, int(6 * u)))
        d.line([(cx + 4 * u, hip_y), (cx + 4 * u - ph * 20 * u, base_y - 20 * u),
                (cx + 6 * u - ph * 30 * u, base_y - 4 * u)], fill=color, width=max(2, int(6 * u)))
    else:
        d.line([(cx - 5 * u, base_y - 20 * u), (cx - 6 * u, base_y)], fill=color, width=max(2, int(6 * u)))
        d.line([(cx + 5 * u, base_y - 20 * u), (cx + 7 * u, base_y)], fill=color, width=max(2, int(6 * u)))
    # arm reaching up / forward
    ax = cx + 8 * u + lean + lerp(10, 26, arm_up) * u
    ay = sh_y + lerp(30, -34, arm_up) * u
    d.line([(cx + 7 * u + lean, sh_y + 4 * u), (ax, ay)], fill=color, width=max(2, int(5.5 * u)))
    d.ellipse([ax - 3.5 * u, ay - 3.5 * u, ax + 3.5 * u, ay + 3.5 * u], fill=color)
    # head
    d.ellipse([cx + lean - head_r, head_cy - head_r, cx + lean + head_r, head_cy + head_r], fill=color)

def library(d, img, cx, base_y, w, t, lit=1.0, dark=(10, 16, 30)):
    """A lighthouse-like library rising from the sea."""
    h = w * 0.92
    x0, x1 = cx - w / 2, cx + w / 2
    top = base_y - h
    # reflection shimmer
    for i in range(26):
        yy = base_y + 12 + i * 9
        ww = w * (0.42 - i * 0.008) * (1 + 0.08 * math.sin(t * 2 + i))
        if ww > 8:
            d.line([(cx - ww / 2 + math.sin(t * 1.6 + i * 2.1) * 14, yy),
                    (cx + ww / 2 + math.sin(t * 1.6 + i * 2.1) * 14, yy)],
                   fill=(70, 92, 110), width=3)
    paste_glow(img, cx, top + h * 0.42, w / 420, GLOW_WARM, 0.55 * lit)
    # main tower (tapered) + side wings
    d.polygon([(x0 + w * 0.16, base_y), (x0 + w * 0.24, top + h * 0.30),
               (x1 - w * 0.24, top + h * 0.30), (x1 - w * 0.16, base_y)], fill=dark)
    d.polygon([(x0, base_y), (x0 + w * 0.05, base_y - h * 0.34),
               (x0 + w * 0.30, base_y - h * 0.40), (x0 + w * 0.30, base_y)], fill=dark)
    d.polygon([(x1, base_y), (x1 - w * 0.05, base_y - h * 0.34),
               (x1 - w * 0.30, base_y - h * 0.40), (x1 - w * 0.30, base_y)], fill=dark)
    # dome + spire
    d.pieslice([cx - w * 0.27, top + h * 0.02, cx + w * 0.27, top + h * 0.40],
               180, 360, fill=dark)
    d.polygon([(cx - w * 0.035, top + h * 0.06), (cx + w * 0.035, top + h * 0.06),
               (cx, top - h * 0.10)], fill=dark)
    paste_glow(img, cx, top - h * 0.10, 0.55, GLOW_SMALL, 0.9 * lit)
    d.ellipse([cx - 6, top - h * 0.10 - 6, cx + 6, top - h * 0.10 + 6], fill=(255, 224, 160))
    # arched glowing windows
    rng = random.Random(7)
    for row in range(5):
        wy = top + h * (0.34 + row * 0.125)
        for col in range(-2, 3):
            if row == 4 and col == 0: continue
            wx = cx + col * w * 0.115
            ww, wh = w * 0.052, h * 0.085
            flick = 0.82 + 0.18 * math.sin(t * 3 + rng.uniform(0, 9) + row * 3 + col)
            c = mixc((120, 74, 30), (255, 205, 120), lit * flick)
            d.rounded_rectangle([wx - ww / 2, wy, wx + ww / 2, wy + wh],
                                radius=max(2,int(ww / 2)-1), fill=c)
    # great door of light
    dw, dh = w * 0.13, h * 0.24
    paste_glow(img, cx, base_y - dh / 2, w / 520, GLOW_WARM, 0.8 * lit)
    d.rounded_rectangle([cx - dw / 2, base_y - dh, cx + dw / 2, base_y],
                        radius=max(2,int(dw / 2)-2), fill=mixc((140, 92, 40), (255, 228, 170), lit))

def paper_boat(d, cx, cy, s, color=(240, 236, 224), t=0.0):
    bob = math.sin(t * 2.2 + cx * 0.01) * 4
    cy += bob
    d.polygon([(cx, cy - 26 * s), (cx, cy), (cx - 30 * s, cy)], fill=color)
    d.polygon([(cx, cy - 20 * s), (cx + 24 * s, cy), (cx, cy)],
              fill=mixc(color, (150, 150, 160), 0.35))
    d.polygon([(cx - 38 * s, cy), (cx + 38 * s, cy), (cx + 24 * s, cy + 12 * s),
               (cx - 24 * s, cy + 12 * s)], fill=mixc(color, (120, 125, 140), 0.25))

def open_book(d, img, cx, cy, w, t, page_glow=1.0, flip=0.0):
    h = w * 0.62
    paste_glow(img, cx, cy, w / 380, GLOW_WARM, 0.75 * page_glow)
    # covers
    d.polygon([(cx, cy - h * 0.42), (cx - w / 2, cy - h * 0.30), (cx - w / 2, cy + h * 0.46),
               (cx, cy + h * 0.34)], fill=(74, 38, 44))
    d.polygon([(cx, cy - h * 0.42), (cx + w / 2, cy - h * 0.30), (cx + w / 2, cy + h * 0.46),
               (cx, cy + h * 0.34)], fill=(92, 46, 52))
    # pages
    for sgn in (-1, 1):
        d.polygon([(cx, cy - h * 0.38), (cx + sgn * w * 0.46, cy - h * 0.26),
                   (cx + sgn * w * 0.46, cy + h * 0.40), (cx, cy + h * 0.28)],
                  fill=mixc((196, 178, 140), (255, 246, 220), page_glow))
    # text lines
    for sgn in (-1, 1):
        for i in range(7):
            yy = cy - h * 0.22 + i * h * 0.085
            x_a = cx + sgn * w * 0.06
            x_b = cx + sgn * w * (0.40 - (0.10 if i == 6 else 0))
            d.line([(x_a, yy + abs(x_a - cx) * 0.10), (x_b, yy + abs(x_b - cx) * 0.10)],
                   fill=(120, 104, 78), width=max(2, int(w * 0.006)))
    if flip > 0:  # a page mid-turn
        fx = math.cos(flip * math.pi) * w * 0.46
        d.polygon([(cx, cy - h * 0.38), (cx + fx, cy - h * 0.34 - math.sin(flip * math.pi) * h * 0.18),
                   (cx + fx, cy + h * 0.34), (cx, cy + h * 0.28)], fill=(252, 244, 222))

PARTICLES = [(random.uniform(0, W), random.uniform(0, H), random.uniform(1, 3.4),
              random.uniform(6, 26), random.uniform(0, 6.28)) for _ in range(170)]
def motes(d, t, color=(255, 220, 160), alpha=0.8, rise=1.0):
    for x, y, r, sp, ph in PARTICLES:
        yy = (y - t * sp * rise) % H
        xx = x + math.sin(t * 0.7 + ph) * 22
        v = int(200 * alpha * (0.5 + 0.5 * math.sin(t * 2 + ph)))
        c = tuple(int(min(255, col * v / 200)) for col in color)
        d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=c)

def shelves(d, img, t, zoom=1.0, warm=1.0):
    """Interior: towering shelves of glowing books, slow push-in."""
    rng = random.Random(42)
    horizon = 900
    for side in (-1, 1):
        for shelf in range(6):
            y = 120 + shelf * 138
            depth = 1.0
            x_start = 960 + side * 130 * zoom
            x_end = 960 + side * (1010 * zoom)
            d.line([(x_start, y + (horizon - y) * 0.06), (x_end, y - 60)], fill=(46, 30, 26), width=14)
            n = 26
            for i in range(n):
                f = i / n
                bx = lerp(x_start, x_end, f)
                bh = lerp(64, 150, f) * zoom
                bw = lerp(16, 44, f) * zoom
                by = lerp(y + (horizon - y) * 0.06, y - 60, f)
                hue = rng.choice([(146, 62, 58), (58, 96, 120), (70, 120, 92),
                                  (168, 124, 62), (96, 70, 130), (52, 70, 110)])
                glowb = rng.random()
                if glowb > 0.86:
                    hue = mixc(hue, (255, 214, 140), 0.75 * warm)
                d.rectangle([bx - bw / 2, by - bh, bx + bw / 2, by], fill=hue)
                d.line([(bx - bw / 2, by - bh * 0.82), (bx + bw / 2, by - bh * 0.82)],
                       fill=mixc(hue, (255, 240, 200), 0.5), width=3)
    # far arched window of sea-light
    paste_glow(img, 960, 470, 2.6, GLOW_COOL, 0.5)
    d.rounded_rectangle([830, 180, 1090, 760], radius=124, fill=(168, 205, 228))
    d.rounded_rectangle([852, 202, 1068, 760], radius=102, fill=(196, 226, 242))
    moon(img, d, 960, 330, 52, t)
    waves(d, t, 560, (90, 140, 175), amp=6, layers=4, spacing=34, width=3)
    d.line([(960, 190), (960, 760)], fill=(70, 52, 44), width=10)
    d.line([(838, 470), (1082, 470)], fill=(70, 52, 44), width=10)

# ---------------------------------------------------------------- scenes
def scene(t):
    """Return one 1920x1080 RGB frame at time t (seconds)."""
    if t < 10:  # 1 — the tide gives it back
        k = seg(t, 0, 10)
        img = vgrad(mixc((4, 8, 20), (10, 24, 48), k), mixc((8, 20, 40), (22, 52, 80), k))
        d = ImageDraw.Draw(img, "RGBA")
        stars(d, t, alpha=seg(t, 0.5, 3))
        moon(img, d, 1470, 210, 74, t)
        rise = seg(t, 2.5, 9.5)
        base = lerp(880, 760, rise)
        library(d, img, 960, base, lerp(430, 560, k), t, lit=seg(t, 3, 7))
        d.rectangle([0, 760, W, H], fill=(13, 34, 58))
        waves(d, t, 780, (110, 165, 200), amp=9, layers=6, spacing=44)
        # wet-sand foreground + Juno, small against the impossible
        d.polygon([(0, H), (0, 950), (700, 920), (1250, 960), (W, 930), (W, H)], fill=(10, 18, 32))
        girl(d, 520, 1025, 370, sway=math.sin(t * 0.8) * 0.4, t=t)
        for i in range(7):
            paper_boat(d, 220 + i * 240 + math.sin(t + i) * 8, 900 + (i % 3) * 26, 0.8, t=t + i)
        motes(d, t, alpha=0.35 * seg(t, 4, 8))
        fade = 1 - seg(t, 0, 1.6)
        if fade > 0: d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * fade)))

    elif t < 21:  # 2 — inside: shelves of almost-days
        lt = t - 10
        img = vgrad((26, 18, 30), (52, 34, 34)); d = ImageDraw.Draw(img, "RGBA")
        shelves(d, img, t, zoom=lerp(0.92, 1.10, seg(lt, 0, 11)))
        # floating pages drifting toward camera
        rng = random.Random(9)
        for i in range(14):
            px = (rng.uniform(150, 1770) + math.sin(t * 0.6 + i * 2.4) * 60)
            py = (rng.uniform(120, 860) + math.cos(t * 0.5 + i) * 40 - lt * 6) % 980 + 40
            s = rng.uniform(22, 58) * (0.7 + lt * 0.03)
            ang = math.sin(t * 0.9 + i * 1.7) * 0.5
            pts = []
            for dx, dy in [(-1, -0.7), (1, -0.7), (1, 0.7), (-1, 0.7)]:
                pts.append((px + (dx * math.cos(ang) - dy * math.sin(ang)) * s,
                            py + (dx * math.sin(ang) + dy * math.cos(ang)) * s * 0.8))
            d.polygon(pts, fill=(246, 238, 218, 215))
            d.line([pts[0], pts[1]], fill=(170, 150, 115, 200), width=2)
        girl(d, 960, 1055, 430, arm_up=seg(lt, 4, 8), t=t)
        motes(d, t, alpha=0.85)

    elif t < 36:  # 3 — one book opens: the unlived kitchen
        lt = t - 21
        warm = seg(lt, 1.5, 6)
        img = vgrad(mixc((20, 22, 44), (88, 52, 36), warm), mixc((30, 30, 54), (150, 92, 52), warm))
        d = ImageDraw.Draw(img, "RGBA")
        # sunlit window + curtains (the day that never happened)
        paste_glow(img, 960, 420, 4.2, GLOW_WARM, 0.8 * warm)
        d.rounded_rectangle([620, 110, 1300, 720], radius=24, fill=mixc((60, 70, 100), (255, 226, 168), warm))
        for i in range(9):  # light rays
            a = -0.9 + i * 0.22
            d.polygon([(960, 400), (960 + math.cos(a) * 900, 400 + math.sin(a) * 900),
                       (960 + math.cos(a + 0.07) * 900, 400 + math.sin(a + 0.07) * 900)],
                      fill=(255, 220, 150, int(26 * warm)))
        d.line([(960, 110), (960, 720)], fill=(110, 74, 48), width=12)
        d.line([(620, 415), (1300, 415)], fill=(110, 74, 48), width=12)
        # table, two silhouettes, steam from cups — a mother laughing
        d.rectangle([0, 800, W, H], fill=mixc((16, 18, 36), (84, 50, 36), warm))
        d.ellipse([560, 760, 1360, 860], fill=mixc((24, 26, 48), (120, 74, 46), warm))
        sil = mixc((10, 12, 28), (66, 38, 30), warm)
        girl(d, 610, 1015, 400, color=sil, sway=0.3, t=t)
        # mother, taller, head tilted back in laughter
        girl(d, 1320, 1020, 455, color=sil, sway=-0.5 + math.sin(t * 3.2) * 0.12, t=t)
        for cx in (880, 1040):
            d.rounded_rectangle([cx - 34, 742, cx + 34, 792], radius=10, fill=(240, 232, 218))
            for i in range(3):
                sx = cx - 16 + i * 16 + math.sin(t * 2.4 + i * 2 + cx) * 7
                d.arc([sx - 12, 668 - (t * 14 + i * 22) % 46, sx + 12, 724 - (t * 14 + i * 22) % 46],
                      200, 340, fill=(255, 248, 235, 170), width=4)
        # the book itself, foreground, pages turning on their own
        flip = (lt * 0.55) % 1.0 if lt > 3 else 0
        open_book(d, img, 960, 972, lerp(680, 860, seg(lt, 0, 5)), t, flip=flip)
        motes(d, t, alpha=0.7)
        if lt > 13.2:  # dissolve toward the clock
            d.rectangle([0, 0, W, H], fill=(6, 8, 20, int(200 * seg(lt, 13.2, 15))))

    elif t < 47:  # 4 — thirteen minutes; doors of other lives
        lt = t - 36
        img = vgrad((10, 14, 34), (26, 30, 58)); d = ImageDraw.Draw(img, "RGBA")
        stars(d, t, alpha=0.7)
        # portal doors, each a different unlived life
        doors = [((255, 170, 90), "the apology"), ((120, 210, 255), "the train"),
                 ((255, 130, 170), "the stage"), ((150, 255, 190), "the child"),
                 ((200, 170, 255), "the city")]
        for i, (c, _label) in enumerate(doors):
            cx = 300 + i * 330
            open_k = seg(lt, 1 + i * 1.4, 3.2 + i * 1.4)
            paste_glow(img, cx, 560, 1.5, GLOW_WARM, 0.35 * open_k)
            d.rounded_rectangle([cx - 105, 250, cx + 105, 880], radius=96, fill=(16, 20, 40))
            inner = mixc((24, 28, 52), c, open_k)
            d.rounded_rectangle([cx - 88, 268, cx + 88, 880], radius=80, fill=inner)
            # a life in silhouette inside each door
            if open_k > 0.4:
                girl(d, cx + math.sin(t + i * 2) * 8, 872, 300,
                     color=mixc(c, (20, 16, 30), 0.78), sway=math.sin(t * 1.3 + i), t=t + i)
            d.ellipse([cx + 58, 560, cx + 74, 576], fill=(240, 220, 170))
        d.rectangle([0, 880, W, H], fill=(8, 12, 28))
        waves(d, t, 905, (90, 140, 185), amp=6, layers=4, spacing=40)
        # the great clock: thirteen minutes, running out
        cx, cy, r = 960, 205, 118
        paste_glow(img, cx, cy, 1.5, GLOW_COOL, 0.6)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(238, 240, 238))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(30, 34, 54), width=10)
        for i in range(13):
            a = -math.pi / 2 + i * 2 * math.pi / 13
            d.line([(cx + math.cos(a) * (r - 26), cy + math.sin(a) * (r - 26)),
                    (cx + math.cos(a) * (r - 10), cy + math.sin(a) * (r - 10))],
                   fill=(190, 60, 60) if i == 0 else (40, 44, 66), width=6)
        frac = clamp(lt / 11)
        a = -math.pi / 2 + frac * 2 * math.pi * 0.92
        d.line([(cx, cy), (cx + math.cos(a) * (r - 34), cy + math.sin(a) * (r - 34))],
               fill=(190, 60, 60), width=9)
        d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=(30, 34, 54))
        motes(d, t, alpha=0.5)

    elif t < 63:  # 5 — her mother's book; the tide comes back in
        lt = t - 47
        img = vgrad((14, 20, 42), (34, 44, 72)); d = ImageDraw.Draw(img, "RGBA")
        shelves(d, img, t, zoom=1.16, warm=0.6)
        # one book, alone, glowing on a lectern
        paste_glow(img, 960, 620, 3.0, GLOW_WARM, 0.85)
        d.polygon([(880, 1080), (1040, 1080), (990, 760), (930, 760)], fill=(40, 28, 26))
        flip = (lt * 0.8) % 1.0 if lt < 9 else 0.0
        open_book(d, img, 960, 640, 860, t, flip=flip)
        # name appearing on the page, then the blank last page
        if lt < 9:
            f = font(SERIF_I, 64)
            txt = "Elena Marín"
            tw = d.textlength(txt, font=f)
            a = int(255 * seg(lt, 2, 4.5))
            d.text((960 - tw / 2, 520), txt, font=f, fill=(90, 60, 44, a))
            f2 = font(SERIF_I, 34)
            txt2 = "tomorrow"
            tw2 = d.textlength(txt2, font=f2)
            d.text((960 - tw2 / 2, 606), txt2, font=f2, fill=(150, 90, 70, a))
        else:
            f = font(SERIF_I, 40)
            txt = "— the last page is blank —"
            tw = d.textlength(txt, font=f)
            d.text((960 - tw / 2, 590), txt, font=f,
                   fill=(120, 96, 70, int(255 * seg(lt, 9.5, 11))))
        girl(d, 560, 1050, 360, arm_up=seg(lt, 5, 8) * (1 - seg(lt, 12, 15)), t=t)
        # water rising through the library
        wy = lerp(1078, 830, seg(lt, 8, 16))
        d.rectangle([0, wy, W, H], fill=(16, 44, 74, 215))
        waves(d, t, wy + 8, (140, 200, 235), amp=8, layers=4, spacing=42)
        for i in range(6):
            paper_boat(d, 240 + i * 300, wy + 30 + (i % 2) * 40, 0.9, t=t + i * 1.3)
        motes(d, t, alpha=0.6)

    elif t < 78:  # 6 — the run: trading today
        lt = t - 63
        img = vgrad((16, 26, 56), (70, 60, 84)); d = ImageDraw.Draw(img, "RGBA")
        stars(d, t, alpha=0.55)
        moon(img, d, 300, 190, 62, t)
        # storm sea, library behind, Juno running on the causeway of pages
        library(d, img, 1500, 700, 470, t, lit=0.95)
        d.rectangle([0, 700, W, H], fill=(14, 36, 62))
        waves(d, t * 1.5, 725, (130, 190, 225), amp=14, layers=7, spacing=48, width=4)
        # causeway of giant pages
        for i in range(9):
            px = 120 + i * 215 - (lt * 130) % 215
            py = 905 + math.sin(t * 2 + i) * 7
            d.polygon([(px, py), (px + 190, py - 14), (px + 205, py + 34), (px + 12, py + 46)],
                      fill=(238, 230, 210))
            for j in range(3):
                d.line([(px + 24, py + 6 + j * 12), (px + 168, py - 4 + j * 12)],
                       fill=(150, 132, 100), width=3)
        girl(d, 740, 918, 440, run=seg(lt, 0, 1.5), arm_up=0.55, t=t)
        # the book clutched / glowing in her hand
        paste_glow(img, 880, 660, 1.1, GLOW_WARM, 0.9)
        d.rounded_rectangle([838, 612, 922, 712], radius=8, fill=(92, 46, 52))
        d.rectangle([848, 622, 912, 702], fill=(255, 244, 216))
        # rain of pages
        rng = random.Random(3)
        for i in range(40):
            px = (rng.uniform(0, W) + lt * rng.uniform(60, 190)) % (W + 120) - 60
            py = (rng.uniform(0, H) + lt * rng.uniform(120, 300)) % H
            s = rng.uniform(10, 30)
            d.polygon([(px, py), (px + s, py + s * 0.3), (px + s * 0.8, py + s),
                       (px - s * 0.2, py + s * 0.7)], fill=(246, 238, 218, 200))
        motes(d, t, alpha=0.5)

    elif t < 94:  # 7 — the whale of pages; she writes
        lt = t - 78
        dawn = seg(lt, 6, 16)
        img = vgrad(mixc((12, 22, 50), (86, 74, 96), dawn),
                    mixc((24, 48, 80), (238, 170, 110), dawn))
        d = ImageDraw.Draw(img, "RGBA")
        stars(d, t, alpha=0.8 * (1 - dawn))
        # sun / moon low
        paste_glow(img, 1240, 725, 4.5, GLOW_WARM, 0.35 + 0.6 * dawn)
        d.ellipse([1160, 645, 1320, 805], fill=mixc((230, 236, 238), (255, 214, 150), dawn))
        # whale made of pages crossing the sky
        wx = lerp(-420, 1500, seg(lt, 0, 13))
        wy = 330 + math.sin(t * 0.7) * 26
        body = [(wx - 330, wy), (wx - 180, wy - 105), (wx + 60, wy - 128), (wx + 300, wy - 60),
                (wx + 380, wy + 6), (wx + 280, wy + 66), (wx + 40, wy + 96), (wx - 200, wy + 78)]
        d.polygon(body, fill=mixc((52, 72, 112), (110, 96, 128), dawn))
        d.line(body + [body[0]], fill=(205, 215, 235, 160), width=3)
        # tail fluke
        d.polygon([(wx - 320, wy), (wx - 470, wy - 110 + math.sin(t * 1.6) * 18),
                   (wx - 430, wy + 8), (wx - 480, wy + 105 - math.sin(t * 1.6) * 18)],
                  fill=mixc((52, 72, 112), (110, 96, 128), dawn))
        # page-lines across the whale + glowing eye
        for i in range(6):
            yy = wy - 78 + i * 30
            d.arc([wx - 300, yy - 40, wx + 330, yy + 70], 15, 165,
                  fill=(200, 190, 170, 120), width=3)
        paste_glow(img, wx + 300, wy - 8, 0.8, GLOW_SMALL, 0.95)
        d.ellipse([wx + 292, wy - 16, wx + 308, wy], fill=(255, 230, 170))
        # fin
        d.polygon([(wx + 40, wy + 80), (wx - 60, wy + 200 + math.sin(t * 1.6) * 14),
                   (wx + 130, wy + 96)], fill=mixc((20, 30, 56), (60, 54, 84), dawn))
        # sea + library far away, door open
        d.rectangle([0, 800, W, H], fill=mixc((13, 34, 58), (90, 84, 96), dawn))
        waves(d, t, 822, mixc((110, 165, 200), (255, 200, 150), dawn), amp=8, layers=5, spacing=44)
        library(d, img, 1620, 800, 330, t, lit=1.0)
        # Juno writing on the shore; ink becomes light
        girl(d, 620, 1030, 380, arm_up=0.25 + 0.1 * math.sin(t * 2), t=t)
        open_book(d, img, 800, 880, 430, t, page_glow=1.0)
        # ribbon of written words rising
        for i in range(46):
            f = i / 46
            px = 820 + f * 620 + math.sin(t * 1.8 + f * 9) * 46 * f
            py = 830 - f * 430 + math.cos(t * 1.4 + f * 7) * 26
            r = 3 + f * 5
            paste_glow(img, px, py, 0.22 + f * 0.3, GLOW_SMALL, 0.55 * seg(lt, 3, 7))
            d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 232, 180))
        for i in range(8):
            paper_boat(d, 180 + i * 230, 940 + (i % 3) * 34, 0.95, t=t + i)
        motes(d, t, alpha=0.75)

    else:  # 8 — title
        lt = t - 94
        img = vgrad((8, 14, 34), (20, 40, 68)); d = ImageDraw.Draw(img, "RGBA")
        stars(d, t, alpha=0.9)
        moon(img, d, 1610, 215, 70, t)
        library(d, img, 960, 800, 430, t, lit=seg(lt, 0.5, 3))
        d.rectangle([0, 800, W, H], fill=(12, 32, 56))
        waves(d, t, 824, (115, 170, 205), amp=8, layers=5, spacing=44)
        girl(d, 960, 1015, 215, t=t)
        a = int(255 * seg(lt, 1.2, 3.2))
        f = font(SERIF_B, 118)
        txt = "THE TIDE LIBRARY"
        tw = d.textlength(txt, font=f)
        d.text(((W - tw) / 2 + 3, 118), txt, font=f, fill=(0, 0, 0, int(a * 0.6)))
        d.text(((W - tw) / 2, 114), txt, font=f, fill=(250, 244, 228, a))
        f2 = font(SANS, 37)
        txt2 = "Some stories are written to be returned."
        tw2 = d.textlength(txt2, font=f2)
        d.text(((W - tw2) / 2, 262), txt2, font=f2, fill=(214, 226, 240, a))
        f3 = font(SANS, 30)
        txt3 = "A trailer for an original story  ·  Coming when the tide allows"
        tw3 = d.textlength(txt3, font=f3)
        d.text(((W - tw3) / 2, 950), txt3, font=f3,
               fill=(190, 205, 225, int(255 * seg(lt, 3.4, 5.2))))
        motes(d, t, alpha=0.8)
        if lt > 6.6:
            d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * seg(lt, 6.6, 8))))
    return img

# ---------------------------------------------------------------- overlays
_vig = None
def vignette(img):
    global _vig
    if _vig is None:
        y, x = np.mgrid[0:H, 0:W]
        d = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
        a = (np.clip(d - 0.72, 0, 1) ** 1.6 * 150).astype(np.uint8)
        _vig = Image.new("RGBA", (W, H), (0, 0, 0, 0)); _vig.putalpha(Image.fromarray(a))
    img.paste(_vig, (0, 0), _vig)

def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        trial = (cur + " " + w_).strip()
        if d.textlength(trial, font=f) <= maxw or not cur: cur = trial
        else: lines.append(cur); cur = w_
    if cur: lines.append(cur)
    return lines

VOICE_DUR = {}  # filled by audio build: line index -> seconds
def overlay(img, t):
    d = ImageDraw.Draw(img, "RGBA")
    vignette(img); d = ImageDraw.Draw(img, "RGBA")
    # trailer text cards
    for a, b, txt in CARDS:
        if a <= t < b:
            alpha = int(255 * min(seg(t, a, a + 0.7), 1 - seg(t, b - 0.7, b)))
            d.rectangle([0, 0, W, H], fill=(4, 6, 16, int(alpha * 0.82)))
            f = font(SERIF_B, 92)
            lines = txt.split("\n")
            for i, ln in enumerate(lines):
                tw = d.textlength(ln, font=f)
                d.text(((W - tw) / 2, 430 + i * 118), ln, font=f, fill=(250, 244, 228, alpha))
            d.line([(W / 2 - 130, 415), (W / 2 + 130, 415)], fill=(255, 205, 130, alpha), width=3)
    # burned-in English subtitles, synced to narration
    for idx, (start, _spk, line) in enumerate(LINES):
        dur = VOICE_DUR.get(idx, 4.0)
        if start - 0.15 <= t < start + dur + 0.45:
            f = font(SANS_B, 46)
            lines = wrap(d, line, f, 1380)
            bh = len(lines) * 60 + 34
            y0 = H - 118 - bh
            widths = [d.textlength(ln, font=f) for ln in lines]
            bw = max(widths) + 72
            d.rounded_rectangle([(W - bw) / 2, y0, (W + bw) / 2, y0 + bh],
                                radius=16, fill=(0, 0, 0, 168))
            for i, ln in enumerate(lines):
                d.text(((W - widths[i]) / 2, y0 + 18 + i * 60), ln, font=f,
                       fill=(255, 252, 244, 255))
            break
    # cinematic letterbox
    d.rectangle([0, 0, W, 54], fill=(0, 0, 0, 255))
    d.rectangle([0, H - 54, W, H], fill=(0, 0, 0, 255))
    return img

# ---------------------------------------------------------------- audio
def synth_voice(idx, speaker, line):
    path = os.path.join(HERE, f".voice{idx}.wav")
    voice = "slt" if speaker == "juno" else "kal"
    safe = line.replace("'", "").replace(":", " ").replace("...", ",")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                    "-i", f"flite=text='{safe}':voice={voice}", path], check=True)
    with wave.open(path) as wf:
        n, sr = wf.getnframes(), wf.getframerate()
        data = np.frombuffer(wf.readframes(n), dtype=np.int16).astype(np.float32) / 32768
    # resample 16k -> 44.1k (linear; fine for this voice)
    x_old = np.linspace(0, 1, len(data)); x_new = np.linspace(0, 1, int(len(data) * SR / sr))
    data = np.interp(x_new, x_old, data).astype(np.float32)
    if speaker == "mother":  # soften + lower presence, like a memory
        data = np.convolve(data, np.ones(24) / 24, mode="same") * 1.15
    os.remove(path)
    return data

def midi(m): return 440.0 * 2 ** ((m - 69) / 12)

def build_audio():
    n = int(DUR * SR)
    mix = np.zeros((n, 2), dtype=np.float32)
    t = np.arange(n) / SR
    # --- tide: filtered noise swells
    noise = np.random.randn(n).astype(np.float32)
    kernel = np.exp(-np.arange(4000) / 900); kernel /= kernel.sum()
    tide = np.convolve(noise, kernel, mode="same") * 6.0
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * t / 9.0 - 1.2)
    tide *= swell * (0.10 + 0.10 * np.clip((t - 60) / 18, 0, 1)) \
        * np.clip(t / 2.5, 0, 1) * np.clip((DUR - t) / 3, 0, 1)
    mix[:, 0] += tide * 0.9; mix[:, 1] += np.roll(tide, 3000) * 0.9
    # --- score: Am – F – C – G(add9) pads + piano-ish arpeggio, trailer swell
    chords = [[57, 60, 64, 71], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 66],
              [57, 60, 64, 71], [53, 57, 60, 65], [50, 57, 62, 65], [52, 59, 64, 68]]
    def env_note(length, attack=0.01, decay=2.6):
        tt = np.arange(int(length * SR)) / SR
        return (1 - np.exp(-tt / attack)) * np.exp(-tt / decay)
    section_gain = lambda s: (0.35 + 0.65 * np.clip((s - 8) / 30, 0, 1)) \
        * (1 + 0.55 * np.clip((s - 62) / 14, 0, 1)) * np.clip((100 - s) / 8, 0.25, 1)
    bar = 6.375  # 16 bars over the film
    for b in range(16):
        start = b * bar
        chord = chords[b % len(chords)]
        g = 0.16 * section_gain(start)
        # pad
        seg_n = int(bar * SR * 1.15)
        tt = np.arange(seg_n) / SR
        pad_env = np.minimum(tt / 1.6, 1) * np.exp(-tt / (bar * 1.5))
        for m in chord:
            f0 = midi(m - 12)
            tone = (np.sin(2 * np.pi * f0 * tt) + 0.4 * np.sin(2 * np.pi * f0 * 2.003 * tt)
                    + 0.18 * np.sin(2 * np.pi * f0 * 3.01 * tt)) * pad_env * g * 0.5
            i0 = int(start * SR); i1 = min(n, i0 + seg_n)
            mix[i0:i1, 0] += tone[:i1 - i0]; mix[i0:i1, 1] += tone[:i1 - i0] * 0.92
        # bass root
        f0 = midi(chord[0] - 24)
        tone = np.sin(2 * np.pi * f0 * tt) * pad_env * g * 0.9
        i0 = int(start * SR); i1 = min(n, i0 + seg_n)
        mix[i0:i1, 0] += tone[:i1 - i0]; mix[i0:i1, 1] += tone[:i1 - i0]
        # arpeggio (eighth notes, sparse early, denser later)
        steps = 8 if start < 40 else 16
        pattern = [0, 1, 2, 3, 2, 1, 2, 3, 0, 2, 1, 3, 2, 3, 1, 2]
        for s in range(steps):
            ns = start + s * bar / steps
            if ns > 96: continue
            m = chord[pattern[s % len(pattern)]] + 12
            ln = 1.9
            tt2 = np.arange(int(ln * SR)) / SR
            e = env_note(ln, decay=0.85)
            f0 = midi(m)
            tone = (np.sin(2 * np.pi * f0 * tt2) + 0.45 * np.sin(4 * np.pi * f0 * tt2)
                    + 0.16 * np.sin(6 * np.pi * f0 * tt2)) * e * g * 1.15
            pan = 0.5 + 0.34 * math.sin(s * 1.7 + b)
            i0 = int(ns * SR); i1 = min(n, i0 + len(tone))
            mix[i0:i1, 0] += tone[:i1 - i0] * (1 - pan * 0.55)
            mix[i0:i1, 1] += tone[:i1 - i0] * (0.45 + pan * 0.55)
    # --- trailer hits / clock ticks / page whooshes
    def hit(at, freq=48, gain=0.85, length=2.6):
        tt = np.arange(int(length * SR)) / SR
        tone = np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 2.2) * gain
        nz = np.random.randn(len(tt)).astype(np.float32)
        nz = np.convolve(nz, np.ones(160) / 160, mode="same") * np.exp(-tt * 6) * gain * 1.4
        i0 = int(at * SR); i1 = min(n, i0 + len(tt))
        mix[i0:i1, 0] += (tone + nz)[:i1 - i0]; mix[i0:i1, 1] += (tone + nz)[:i1 - i0]
    for at, f0, g in [(10, 55, 0.5), (36, 49, 0.7), (63, 44, 0.85), (72.4, 41, 1.0),
                      (78, 49, 0.7), (94, 55, 0.9)]:
        hit(at, f0, g)
    for i in range(13):  # clock ticks, accelerating feel
        at = 37.0 + i * 0.72
        tt = np.arange(int(0.07 * SR)) / SR
        tick = np.sin(2 * np.pi * (1900 if i % 2 else 1500) * tt) * np.exp(-tt * 90) * 0.16
        i0 = int(at * SR); mix[i0:i0 + len(tick), 0] += tick; mix[i0:i0 + len(tick), 1] += tick
    for at in (20.6, 35.6, 46.6, 62.6, 77.6, 93.6):  # whoosh transitions
        ln = 0.9; tt = np.arange(int(ln * SR)) / SR
        nz = np.random.randn(len(tt)).astype(np.float32)
        nz = np.convolve(nz, np.ones(90) / 90, mode="same")
        nz *= np.sin(np.pi * tt / ln) ** 2 * 0.55
        i0 = int(at * SR); i1 = min(n, i0 + len(nz))
        mix[i0:i1, 0] += nz[:i1 - i0]; mix[i0:i1, 1] += nz[:i1 - i0] * 0.9
    # --- narration with gentle echo, music ducked by static balance
    for idx, (start, spk, line) in enumerate(LINES):
        v = synth_voice(idx, spk, line)
        VOICE_DUR[idx] = len(v) / SR
        print(f"  line {idx+1:2d} @{start:5.1f}s dur {VOICE_DUR[idx]:.2f}s  {line[:52]}")
        gain = 0.92 if spk == "juno" else 0.85
        for delay, dg in [(0, 1.0), (0.16, 0.22), (0.33, 0.10)]:
            i0 = int((start + delay) * SR); i1 = min(n, i0 + len(v))
            if i1 > i0:
                mix[i0:i1, 0] += v[:i1 - i0] * gain * dg
                mix[i0:i1, 1] += v[:i1 - i0] * gain * dg
    # master: soft clip + fade
    mix *= np.clip(t / 0.8, 0, 1)[:, None] * np.clip((DUR - t) / 2.2, 0, 1)[:, None]
    mix = np.tanh(mix * 1.25) * 0.92
    path = os.path.join(HERE, ".audio.wav")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())
    return path

# ---------------------------------------------------------------- main
def main():
    print("Synthesizing narration + score...")
    audio = build_audio()
    print(f"Rendering {int(DUR*FPS)} frames at {W}x{H}...")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", audio, "-map", "0:v", "-map", "1:a",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
         "-crf", "18", "-preset", "medium", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-t", str(DUR), "-movflags", "+faststart", OUT],
        stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for fi in range(total):
        t = fi / FPS
        img = overlay(scene(t), t)
        if abs(t - 84.0) < 0.5 / FPS:
            img.save(POSTER, quality=90)
        proc.stdin.write(np.asarray(img, dtype=np.uint8).tobytes())
        if fi % (FPS * 10) == 0:
            print(f"  {t:5.1f}s / {DUR:.0f}s")
    proc.stdin.close(); proc.wait()
    os.remove(audio)
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed: {proc.returncode}")
    print("Done:", OUT)

if __name__ == "__main__":
    main()
