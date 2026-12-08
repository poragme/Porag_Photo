#!/usr/bin/env python3
"""Generate the Porag Photo built-in asset library.

Creates high-resolution sample photos, textures, overlays and backgrounds
(procedurally, with NumPy + Pillow), copies fonts, and writes filter
presets / LUT files. The generated assets ship inside the .deb package;
they are intentionally NOT committed to git (run this script to rebuild).

Usage: python3 tools/generate_assets.py [output_dir]   (default: ./assets)
"""
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

rng = np.random.default_rng(20261208)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

W, H = 4000, 3000


def save_jpg(arr, path, q=95):
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path, quality=q)


def save_png(arr, path):
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(
        path, compress_level=4)


def gradient(w, h, top, bottom):
    t = np.linspace(0, 1, h)[:, None, None]
    top = np.array(top, float)[None, None, :]
    bottom = np.array(bottom, float)[None, None, :]
    return np.repeat((top * (1 - t) + bottom * t), w, axis=1)


def noise(w, h, scale=1.0, base=0.0):
    return rng.normal(0, scale, (h, w, 1)) + base


def fbm(w, h, octaves=5, seed=None):
    r = rng if seed is None else np.random.default_rng(seed)
    out = np.zeros((h, w), float)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        sw, sh = max(2, w >> (o + 2)), max(2, h >> (o + 2))
        layer = np.array(Image.fromarray(
            (r.random((sh, sw)) * 255).astype(np.uint8)).resize((w, h),
            Image.BILINEAR), float) / 255.0
        out += layer * amp
        total += amp
        amp *= 0.55
    return out / total


def grain(arr, amount=9):
    return arr + rng.normal(0, amount, arr.shape[:2])[..., None]


# ---------------------------------------------------------------- photos ---
def photo_landscape():
    img = gradient(W, H, (70, 130, 200), (180, 210, 235))
    hills = fbm(W, H, 4, 11)
    yy = np.linspace(0, 1, H)[:, None]
    mask = (hills * 0.35 + yy * 0.9 > 0.78).astype(float)[..., None]
    green = np.zeros_like(img); green[:] = (58, 120, 55)
    img = img * (1 - mask) + (green + noise(W, H, 14)) * mask
    sun = np.zeros((H, W, 1))
    ys, xs = np.mgrid[0:H, 0:W]
    d = np.sqrt((xs - 3150) ** 2 + (ys - 520) ** 2)
    sun = np.clip(1 - d / 420, 0, 1)[..., None]
    img += sun * np.array([255, 225, 150]) * 0.9
    return grain(img)


def photo_sunset():
    img = gradient(W, H, (48, 32, 92), (255, 128, 54))
    ys, xs = np.mgrid[0:H, 0:W]
    d = np.sqrt((xs - 2000) ** 2 + (ys - 1750) ** 2)
    glow = np.clip(1 - d / 1500, 0, 1)[..., None]
    img += glow * np.array([255, 170, 80]) * 0.8
    sea = np.clip((ys - 1900) / 1100, 0, 1)[..., None]
    img = img * (1 - sea * 0.55) + sea * np.array([120, 50, 70])
    img += noise(W, H, 7) * (0.4 + sea)
    return grain(img)


def photo_mountains():
    img = gradient(W, H, (96, 140, 190), (205, 225, 240))
    for i, seed in enumerate((21, 22, 23)):
        ridge = fbm(W, H, 5, seed)
        yy = np.linspace(0, 1, H)[:, None]
        line = 0.34 + i * 0.17
        m = (yy > line + (ridge - 0.5) * 0.24).astype(float)[..., None]
        shade = 88 + i * 34
        col = np.zeros_like(img)
        col[:] = (shade * 0.72, shade * 0.85, shade + 18)
        snow = np.clip((ridge - 0.62) * 5, 0, 1)[..., None] * m
        col = col * (1 - snow) + np.array([245, 248, 252]) * snow
        img = img * (1 - m) + (col + noise(W, H, 11)) * m
    return grain(img)


