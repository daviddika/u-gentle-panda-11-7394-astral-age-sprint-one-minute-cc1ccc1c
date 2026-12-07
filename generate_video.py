#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic.

Generates video.mp4 (45 s, vertical 1080x1920, H.264 + AAC) for the make.fun
bounty u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.

Everything is original and procedural: nebula skies, chrome geometry, glowing
sigils and a hooded traveller are drawn with numpy + PIL from a fixed seed,
and the synth-pad soundtrack is synthesised with numpy. No borrowed clips,
art, music, logos or characters.

Deterministic: fixed seed, no timestamps in the output, ffmpeg runs with a
single thread and an empty creation_time, so re-running this script produces
a byte-identical video.

Render: frames are built at 540x960 (24 fps, 1080 frames, 8 shots of 135
frames) and upscaled to 1080x1920 by ffmpeg. Run: python3 generate_video.py
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SEED = 20261207
W, H = 540, 960
FPS = 24
DUR = 45
FRAMES = FPS * DUR            # 1080
SHOTS = 8
SHOT_LEN = FRAMES // SHOTS    # 135 frames per shot
SR = 44100

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.join(OUT_DIR, "video.mp4")
AUDIO = os.path.join(OUT_DIR, "audio.wav")

rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------- helpers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def add_glow(arr, cx, cy, sigma, color, strength):
    """Add a soft radial glow of `color` to float image array `arr`."""
    d2 = (XX - cx) ** 2 + (YY - cy) ** 2
    g = np.exp(-d2 / (2.0 * sigma * sigma)) * strength
    for c in range(3):
        arr[:, :, c] += g * color[c]


def vertical_gradient(top, mid, bottom):
    """Smooth three-stop vertical gradient, shape (H, W, 3) float."""
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)[None, None, :]
    mid_a = np.array(mid, dtype=np.float32)[None, None, :]
    bot_a = np.array(bottom, dtype=np.float32)[None, None, :]
    upper = top_a + (mid_a - top_a) * np.clip(t * 2.0, 0, 1)
    lower = mid_a + (bot_a - mid_a) * np.clip(t * 2.0 - 1.0, 0, 1)
    grad = np.where(t < 0.5, upper, lower)
    return np.repeat(grad, W, axis=1)


def star_layer(count, bright=1.0):
    """Return list of (x, y, r, brightness) fixed stars."""
    xs = rng.uniform(0, W, count)
    ys = rng.uniform(0, H * 0.82, count)
    rs = rng.uniform(0.5, 1.8, count)
    bs = rng.uniform(0.35, 1.0, count) * bright
    return list(zip(xs, ys, rs, bs))


def paint_stars(img, stars, twinkle_phase=0.0, frame=0):
    d = ImageDraw.Draw(img, "RGBA")
    for x, y, r, b in stars:
        tw = 0.75 + 0.25 * math.sin(frame * 0.11 + twinkle_phase + x * 0.05)
        v = int(255 * b * tw)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(v, v, min(255, v + 30), 255))
        if r > 1.4:  # sparkle cross on the brightest stars
            d.line([x - r * 3, y, x + r * 3, y], fill=(v, v, 255, 90), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=(v, v, 255, 90), width=1)
    return img


def nebula_bg(top, mid, bottom, blobs, stars):
    """Precompute a static nebula sky background as a uint8 numpy array."""
    arr = vertical_gradient(top, mid, bottom)
    for (cx, cy, sigma, color, strength) in blobs:
        add_glow(arr, cx, cy, sigma, color, strength)
    # faint horizontal aurora band
    band = np.exp(-((YY - H * 0.42) ** 2) / (2.0 * (H * 0.10) ** 2))
    arr[:, :, 0] += band * 18
    arr[:, :, 1] += band * 30
    arr[:, :, 2] += band * 42
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    paint_stars(img, stars)
    return np.asarray(img)


