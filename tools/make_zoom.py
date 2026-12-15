#!/usr/bin/env python3
"""Deep-zoom tiles for "Inspect full resolution", cut from the ORIGINAL photo of a carpet.

  python3 make_zoom.py <out dir> <id>=<original photo> [<id>=<original photo> ...]

For each carpet:
  1. fetch the site's own photo (img/<id>-list.webp) and find it inside the original (SIFT):
     this gives the 90-degree turn and the crop, so the zoom shows the same framing as the site;
  2. cut the original at its own pixels (no resize) and write a tile pyramid:
        <out>/<id>/<level>/<col>_<row>.webp   (512 px tiles, top level = original pixels,
        each level below is half the size, down to the first one that fits in 1024 px);
  3. add the carpet to <out>/zoom.json as {id: [width, height, top level, lowest level]}.
Needs Pillow, numpy and opencv. Runs anywhere; the tiles then go to the photo host.
"""
import sys, os, io, json, math, urllib.request
import numpy as np, cv2
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
SITE = "https://nikouierugs.com/"
TILE, Q, FLOOR = 512, 86, 1024

def site_photo(cid):
    d = urllib.request.urlopen(urllib.request.Request(SITE + "img/%s-list.webp" % cid, headers={"User-Agent": "nk-zoom"}), timeout=60).read()
    return np.array(Image.open(io.BytesIO(d)).convert("L"))

def locate(ref, orig):
    """Where the site photo sits in the original: (quarter turns clockwise, crop box in turned pixels, inliers)."""
    s = 1600 / max(orig.size)
    small = np.array(orig.convert("L").resize((round(orig.width * s), round(orig.height * s)), Image.LANCZOS))
    sift = cv2.SIFT_create(4000)
    k1, d1 = sift.detectAndCompute(ref, None); k2, d2 = sift.detectAndCompute(small, None)
    good = [m for m, n in cv2.BFMatcher().knnMatch(d1, d2, k=2) if m.distance < .72 * n.distance]
    if len(good) < 25: return None
    A, inl = cv2.estimateAffinePartial2D(np.float32([k1[m.queryIdx].pt for m in good]), np.float32([k2[m.trainIdx].pt for m in good]), ransacReprojThreshold=4)
    if A is None: return None
    n = int(inl.sum()); ang = math.degrees(math.atan2(A[1, 0], A[0, 0])); q = round(ang / 90) % 4
    off = abs((ang - q * 90 + 180) % 360 - 180)
    h, w = ref.shape
    pts = (A @ np.float32([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]]).T).T / s      # site photo corners, in original pixels
    x0, y0 = pts.min(0); x1, y1 = pts.max(0)
    box = [max(0, math.floor(x0)), max(0, math.floor(y0)), min(orig.width, math.ceil(x1)), min(orig.height, math.ceil(y1))]
    return dict(turn=q, box=box, inliers=n, off=round(off, 2), scale=round(math.hypot(A[0, 0], A[1, 0]) / s, 2))

def upright(im, ref):
    """Turn the cut by quarter turns until it lines up with the site photo (checked by correlation, not by the sign of the angle)."""
    best = None
    for t in (None, Image.ROTATE_90, Image.ROTATE_180, Image.ROTATE_270):
        c = im.transpose(t) if t is not None else im
        g = np.asarray(c.convert("L").resize((ref.shape[1], ref.shape[0]), Image.BILINEAR), np.float32)
        r = float(np.corrcoef(g.ravel(), ref.ravel().astype(np.float32))[0, 1])
        if best is None or r > best[0]: best = (r, c)
    return best[1], round(best[0], 3)

def tiles(im, dst):
    W, H = im.size; top = math.ceil(math.log2(max(W, H))); lvl = top; n = 0; size = 0
    while True:
        os.makedirs("%s/%d" % (dst, lvl), exist_ok=True)
        for y in range(0, im.height, TILE):
            for x in range(0, im.width, TILE):
                p = "%s/%d/%d_%d.webp" % (dst, lvl, x // TILE, y // TILE)
                im.crop((x, y, min(x + TILE, im.width), min(y + TILE, im.height))).save(p, "WEBP", quality=Q, method=4)
                n += 1; size += os.path.getsize(p)
        if max(im.size) <= FLOOR: break
        im = im.resize((math.ceil(im.width / 2), math.ceil(im.height / 2)), Image.LANCZOS); lvl -= 1
    return [W, H, top, lvl], n, size

def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); jp = out + "/zoom.json"
    Z = json.load(open(jp)) if os.path.exists(jp) else {}
    for a in sys.argv[2:]:
        cid, path = a.split("=", 1)
        orig = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        ref = site_photo(cid); loc = locate(ref, orig)
        if not loc or loc["inliers"] < 30 or loc["off"] > 3:
            print(cid, "NOT MATCHED", loc); continue
        im = orig.crop(loc["box"])
        im, loc["corr"] = upright(im, ref)
        meta, n, size = tiles(im, "%s/%s" % (out, cid))
        Z[cid] = meta; json.dump(Z, open(jp, "w"), separators=(",", ":"))
        print(cid, meta, "%d tiles, %.1f MB" % (n, size / 1e6), loc)
main()