def photo_beach():
    img = gradient(W, H, (90, 165, 220), (170, 220, 240))
    ys = np.mgrid[0:H, 0:W][0]
    sea = np.clip((ys - 1200) / 700, 0, 1)[..., None]
    img = img * (1 - sea) + sea * np.array([30, 130, 165])
    foam = (np.sin(ys / 26.0 + fbm(W, H, 3, 31) * 9) > 0.86).astype(float)[..., None]
    img += foam * sea * 190
    sand = np.clip((ys - 2250) / 750, 0, 1)[..., None]
    img = img * (1 - sand) + sand * (np.array([232, 203, 150]) + noise(W, H, 13))
    return grain(img)


def photo_forest():
    img = gradient(W, H, (30, 70, 38), (24, 48, 26))
    tex = fbm(W, H, 6, 41)[..., None]
    img = img * (0.55 + tex * 0.8) + noise(W, H, 16)
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(pil)
    for x in range(60, W, 170):
        hgt = int(900 + rng.random() * 700)
        dr.rectangle([x, H - hgt, x + 42, H], fill=(52, 36, 22))
        for r in range(320, 60, -46):
            dr.ellipse([x + 21 - r, H - hgt - r // 2, x + 21 + r,
                        H - hgt + r // 2], fill=(34, 92, 40))
    return grain(np.array(pil, float))


def photo_city():
    img = gradient(W, H, (40, 48, 84), (120, 110, 130))
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(pil)
    x = -40
    while x < W:
        bw = int(180 + rng.random() * 320)
        bh = int(900 + rng.random() * 1700)
        tone = int(38 + rng.random() * 40)
        dr.rectangle([x, H - bh, x + bw, H], fill=(tone, tone + 4, tone + 14))
        for wy in range(H - bh + 46, H - 60, 74):
            for wx in range(x + 26, x + bw - 30, 56):
                if rng.random() > 0.45:
                    dr.rectangle([wx, wy, wx + 26, wy + 36],
                                 fill=(255, 214, 130))
        x += bw + int(14 + rng.random() * 40)
    return grain(np.array(pil, float), 6)


def photo_night():
    img = gradient(W, H, (6, 8, 26), (16, 22, 52))
    ys, xs = np.mgrid[0:H, 0:W]
    stars = (rng.random((H, W)) > 0.9992).astype(float)[..., None]
    img += stars * 235
    d = np.sqrt((xs - 820) ** 2 + (ys - 620) ** 2)
    moon = np.clip(1 - d / 190, 0, 1)[..., None]
    img += moon * np.array([235, 238, 225])
    img += np.clip(1 - d / 900, 0, 1)[..., None] * 42
    return grain(img, 5)


def photo_desert():
    img = gradient(W, H, (120, 170, 215), (235, 205, 150))
    dune = fbm(W, H, 4, 51)
    yy = np.linspace(0, 1, H)[:, None]
    m = np.clip((yy - 0.42 + (dune - 0.5) * 0.2) * 6, 0, 1)[..., None]
    sand = np.array([226, 188, 122]) + dune[..., None] * 42 + noise(W, H, 10)
    img = img * (1 - m) + sand * m
    return grain(img)


def photo_lake():
    img = photo_mountains()
    flip = img[::-1].copy()
    ys = np.mgrid[0:H, 0:W][0]
    m = np.clip((ys - 1750) / 1250, 0, 1)[..., None]
    ripple = np.sin(ys / 7.0 + fbm(W, H, 3, 61) * 14)[..., None] * 9
    img = img * (1 - m) + (flip * 0.82 + ripple + np.array([8, 18, 26])) * m
    return grain(img)


def photo_flowers():
    img = gradient(W, H, (52, 110, 48), (30, 78, 34))
    img = img * (0.6 + fbm(W, H, 5, 71)[..., None] * 0.7) + noise(W, H, 13)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(pil)
    cols = [(238, 92, 120), (250, 200, 60), (240, 240, 245), (200, 110, 230),
            (250, 130, 70)]
    for _ in range(340):
        cx, cy = int(rng.random() * W), int(H * 0.35 + rng.random() * H * 0.62)
        r = int(16 + rng.random() * 40)
        c = cols[int(rng.random() * len(cols))]
        for a in range(6):
            ang = a * 3.14159 / 3
            dr.ellipse([cx + np.cos(ang) * r - r * 0.55, cy + np.sin(ang) * r - r * 0.55,
                        cx + np.cos(ang) * r + r * 0.55, cy + np.sin(ang) * r + r * 0.55],
                       fill=c)
        dr.ellipse([cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3],
                   fill=(255, 224, 92))
    return grain(np.array(pil, float), 6)


def photo_portrait_bg():
    img = gradient(W, H, (96, 84, 110), (52, 44, 66))
    ys, xs = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xs - 2000) / 1500) ** 2 + ((ys - 1400) / 1500) ** 2)
    img += np.clip(1 - d, 0, 1)[..., None] * np.array([70, 62, 84])
    img += fbm(W, H, 5, 81)[..., None] * 26 + noise(W, H, 8)
    return grain(img)


