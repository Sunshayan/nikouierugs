"""Home hero: put a different carpet on the plinth scene, keeping the real photograph of the carpet.
Usage: python3 tools/make_hero.py <carpet id>   (needs img/<id>-hero-view.webp; writes img/hero-studio.webp and img/hero-studio-m.webp)"""
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
from scipy.ndimage import median_filter

import os
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'img') + '/'
SRC = R + 'scene/'                   # untouched copies of the empty-scene source (the original hero with Morvarid-e Shab)


def cutout(path):
    im = Image.open(path).convert('RGB')
    a = np.asarray(im).astype(np.int16)
    bg = np.median(a[:40].reshape(-1, 3), axis=0)
    d = np.abs(a - bg).sum(axis=2)
    m = Image.fromarray(((d > 30) * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.MinFilter(21)).filter(ImageFilter.MinFilter(9))
    box = m.getbbox()
    im = im.crop(box)
    d = d[box[1]:box[3], box[0]:box[2]]
    mm = np.asarray(m.crop(box)) > 127
    strong = d > 52
    H, W = strong.shape
    left = np.full(H, W)
    right = np.zeros(H, int)
    for y in range(H):
        xs = np.flatnonzero(strong[y])
        if len(xs) > W * 0.3:
            left[y], right[y] = xs[0], xs[-1]
    left = median_filter(left, 31, mode='nearest') + 4
    right = median_filter(right, 31, mode='nearest') - 4
    X = np.arange(W)[None, :]
    ok = mm & (X >= left[:, None]) & (X <= right[:, None])
    # fill the transparent pixels with nearby carpet colour so resizing cannot pull pale background into the edge
    rgb = np.asarray(im).copy()
    blur = np.asarray(im.filter(ImageFilter.GaussianBlur(12)))
    near = np.asarray(Image.fromarray((ok * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(12))).astype(np.float32)[..., None] / 255
    est = np.clip(np.asarray(Image.fromarray((rgb * ok[..., None]).astype(np.uint8)).filter(ImageFilter.GaussianBlur(12))).astype(np.float32) / np.maximum(near, 0.05), 0, 255)
    rgb = np.where(ok[..., None], rgb, est).astype(np.uint8)
    out = Image.fromarray(rgb).convert('RGBA')
    out.putalpha(Image.fromarray((ok * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)))
    return out


def grade(im):
    a = np.asarray(im).astype(np.float32)
    rgb = a[..., :3] * np.array([1.0, 0.955, 0.87])
    rgb = (rgb - 128) * 1.06 + 131
    rgb = rgb * np.linspace(0.94, 1.05, rgb.shape[1])[None, :, None]     # light comes from the right
    a[..., :3] = np.clip(rgb, 0, 255)
    return Image.fromarray(a.astype(np.uint8), 'RGBA')


def stretch(a, xa, xb, ya, yb, side, rng):
    """Fill a box with the colours of the column just outside it (wall and plinth are even from left to right)."""
    L = a[ya:yb, xa - 14:xa - 3].mean(axis=1)
    Rr = a[ya:yb, xb + 3:xb + 14].mean(axis=1)
    if side == 'LR':                      # plinth: blend from one side to the other
        w = np.linspace(0, 1, xb - xa)[None, :, None]
        fill = L[:, None, :] * (1 - w) + Rr[:, None, :] * w
    else:
        fill = np.repeat((L if side == 'L' else Rr)[:, None, :], xb - xa, axis=1)
    a[ya:yb, xa:xb] = fill + rng.normal(0, 1.5, (yb - ya, xb - xa))[..., None]


def erase(sc, boxes, seed=3):
    a = np.asarray(sc).astype(np.float32)
    rng = np.random.default_rng(seed)
    seam = Image.new('L', sc.size, 0)
    dr = ImageDraw.Draw(seam)
    for xa, xb, ya, yb, side in boxes:
        stretch(a, xa, xb, ya, yb, side, rng)
        for X in ((xa,) if side == 'L' else (xb,) if side == 'R' else (xa, xb)):
            dr.rectangle((X - 3, ya, X + 3, yb), fill=255)
        dr.rectangle((xa, ya - 3, xb, ya + 3), fill=255)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return Image.composite(out.filter(ImageFilter.GaussianBlur(2.5)), out, seam.filter(ImageFilter.GaussianBlur(3)))


def place(sc, car, x, bottom, width):
    h = round(width * car.height / car.width)
    c = car.resize((width, h), Image.LANCZOS)
    y = bottom - h
    al = c.getchannel('A')
    dark = Image.new('RGB', sc.size, (38, 24, 12))
    sh = Image.new('L', sc.size, 0)
    sh.paste(al, (x - 9, y + 7))
    sc = Image.composite(dark, sc, sh.filter(ImageFilter.GaussianBlur(13)).point(lambda v: int(v * 0.40)))
    cs = Image.new('L', sc.size, 0)
    ImageDraw.Draw(cs).ellipse((x - 12, bottom - 8, x + width + 12, bottom + 8), fill=150)
    sc = Image.composite(dark, sc, cs.filter(ImageFilter.GaussianBlur(7)).point(lambda v: int(v * 0.5)))
    sc.paste(c, (x, y), c)
    return sc, (x, y, x + width, bottom)


if __name__ == '__main__':
    import sys
    cid = sys.argv[1] if len(sys.argv) > 1 else '1067'
    car = grade(cutout(R + cid + '-hero-view.webp'))
    # desktop 2056 x 849: old carpet body x 1170-1793, top fringe to x 1803 (y 95-150), bottom flare x 1118-1848 (y 680-757)
    d = Image.open(SRC + 'hero-studio.webp').convert('RGB')
    d = erase(d, [(1100, 1700, 88, 716, 'L'), (1700, 1797, 150, 680, 'R'), (1700, 1808, 88, 150, 'R'), (1700, 1850, 680, 716, 'R'), (1100, 1850, 716, 758, 'LR')])
    d, box = place(d, car, 1186, 743, 604)
    d.save(R + 'hero-studio.webp', quality=90)
    # mobile 1000 x 1500: old body x 180-822, top fringe x 163-838 (y 715-772), flare x 122-880 (y 1325-1403)
    m = Image.open(SRC + 'hero-studio-m.webp').convert('RGB')
    m = erase(m, [(108, 700, 712, 1366, 'L'), (700, 826, 772, 1325, 'R'), (700, 842, 712, 772, 'R'), (700, 884, 1325, 1366, 'R'), (108, 884, 1366, 1403, 'LR')])
    m, _ = place(m, car, 180, 1391, 640)
    m.save(R + 'hero-studio-m.webp', quality=90)
    print('carpet box', box)
