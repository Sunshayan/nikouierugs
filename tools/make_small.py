#!/usr/bin/env python3
"""Light copies of the card photos for visitors on a weak connection (img/s/).

The site shows the normal photos to everyone else; nothing in img/ is changed by this script.
For every img/<name>-list.webp it writes img/s/<name>-list.webp, 600 px on the long side, made from the
large photo (<name>-view.webp) when there is one. Also light copies of the landing-page photos.
Run it after adding carpets:  python3 tools/make_small.py   (needs Pillow; files that are up to date are skipped)
"""
import glob, io, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
os.makedirs("img/s", exist_ok=True)
SIDE, Q = 600, 64
EXTRA = {"hero-fold.webp": (1800, 68), "hero-fold-m.webp": (800, 68), "spot-goldfish.webp": (800, 70)}   # name: (width, quality)


def fresh(src, dst):
    return os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src) and "--all" not in sys.argv


def main():
    n = b0 = b1 = 0
    for src in sorted(glob.glob("img/*-list.webp")):
        dst = "img/s/" + os.path.basename(src)
        if fresh(src, dst):
            continue
        old = Image.open(src)
        im = old
        big = src[:-10] + "-view.webp"
        if os.path.exists(big):
            b = Image.open(big)
            if abs(b.width / b.height - old.width / old.height) < 0.03:   # same photo, same way up
                im = b
        k = min(1, SIDE / max(old.size))
        buf = io.BytesIO()
        im.convert("RGB").resize((round(old.width * k), round(old.height * k)), Image.LANCZOS).save(buf, "WEBP", quality=Q, method=6)
        data = buf.getvalue()
        if len(data) > os.path.getsize(src):    # never heavier than the normal photo
            data = open(src, "rb").read()
        open(dst, "wb").write(data)
        n += 1; b0 += os.path.getsize(src); b1 += len(data)
    for name, (w, q) in EXTRA.items():
        src, dst = "img/" + name, "img/s/" + name
        if not os.path.exists(src) or fresh(src, dst):
            continue
        im = Image.open(src).convert("RGB")
        im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(dst, "WEBP", quality=q, method=6)
        n += 1; b0 += os.path.getsize(src); b1 += os.path.getsize(dst)
    print("%d light photos written: %.1f MB -> %.1f MB" % (n, b0 / 1e6, b1 / 1e6))


if __name__ == "__main__":
    main()