def photo_food_flatlay():
    img = np.zeros((H, W, 3)); img[:] = (104, 74, 50)
    img += fbm(W, H, 5, 91)[..., None] * 30 + noise(W, H, 10)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(pil)
    dr.ellipse([1150, 750, 2850, 2450], fill=(238, 234, 226))
    dr.ellipse([1330, 930, 2670, 2270], fill=(214, 120, 62))
    dr.ellipse([1500, 1100, 2500, 2100], fill=(238, 176, 92))
    for _ in range(120):
        a = rng.random() * 6.283
        rr = rng.random() * 420
        x, y = 2000 + np.cos(a) * rr, 1600 + np.sin(a) * rr
        dr.ellipse([x - 16, y - 16, x + 16, y + 16], fill=(96, 142, 60))
    return grain(np.array(pil, float), 6)


def photo_abstract():
    x = np.linspace(0, 6.28, W)[None, :]
    y = np.linspace(0, 6.28, H)[:, None]
    f = fbm(W, H, 5, 101)
    img = np.zeros((H, W, 3))
    img[..., 0] = 128 + 110 * np.sin(x * 2 + f * 9)
    img[..., 1] = 110 + 100 * np.sin(y * 1.6 + f * 7 + 2)
    img[..., 2] = 150 + 95 * np.cos((x + y) + f * 8)
    return grain(img, 6)


def photo_street():
    img = gradient(W, H, (150, 155, 165), (96, 92, 88))
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(pil)
    for side, x0 in ((0, 0), (1, W)):
        for i in range(6):
            bw = 430
            bh = int(1300 + rng.random() * 1300)
            x = x0 - bw + i * 96 if side == 0 else x0 - i * 96
            tone = int(80 + rng.random() * 60)
            dr.rectangle([x, H - 900 - bh, x + bw, H - 900],
                         fill=(tone, tone, tone + 8))
    dr.polygon([(700, H), (1500, 1900), (2500, 1900), (3300, H)],
               fill=(58, 56, 54))
    for t in np.linspace(0, 1, 9):
        y = 1980 + t * 980
        wdt = 26 + t * 130
        dr.rectangle([2000 - wdt / 2, y, 2000 + wdt / 2, y + 26 + t * 60],
                     fill=(232, 226, 205))
    return grain(np.array(pil, float), 7)


PHOTOS = [
    ("sample_landscape.jpg", photo_landscape),
    ("sample_sunset_beach.jpg", photo_sunset),
    ("sample_mountains.jpg", photo_mountains),
    ("sample_beach.jpg", photo_beach),
    ("sample_forest.jpg", photo_forest),
    ("sample_city_night.jpg", photo_city),
    ("sample_night_sky.jpg", photo_night),
    ("sample_desert.jpg", photo_desert),
    ("sample_lake_reflection.jpg", photo_lake),
    ("sample_flower_garden.jpg", photo_flowers),
    ("sample_studio_backdrop.jpg", photo_portrait_bg),
    ("sample_food_flatlay.jpg", photo_food_flatlay),
    ("sample_abstract_art.jpg", photo_abstract),
    ("sample_street.jpg", photo_street),
]

# -------------------------------------------------------------- textures ---
def tex_base(c1, c2, seed, rough=16):
    f = fbm(W, H, 6, seed)[..., None]
    img = np.array(c1, float) * (1 - f) + np.array(c2, float) * f
    return img + noise(W, H, rough)