def chrome_strip(h, wdt):
    """Vertical chrome gradient with reflective bands, shape (h, wdt, 3)."""
    y = np.linspace(0, 1, h, dtype=np.float32)
    base = 90 + 90 * np.sin(y * 9.0) ** 2 + 60 * np.sin(y * 23.0 + 1.3) ** 2
    tint = np.stack([
        base * 0.85 + 40 * np.sin(y * 5.0),
        base * 0.95 + 20 * np.sin(y * 7.0 + 2.0),
        base * 1.15 + 60 * np.sin(y * 4.0 + 4.0),
    ], axis=1)
    tint = np.clip(tint, 20, 235)
    return np.repeat(tint[:, None, :], wdt, axis=1).astype(np.uint8)


def paste_masked(base, sprite, mask, xy):
    """Paste `sprite` (PIL image) onto `base` through an L-mode `mask`."""
    base.paste(sprite, xy, mask)


def radial_glow_sprite(size, color):
    """RGBA sprite: soft radial glow fading to transparent."""
    s = size
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    d = np.sqrt((xx - s / 2) ** 2 + (yy - s / 2) ** 2) / (s / 2)
    a = np.clip(1.0 - d, 0, 1) ** 2.2
    arr = np.zeros((s, s, 4), dtype=np.uint8)
    for c in range(3):
        arr[:, :, c] = color[c]
    arr[:, :, 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def sigil_sprite(size=360):
    """RGBA glowing sigil: concentric rings, spokes, triangles, rune dots."""
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = s // 2
    cyan = (130, 235, 255, 235)
    violet = (205, 150, 255, 220)
    gold = (255, 220, 150, 220)
    d.ellipse([c - 168, c - 168, c + 168, c + 168], outline=cyan, width=4)
    d.ellipse([c - 138, c - 138, c + 138, c + 138], outline=violet, width=2)
    d.ellipse([c - 96, c - 96, c + 96, c + 96], outline=cyan, width=3)
    for k in range(12):
        ang = k * math.pi / 6
        x1 = c + 100 * math.cos(ang)
        y1 = c + 100 * math.sin(ang)
        x2 = c + 134 * math.cos(ang)
        y2 = c + 134 * math.sin(ang)
        d.line([x1, y1, x2, y2], fill=gold, width=3)
    for k in range(8):
        ang = k * math.pi / 4 + math.pi / 8
        px = c + 152 * math.cos(ang)
        py = c + 152 * math.sin(ang)
        d.ellipse([px - 5, py - 5, px + 5, py + 5], fill=gold)
    # inner star of triangles
    for k in range(6):
        a1 = k * math.pi / 3
        a2 = a1 + math.pi / 3
        d.polygon([
            (c + 88 * math.cos(a1), c + 88 * math.sin(a1)),
            (c + 30 * math.cos(a1 + math.pi / 6), c + 30 * math.sin(a1 + math.pi / 6)),
            (c + 88 * math.cos(a2), c + 88 * math.sin(a2)),
        ], outline=violet, width=2)
    d.ellipse([c - 16, c - 16, c + 16, c + 16], outline=gold, width=3)
    d.ellipse([c - 5, c - 5, c + 5, c + 5], fill=gold)
    return img


def galaxy_sprite(size=720):
    """RGBA spiral galaxy: glowing core plus three dotted spiral arms."""
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    core = radial_glow_sprite(s, (255, 230, 200))
    img.alpha_composite(core)
    d = ImageDraw.Draw(img, "RGBA")
    c = s // 2
    arm_colors = [(190, 140, 255), (120, 220, 255), (255, 150, 210)]
    for arm in range(3):
        col = arm_colors[arm]
        for step in range(160):
            f = step / 160.0
            ang = arm * 2.094 + f * 4.6
            r = 26 + f * (s * 0.44)
            x = c + r * math.cos(ang)
            y = c + r * math.sin(ang) * 0.62
            rad = max(1.5, 9.0 * (1 - f) + 1.5)
            alpha = int(255 * (1 - f * 0.6))
            d.ellipse([x - rad, y - rad, x + rad, y + rad],
                      fill=(col[0], col[1], col[2], alpha))
    return img


def draw_traveller(d, cx, y, s, sway=0.0, arm_up=False, rim=(140, 240, 255)):
    """Hooded traveller silhouette: dark cloak, rim-lit edge, hood, shadow face.

    (cx, y) is the ground point under the figure; s is the scale.
    """
    hem = 36 + sway
    cloak = [
        (cx, y - 102 * s),
        (cx + 19 * s, y - 72 * s),
        (cx + 25 * s, y - 22 * s),
        (cx + hem * s, y + 42 * s),
        (cx - hem * s, y + 42 * s),
        (cx - 25 * s, y - 22 * s),
        (cx - 19 * s, y - 72 * s),
    ]
    # rim light: same shape shifted a few px, drawn first
    rim_shape = [(x + 3 * s, yy) for (x, yy) in cloak]
    d.polygon(rim_shape, fill=rim + (255,))
    d.polygon(cloak, fill=(7, 5, 16, 255))
    # hood
    d.ellipse([cx - 17 * s, y - 108 * s, cx + 17 * s, y - 76 * s],
              fill=(7, 5, 16, 255))
    d.arc([cx - 17 * s, y - 108 * s, cx + 17 * s, y - 76 * s],
          start=300, end=60, fill=rim + (255,), width=2)
    # face shadow with two faint star-eyes
    d.ellipse([cx - 9 * s, y - 100 * s, cx + 9 * s, y - 84 * s],
              fill=(2, 1, 6, 255))
    d.ellipse([cx - 5 * s, y - 96 * s, cx - 2 * s, y - 93 * s],
              fill=(190, 230, 255, 255))
    d.ellipse([cx + 2 * s, y - 96 * s, cx + 5 * s, y - 93 * s],
              fill=(190, 230, 255, 255))
    # left rim line along the cloak edge
    d.line([(cx - 19 * s, y - 72 * s), (cx - 25 * s, y - 22 * s),
            (cx - hem * s, y + 42 * s)], fill=(170, 120, 255, 200), width=2)
    if arm_up:
        d.line([(cx + 14 * s, y - 62 * s), (cx + 46 * s, y - 108 * s)],
               fill=(7, 5, 16, 255), width=7)
        d.line([(cx + 14 * s, y - 62 * s), (cx + 46 * s, y - 108 * s)],
               fill=rim + (255,), width=2)


def ridge_polygon(y_base, peaks):
    """Jagged ridge line across the bottom of the frame."""
    pts = [(0, H)]
    for x, y in peaks:
        pts.append((x, y))
    pts.append((W, H))
    pts.append((W, y_base + 260))
    pts.append((0, y_base + 260))
    return pts


# ---------------------------------------------------------------- backgrounds
STARS_MAIN = star_layer(240)
STARS_DEEP = star_layer(340, bright=0.85)

BG = {}
BG[0] = nebula_bg(
    (26, 8, 52), (74, 26, 110), (12, 30, 58),
    [(400, 210, 190, (150, 60, 200), 0.85),
     (120, 330, 150, (40, 180, 190), 0.6),
     (270, 700, 220, (200, 80, 140), 0.35)],
    STARS_MAIN)
BG[1] = nebula_bg(
    (30, 6, 60), (90, 20, 120), (16, 10, 44),
    [(150, 180, 170, (200, 60, 170), 0.8),
     (430, 420, 180, (60, 120, 220), 0.55),
     (270, 820, 200, (160, 60, 120), 0.3)],
    STARS_MAIN)
BG[2] = nebula_bg(
    (8, 6, 30), (30, 14, 70), (6, 8, 26),
    [(270, 430, 260, (90, 50, 170), 0.55),
     (90, 150, 120, (50, 140, 180), 0.4)],
    STARS_DEEP)
BG[3] = nebula_bg(
    (24, 10, 58), (70, 30, 118), (10, 26, 52),
    [(270, 300, 200, (140, 70, 210), 0.7),
     (470, 620, 170, (40, 170, 190), 0.5),
     (70, 640, 150, (200, 90, 150), 0.4)],
    STARS_MAIN)
BG[4] = nebula_bg(
    (10, 6, 34), (40, 16, 84), (6, 8, 24),
    [(270, 460, 240, (110, 60, 200), 0.6),
     (430, 200, 140, (60, 150, 200), 0.4)],
    STARS_DEEP)
BG[5] = nebula_bg(
    (34, 12, 66), (96, 30, 110), (18, 16, 50),
    [(270, 260, 190, (190, 80, 180), 0.7),
     (110, 620, 170, (50, 150, 190), 0.45)],
    STARS_MAIN)
BG[6] = nebula_bg(
    (20, 26, 64), (60, 60, 120), (10, 30, 54),
    [(270, 420, 210, (60, 200, 210), 0.75),
     (430, 180, 150, (170, 90, 220), 0.5)],
    STARS_MAIN)
# Shot 8 reuses shot 1's sky, dawn light is drawn per frame.
BG[7] = BG[0]

# ridge shapes shared by shots 1 and 8
RIDGE_PEAKS = [(0, 700), (70, 668), (150, 690), (230, 652), (310, 678),
               (390, 646), (470, 676), (540, 654)]
SIGIL = sigil_sprite()
GALAXY = galaxy_sprite()
GLOW_CYAN = radial_glow_sprite(320, (120, 220, 255))
GLOW_GOLD = radial_glow_sprite(320, (255, 210, 140))
GLOW_VIOLET = radial_glow_sprite(320, (190, 130, 255))
GLOW_WARM = radial_glow_sprite(420, (255, 190, 120))


def base_frame(shot):
    return Image.fromarray(BG[shot], "RGB").convert("RGBA")


def overlay(img):
    return ImageDraw.Draw(img, "RGBA")


# ---------------------------------------------------------------- shots
def shot1(img, t, f):
    """Ridge, hooded traveller, floating sigil under the nebula."""
    d = overlay(img)
    d.polygon(ridge_polygon(700, RIDGE_PEAKS), fill=(9, 6, 18, 255))
    glow = GLOW_VIOLET.resize((300, 300))
    img.alpha_composite(glow, (400 - 150, 330 - 150))
    sig = SIGIL.rotate(-t * 40, resample=Image.BICUBIC, center=(180, 180))
    sig = sig.resize((170, 170))
    img.alpha_composite(sig, (352, 330))
    d = overlay(img)
    sway = 3.0 * math.sin(t * math.pi * 2)
    draw_traveller(d, 190, 660, 1.15, sway=sway)
    # faint ground mist
    d.ellipse([80, 705, 300, 745], fill=(120, 90, 200, 16))
    return img


def shot2(img, t, f):
    """Chrome monolith reflecting the nebula."""
    d = overlay(img)
    mono = [(228, 130), (312, 130), (348, 830), (192, 830)]
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.polygon(mono, fill=255)
    strip = Image.fromarray(chrome_strip(H, W), "RGB")
    paste_masked(img, strip, mask, (0, 0))
    d = overlay(img)
    # nebula reflection bands across the chrome, clipped to the monolith
    for (y0, col, a) in [(260, (200, 70, 190), 70), (430, (70, 160, 220), 70),
                         (610, (230, 120, 170), 60)]:
        band_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(band_layer).rectangle([0, y0, W, y0 + 46],
                                             fill=col + (a,))
        alpha = band_layer.split()[3]
        alpha = Image.composite(alpha, Image.new("L", (W, H), 0), mask)
        band_layer.putalpha(alpha)
        img.alpha_composite(band_layer)
    d = overlay(img)
    d.line([(270, 130), (270, 830)], fill=(255, 255, 255, 90), width=2)
    glow = GLOW_CYAN.resize((420, 420))
    img.alpha_composite(glow, (270 - 210, 830 - 210))
    d = overlay(img)
    d.ellipse([150, 830, 390, 880], fill=(140, 200, 255, 40))
    # small sigil crowning the monolith
    sig = SIGIL.rotate(t * 30, resample=Image.BICUBIC, center=(180, 180))
    sig = sig.resize((110, 110))
    img.alpha_composite(sig, (215, 30))
    return img


def shot3(img, t, f):
    """Ring of glowing sigils rotating over the starfield."""
    pulse = 1.0 + 0.08 * math.sin(t * math.pi * 4)
    big = int(430 * pulse)
    sig = SIGIL.rotate(-t * 90, resample=Image.BICUBIC, center=(180, 180))
    sig = sig.resize((big, big))
    img.alpha_composite(GLOW_VIOLET.resize((520, 520)), (270 - 260, 430 - 260))
    img.alpha_composite(sig, (270 - big // 2, 430 - big // 2))
    # three small sigils orbiting the ring
    for k in range(3):
        ang = t * math.pi * 2 + k * 2.094
        ox = int(270 + 210 * math.cos(ang))
        oy = int(430 + 150 * math.sin(ang))
        small = SIGIL.rotate(t * 120 + k * 40, resample=Image.BICUBIC,
                             center=(180, 180)).resize((84, 84))
        img.alpha_composite(small, (ox - 42, oy - 42))
    d = overlay(img)
    d.ellipse([270 - 26, 430 - 26, 270 + 26, 430 + 26],
              fill=(255, 230, 170, 255))
    return img


def shot4(img, t, f):
    """Traveller crossing a bridge of light between chrome spires."""
    d = overlay(img)
    # chrome spires left and right
    for (x0, x1, top) in [(30, 110, 300), (430, 510, 260)]:
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).polygon([(x0, 960), ((x0 + x1) // 2, top),
                                      (x1, 960)], fill=255)
        strip = Image.fromarray(chrome_strip(H, W), "RGB")
        paste_masked(img, strip, mask, (0, 0))
        d = overlay(img)
        d.polygon([(x0, 960), ((x0 + x1) // 2, top), (x1, 960)],
                  outline=(190, 220, 255, 200), width=2)
    # bridge of light: arc from lower left to mid right
    pts = []
    for i in range(41):
        u = i / 40.0
        x = 60 + u * 420
        y = 830 - 260 * math.sin(u * math.pi) * 0.9 - u * 60
        pts.append((x, y))
    d = overlay(img)
    for wdt, col in [(26, (90, 200, 255, 40)), (12, (140, 225, 255, 120)),
                     (5, (235, 250, 255, 255))]:
        d.line(pts, fill=col, width=wdt, joint="curve")
    # traveller walking the arc
    u = 0.12 + 0.76 * t
    tx = 60 + u * 420
    ty = 830 - 260 * math.sin(u * math.pi) * 0.9 - u * 60
    sway = 4.0 * math.sin(t * math.pi * 10)
    img.alpha_composite(GLOW_CYAN.resize((180, 180)),
                        (int(tx) - 90, int(ty) - 90))
    d = overlay(img)
    draw_traveller(d, tx, ty + 40, 0.9, sway=sway)
    return img


def shot5(img, t, f):
    """Nebula vortex: galaxy spiral with chrome rings."""
    gal = GALAXY.rotate(-t * 36, resample=Image.BICUBIC, center=(360, 360))
    img.alpha_composite(gal, (270 - 360, 460 - 360))
    # chrome rings, tilted by rotation
    for (size, ang, col) in [(560, t * 24, (200, 225, 255, 200)),
                             (660, -t * 16, (170, 140, 255, 170))]:
        ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        rd = ImageDraw.Draw(ring)
        rd.ellipse([20, size // 2 - 70, size - 20, size // 2 + 70],
                   outline=col, width=6)
        ring = ring.rotate(ang, resample=Image.BICUBIC, center=(size // 2, size // 2))
        img.alpha_composite(ring, (270 - size // 2, 460 - size // 2))
    d = overlay(img)
    d.ellipse([250, 440, 290, 480], fill=(255, 240, 200, 255))
    return img


def shot6(img, t, f):
    """Chrome pyramid temple with a sigil gate."""
    d = overlay(img)
    apex = (270, 360)
    # left facet (bright chrome) and right facet (deep violet)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon([apex, (70, 830), (270, 830)], fill=255)
    strip = Image.fromarray(chrome_strip(H, W), "RGB")
    paste_masked(img, strip, mask, (0, 0))
    d = overlay(img)
    d.polygon([apex, (470, 830), (270, 830)], fill=(58, 44, 108, 255))
    d.polygon([apex, (70, 830), (470, 830)], outline=(210, 235, 255, 230), width=3)
    d.line([apex, (270, 830)], fill=(255, 255, 255, 120), width=2)
    # sigil gate glowing in the pyramid's heart
    pulse = 1.0 + 0.10 * math.sin(t * math.pi * 4)
    gw = int(200 * pulse)
    img.alpha_composite(GLOW_GOLD.resize((gw * 2, gw * 2)),
                        (270 - gw, 640 - gw))
    sig = SIGIL.rotate(t * 25, resample=Image.BICUBIC, center=(180, 180))
    sig = sig.resize((150, 150))
    img.alpha_composite(sig, (195, 585))
    d = overlay(img)
    # light rays from the gate
    for dx in (-90, -45, 45, 90):
        d.polygon([(270, 660), (270 + dx - 12, 830), (270 + dx + 12, 830)],
                  fill=(255, 220, 150, 28))
    d.polygon([(70, 830), (470, 830), (540, 960), (0, 960)],
              fill=(12, 8, 24, 255))
    return img


def shot7(img, t, f):
    """Traveller reaching toward a bright portal, cloak billowing."""
    pulse = 1.0 + 0.12 * math.sin(t * math.pi * 4)
    pw, ph = int(300 * pulse), int(430 * pulse)
    img.alpha_composite(GLOW_CYAN.resize((560, 560)), (270 - 280, 400 - 280))
    d = overlay(img)
    # portal: layered bright ellipses
    for (rw, rh, col) in [(150, 215, (90, 190, 255, 90)),
                          (110, 165, (150, 220, 255, 160)),
                          (72, 118, (235, 250, 255, 255))]:
        d.ellipse([270 - rw, 400 - rh, 270 + rw, 400 + rh], fill=col)
    # portal rim sigil ring
    ring = Image.new("RGBA", (340, 480), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([10, 10, 330, 470],
                                 outline=(160, 235, 255, 220), width=4)
    img.alpha_composite(ring, (100, 160))
    # traveller below, arm raised
    sway = 7.0 * math.sin(t * math.pi * 6)
    draw_traveller(d, 270, 760, 1.15, sway=sway, arm_up=True)
    # sparks rising toward the portal
    for k in range(14):
        ph_k = (k * 0.37 + t * 0.9) % 1.0
        sx = 270 + 90 * math.sin(k * 2.4) * (1 - ph_k)
        sy = 720 - ph_k * 320
        v = int(255 * (1 - ph_k))
        d.ellipse([sx - 2, sy - 2, sx + 2, sy + 2],
                  fill=(v, min(255, v + 20), 255, 255))
    return img


def shot8(img, t, f):
    """The traveller remembered: same ridge, portal open, dawn light."""
    d = overlay(img)
    # dawn band on the horizon
    dawn = Image.new("RGBA", (W, 320), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dawn)
    for i in range(40):
        a = int(120 * (1 - i / 40.0) ** 1.6)
        dd.rectangle([0, 200 + i * 3, W, 203 + i * 3],
                     fill=(255, 170, 110, a))
    img.alpha_composite(dawn, (0, 480))
    img.alpha_composite(GLOW_WARM.resize((640, 640)), (270 - 320, 560 - 320))
    # open portal above the ridge
    d = overlay(img)
    for (rw, rh, col) in [(120, 150, (255, 180, 120, 110)),
                          (80, 105, (255, 220, 160, 200)),
                          (48, 68, (255, 245, 220, 255))]:
        d.ellipse([270 - rw, 560 - rh, 270 + rw, 560 + rh], fill=col)
    d.polygon(ridge_polygon(700, RIDGE_PEAKS), fill=(9, 6, 18, 255))
    # sigil hovering above the traveller, dawn-lit
    sig = SIGIL.rotate(-t * 30, resample=Image.BICUBIC, center=(180, 180))
    sig = sig.resize((150, 150))
    img.alpha_composite(sig, (125, 380))
    d = overlay(img)
    sway = 3.0 * math.sin(t * math.pi * 2)
    draw_traveller(d, 200, 660, 1.05, sway=sway, rim=(255, 200, 140))
    return img


SHOTS_FN = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]


# ---------------------------------------------------------------- audio
CHORDS = [
    [110.00, 164.81, 196.00, 246.94, 261.63],   # Am9
    [87.31, 110.00, 130.81, 164.81, 196.00],   # Fmaj7
    [130.81, 164.81, 196.00, 246.94, 293.66],  # Cmaj7
    [98.00, 123.47, 146.83, 164.81, 220.00],   # G6
]
SHIMMER = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]


def make_audio():
    n = SR * DUR
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    chord_len = DUR / len(CHORDS)
    for ci, chord in enumerate(CHORDS):
        start = ci * chord_len
        seg = np.clip((t - start) / chord_len, 0, 1)
        env = np.minimum(1.0, seg / 0.12) * np.minimum(1.0, (1 - seg) / 0.15)
        env = np.clip(env, 0, 1)
        for fq in chord:
            det = 1.003
            sig += 0.16 * env * np.sin(2 * np.pi * fq * t)
            sig += 0.10 * env * np.sin(2 * np.pi * fq * det * t)
            sig += 0.05 * env * np.sin(2 * np.pi * fq * 2.0 * t)
    # slow breathing tremolo over the whole pad
    sig *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.07 * t)
    # shimmering high plucks, fixed schedule from the seeded rng
    arp_rng = np.random.default_rng(SEED + 1)
    for k in range(26):
        at = arp_rng.uniform(1.0, DUR - 3.0)
        fq = SHIMMER[int(arp_rng.integers(0, len(SHIMMER)))]
        idx = t >= at
        decay = np.exp(-(t - at) * 1.4) * idx
        sig += 0.05 * decay * np.sin(2 * np.pi * fq * t)
    # master fade in/out
    fade = np.minimum(1.0, t / 2.0) * np.minimum(1.0, (DUR - t) / 2.0)
    sig *= fade
    sig /= np.max(np.abs(sig)) + 1e-9
    sig *= 0.6
    stereo = np.stack([sig, sig], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(AUDIO, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print("audio:", AUDIO, os.path.getsize(AUDIO), "bytes")


# ---------------------------------------------------------------- render
def main():
    make_audio()
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "pipe:0",
        "-i", AUDIO,
        "-map", "0:v", "-map", "1:a",
        "-vf", "scale=1080:1920:flags=lanczos",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-preset", "medium", "-crf", "20", "-threads", "1",
        "-c:a", "aac", "-b:a", "128k",
        "-metadata", "creation_time=",
        "-movflags", "+faststart",
        "-t", str(DUR),
        VIDEO,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(FRAMES):
        shot = f // SHOT_LEN
        t = (f % SHOT_LEN) / SHOT_LEN
        img = base_frame(shot)
        img = SHOTS_FN[shot](img, t, f)
        proc.stdin.write(img.convert("RGB").tobytes())
        if f % 120 == 0:
            print(f"frame {f}/{FRAMES} shot {shot + 1}", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        print("ffmpeg failed with code", rc, file=sys.stderr)
        sys.exit(1)
    os.remove(AUDIO)
    print("video:", VIDEO, os.path.getsize(VIDEO), "bytes")


if __name__ == "__main__":
    main()