def texture_wood():
    img = tex_base((122, 82, 44), (168, 118, 66), 201, 10)
    xs = np.mgrid[0:H, 0:W][1]
    rings = np.sin(xs / 46.0 + fbm(W, H, 3, 202) * 22)[..., None]
    return img + rings * 16


def texture_marble():
    img = tex_base((228, 228, 232), (198, 200, 208), 211, 5)
    f = fbm(W, H, 5, 212)
    vein = np.clip(1 - np.abs(np.sin((f * 6 + np.linspace(0, 3, W)[None, :]) * 3.14)) * 6, 0, 1)
    return img - vein[..., None] * 92


def texture_stone():
    return tex_base((104, 102, 98), (150, 148, 142), 221, 22)


def texture_fabric():
    img = tex_base((88, 96, 128), (120, 130, 160), 231, 7)
    ys, xs = np.mgrid[0:H, 0:W]
    weave = ((xs % 6 < 3).astype(float) + (ys % 6 < 3).astype(float))[..., None]
    return img + weave * 7


def texture_metal():
    img = tex_base((140, 144, 150), (178, 182, 188), 241, 6)
    ys = np.mgrid[0:H, 0:W][0]
    return img + np.sin(ys / 2.4)[..., None] * 5


def texture_paper():
    return tex_base((236, 230, 216), (222, 214, 196), 251, 6)


def texture_leather():
    img = tex_base((96, 58, 34), (128, 82, 48), 261, 9)
    cells = fbm(W, H, 7, 262)
    return img + np.clip((cells - 0.52) * 260, -26, 26)[..., None]


def texture_brick():
    img = tex_base((150, 74, 56), (176, 96, 74), 271, 13)
    ys, xs = np.mgrid[0:H, 0:W]
    row = (ys // 150) % 2
    mortar = (((ys % 150) < 12) | (((xs + row * 260) % 520) < 12)).astype(float)[..., None]
    return img * (1 - mortar * 0.55) + mortar * np.array([196, 188, 176])


def texture_sand():
    return tex_base((222, 192, 132), (240, 214, 160), 281, 20)


def texture_water():
    img = tex_base((28, 96, 140), (52, 140, 182), 291, 7)
    ys = np.mgrid[0:H, 0:W][0]
    return img + np.sin(ys / 13.0 + fbm(W, H, 3, 292) * 12)[..., None] * 15


def texture_clouds():
    f = fbm(W, H, 7, 301)
    img = np.array([104, 152, 205]) + (f[..., None] ** 1.4) * np.array([150, 140, 128])
    return img + noise(W, H, 5)


def texture_rust():
    img = tex_base((110, 62, 34), (158, 92, 44), 311, 18)
    spots = (fbm(W, H, 6, 312) > 0.58).astype(float)[..., None]
    return img * (1 - spots * 0.4) + spots * np.array([84, 46, 30])


def texture_granite():
    img = tex_base((96, 96, 102), (138, 138, 146), 321, 15)
    sparkle = (rng.random((H, W)) > 0.997).astype(float)[..., None]
    return img + sparkle * 120


def texture_canvas():
    img = tex_base((210, 202, 186), (228, 220, 204), 331, 6)
    ys, xs = np.mgrid[0:H, 0:W]
    weave = ((xs % 4 < 2).astype(float) - (ys % 4 < 2).astype(float))[..., None]
    return img + weave * 5


def texture_denim():
    img = tex_base((44, 64, 110), (66, 92, 142), 341, 8)
    ys, xs = np.mgrid[0:H, 0:W]
    diag = np.sin((xs + ys) / 3.4)[..., None]
    return img + diag * 6


def texture_carbon():
    img = np.zeros((H, W, 3)); img[:] = (34, 34, 38)
    ys, xs = np.mgrid[0:H, 0:W]
    cell = (((xs // 26) + (ys // 26)) % 2).astype(float)[..., None]
    img += cell * 22 + noise(W, H, 5)
    return img


TEXTURES = [
    ("texture_wood.jpg", texture_wood),
    ("texture_marble.png", texture_marble),
    ("texture_stone.jpg", texture_stone),
    ("texture_fabric.jpg", texture_fabric),
    ("texture_brushed_metal.jpg", texture_metal),
    ("texture_paper.png", texture_paper),
    ("texture_leather.jpg", texture_leather),
    ("texture_brick.png", texture_brick),
    ("texture_sand.jpg", texture_sand),
    ("texture_water.jpg", texture_water),
    ("texture_clouds.png", texture_clouds),
    ("texture_rust.jpg", texture_rust),
    ("texture_granite.jpg", texture_granite),
    ("texture_canvas.png", texture_canvas),
    ("texture_denim.jpg", texture_denim),
    ("texture_carbon_fiber.jpg", texture_carbon),
]

# -------------------------------------------------------------- overlays ---
def overlay_light_leak():
    ys, xs = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xs - 350) / 2400) ** 2 + ((ys - 260) / 1900) ** 2)
    a = np.clip(1 - d, 0, 1) ** 1.6
    img = np.zeros((H, W, 4))
    img[..., 0] = 255; img[..., 1] = 150; img[..., 2] = 60
    img[..., 3] = a * 235 + rng.normal(0, 7, (H, W)) * a
    return img


def overlay_bokeh():
    img = np.zeros((H, W, 4))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    for _ in range(90):
        cx, cy = rng.random() * W, rng.random() * H
        r = int(40 + rng.random() * 190)
        col = [(255, 214, 150), (170, 205, 255), (255, 170, 200),
               (200, 255, 210)][int(rng.random() * 4)]
        dr.ellipse([cx - r, cy - r, cx + r, cy + r],
                   fill=col + (int(28 + rng.random() * 60),))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    arr = np.array(layer, float)
    arr[..., 3] += rng.normal(0, 5, (H, W)) * (arr[..., 3] > 0)
    return arr


def overlay_vignette():
    ys, xs = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xs - W / 2) / (W * 0.62)) ** 2 + ((ys - H / 2) / (H * 0.62)) ** 2)
    a = np.clip(d - 0.55, 0, 1) ** 1.5
    img = np.zeros((H, W, 4))
    img[..., 3] = a * 245 + rng.normal(0, 6, (H, W)) * a
    return img


def overlay_rain():
    img = np.zeros((H, W, 4))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    for _ in range(2600):
        x, y = rng.random() * W, rng.random() * H
        ln = int(26 + rng.random() * 60)
        dr.line([x, y, x - ln * 0.22, y + ln], fill=(205, 220, 240, 120), width=3)
    return np.array(layer, float)


def overlay_snow():
    img = np.zeros((H, W, 4))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    for _ in range(1500):
        x, y = rng.random() * W, rng.random() * H
        r = 3 + rng.random() * 11
        dr.ellipse([x - r, y - r, x + r, y + r], fill=(250, 250, 255, 190))
    layer = layer.filter(ImageFilter.GaussianBlur(2))
    return np.array(layer, float)


def overlay_dust():
    a = (rng.random((H, W)) > 0.9965).astype(float)
    img = np.zeros((H, W, 4))
    img[..., 0] = 235; img[..., 1] = 228; img[..., 2] = 210
    img[..., 3] = a * 165 + fbm(W, H, 5, 401) * 26
    return img


def overlay_sunflare():
    ys, xs = np.mgrid[0:H, 0:W]
    d = np.sqrt((xs - 3050) ** 2 + (ys - 640) ** 2)
    core = np.clip(1 - d / 620, 0, 1) ** 2
    halo = np.clip(1 - d / 2100, 0, 1) ** 3
    streak = np.clip(1 - np.abs(ys - 640) / 60, 0, 1) * np.clip(1 - d / 2600, 0, 1)
    a = np.clip(core + halo * 0.7 + streak * 0.5, 0, 1)
    img = np.zeros((H, W, 4))
    img[..., 0] = 255; img[..., 1] = 226; img[..., 2] = 168
    img[..., 3] = a * 235 + rng.normal(0, 6, (H, W)) * a
    return img


def overlay_film_grain():
    n = np.abs(rng.normal(0, 26, (H, W)))
    img = np.zeros((H, W, 4))
    img[..., 0] = img[..., 1] = img[..., 2] = 128
    img[..., 3] = np.clip(n, 0, 120)
    return img


def overlay_light_rays():
    ys, xs = np.mgrid[0:H, 0:W]
    ang = np.arctan2(ys - 200, xs - 350)
    rays = (np.sin(ang * 9 + 1.2) > 0.55).astype(float)
    d = np.sqrt((xs - 350) ** 2 + (ys - 200) ** 2)
    fall = np.clip(1 - d / 3400, 0, 1)
    a = rays * fall
    img = np.zeros((H, W, 4))
    img[..., 0] = 255; img[..., 1] = 240; img[..., 2] = 200
    img[..., 3] = a * 175 + rng.normal(0, 6, (H, W)) * a
    return img


def overlay_paper_frame():
    img = np.zeros((H, W, 4))
    border = np.zeros((H, W))
    b = 190
    border[:b, :] = border[-b:, :] = 1
    border[:, :b] = border[:, -b:] = 1
    tex = fbm(W, H, 5, 411)
    img[..., 0] = 240; img[..., 1] = 234; img[..., 2] = 218
    img[..., 3] = border * (215 + tex * 40)
    return img


OVERLAYS = [
    ("overlay_light_leak.png", overlay_light_leak),
    ("overlay_bokeh.png", overlay_bokeh),
    ("overlay_vignette.png", overlay_vignette),
    ("overlay_rain.png", overlay_rain),
    ("overlay_snow.png", overlay_snow),
    ("overlay_dust_scratches.png", overlay_dust),
    ("overlay_sunflare.png", overlay_sunflare),
    ("overlay_film_grain.png", overlay_film_grain),
    ("overlay_light_rays.png", overlay_light_rays),
    ("overlay_paper_frame.png", overlay_paper_frame),
]

# ------------------------------------------------------------ backgrounds --
def background_sunset_gradient():
    img = gradient(4000, 2250, (58, 36, 102), (252, 132, 58))
    return grain(img, 7)


def background_ocean_gradient():
    img = gradient(4000, 2250, (10, 62, 110), (64, 178, 196))
    img += fbm(4000, 2250, 4, 501)[..., None] * 22
    return grain(img, 7)


def background_forest_mist():
    img = gradient(4000, 2250, (66, 96, 74), (168, 188, 160))
    img += fbm(4000, 2250, 6, 511)[..., None] * 34
    return grain(img, 7)


def background_rose_gradient():
    img = gradient(4000, 2250, (146, 52, 96), (250, 178, 160))
    return grain(img, 7)


def background_midnight():
    img = gradient(4000, 2250, (8, 10, 30), (38, 44, 86))
    stars = (rng.random((2250, 4000)) > 0.9993).astype(float)[..., None]
    return grain(img + stars * 220, 5)


def background_golden():
    img = gradient(4000, 2250, (150, 96, 26), (246, 198, 96))
    img += fbm(4000, 2250, 4, 521)[..., None] * 18
    return grain(img, 7)


def background_mono_grey():
    img = gradient(4000, 2250, (52, 52, 56), (128, 128, 134))
    img += fbm(4000, 2250, 5, 531)[..., None] * 16
    return grain(img, 6)


def background_aurora():
    img = gradient(4000, 2250, (6, 12, 34), (14, 40, 60))
    xs = np.linspace(0, 6.28, 4000)[None, :, None]
    ys = np.linspace(0, 1, 2250)[:, None, None]
    band = np.exp(-((ys - 0.34 - 0.1 * np.sin(xs * 2)) ** 2) / 0.008)
    img += band * np.array([60, 235, 160]) * 0.85
    band2 = np.exp(-((ys - 0.5 - 0.12 * np.sin(xs * 1.4 + 2)) ** 2) / 0.01)
    img += band2 * np.array([90, 120, 250]) * 0.5
    return grain(img, 5)


BACKGROUNDS = [
    ("background_sunset.jpg", background_sunset_gradient),
    ("background_ocean.jpg", background_ocean_gradient),
    ("background_forest_mist.jpg", background_forest_mist),
    ("background_rose.jpg", background_rose_gradient),
    ("background_midnight.jpg", background_midnight),
    ("background_golden.jpg", background_golden),
    ("background_grey.jpg", background_mono_grey),
    ("background_aurora.jpg", background_aurora),
]

PRESETS = {
    "warm_sunset": {"name": "Warm Sunset", "brightness": 110, "contrast": 108, "saturation": 135, "sharpness": 110},
    "cool_blue": {"name": "Cool Blue", "brightness": 102, "contrast": 112, "saturation": 85, "sharpness": 105},
    "vivid_pop": {"name": "Vivid Pop", "brightness": 105, "contrast": 120, "saturation": 160, "sharpness": 130},
    "soft_matte": {"name": "Soft Matte", "brightness": 112, "contrast": 88, "saturation": 82, "sharpness": 95},
    "mono_drama": {"name": "Mono Drama", "brightness": 100, "contrast": 135, "saturation": 0, "sharpness": 120},
    "golden_hour": {"name": "Golden Hour", "brightness": 108, "contrast": 104, "saturation": 128, "sharpness": 108},
    "forest_fresh": {"name": "Forest Fresh", "brightness": 104, "contrast": 110, "saturation": 122, "sharpness": 112},
    "urban_grit": {"name": "Urban Grit", "brightness": 98, "contrast": 128, "saturation": 78, "sharpness": 140},
    "pastel_dream": {"name": "Pastel Dream", "brightness": 114, "contrast": 90, "saturation": 96, "sharpness": 92},
    "night_boost": {"name": "Night Boost", "brightness": 122, "contrast": 116, "saturation": 118, "sharpness": 118},
}


def write_lut(path, tint):
    """Write a small 17^3 .cube LUT with a colour tint baked in."""
    n = 17
    with open(path, "w") as f:
        f.write("# Porag Photo LUT\nLUT_3D_SIZE 17\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n")
        for b in range(n):
            for g in range(n):
                for r in range(n):
                    rr, gg, bb = r / (n - 1), g / (n - 1), b / (n - 1)
                    f.write(f"{min(1, rr * tint[0]):.5f} {min(1, gg * tint[1]):.5f} {min(1, bb * tint[2]):.5f}\n")


def main():
    for sub in ("photos", "textures", "overlays", "backgrounds", "fonts", "presets"):
        os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    total = 0

    def report(path):
        nonlocal total
        s = os.path.getsize(path)
        total += s
        print(f"  {os.path.relpath(path, OUT):42s} {s / 1e6:7.2f} MB")

    print("Photos:")
    for name, fn in PHOTOS:
        p = os.path.join(OUT, "photos", name)
        save_jpg(fn(), p)
        report(p)
    print("Textures:")
    for name, fn in TEXTURES:
        p = os.path.join(OUT, "textures", name)
        if name.endswith(".jpg"):
            save_jpg(fn(), p, q=96)
        else:
            save_png(fn(), p)
        report(p)
    print("Overlays:")
    for name, fn in OVERLAYS:
        p = os.path.join(OUT, "overlays", name)
        save_png(fn(), p)
        report(p)
    print("Backgrounds:")
    for name, fn in BACKGROUNDS:
        p = os.path.join(OUT, "backgrounds", name)
        save_jpg(fn(), p)
        report(p)
    print("Fonts:")
    for src_dir in ("/usr/share/fonts/truetype/dejavu",
                    "/usr/share/fonts/truetype/liberation"):
        if os.path.isdir(src_dir):
            for f in sorted(os.listdir(src_dir)):
                if f.endswith(".ttf"):
                    dst = os.path.join(OUT, "fonts", f)
                    shutil.copy2(os.path.join(src_dir, f), dst)
                    report(dst)
    print("Presets:")
    for key, preset in PRESETS.items():
        p = os.path.join(OUT, "presets", key + ".json")
        with open(p, "w") as fh:
            json.dump(preset, fh, indent=2)
        report(p)
    for name, tint in (("warm.cube", (1.06, 0.98, 0.88)),
                       ("cool.cube", (0.92, 1.0, 1.08)),
                       ("vivid.cube", (1.05, 1.05, 1.05))):
        p = os.path.join(OUT, "presets", name)
        write_lut(p, tint)
        report(p)
    print(f"TOTAL ASSETS: {total / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
