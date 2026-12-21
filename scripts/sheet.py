"""Pictures to look at. PHOTOS is the folder that grab.py filled.
  python sheet.py contact PHOTOS OUT.png [--every 2] [--cols 8]        overview with photo numbers
  python sheet.py mark PHOTOS OUT.png 12 15 [--box x0 y0 x1 y1]        enlarged photos with a pixel grid, to read joints from
  python sheet.py check PHOTOS POSES.json OUT.png [12 15 ...] [--box]  the marked stick figure over the photos
  python sheet.py compare PHOTOS POSES.json RENDERS OUT.png            photo beside the Roblox character, for each key pose"""
import sys, os, json, argparse
from PIL import Image, ImageDraw, ImageFont
def font(s):
    try: return ImageFont.truetype("arialbd.ttf", s)
    except OSError: return ImageFont.load_default()
def photo(d, k): return Image.open(f"{d}/p{int(k):04d}.png").convert("RGB")
def label(im, t, s=20): d = ImageDraw.Draw(im); w = d.textlength(t, font=font(s)); d.rectangle((0, 0, w + 10, s + 8), fill=(0, 0, 0)); d.text((5, 2), t, fill=(255, 255, 0), font=font(s)); return im
def tile(L, cols, gap=6):
    w, h = max(i.width for i in L), max(i.height for i in L); rows = -(-len(L) // cols); S = Image.new("RGB", (cols * (w + gap), rows * (h + gap)), (40, 40, 40))
    for n, i in enumerate(L): S.paste(i, (n % cols * (w + gap), n // cols * (h + gap)))
    return S
LIMBS = [("rs", "re", "R"), ("re", "rw", "R"), ("ls", "le", "L"), ("le", "lw", "L"), ("rh", "rk", "R"), ("rk", "ra", "R"), ("lh", "lk", "L"), ("lk", "la", "L"), ("rs", "ls", "C"), ("rh", "lh", "C")]
COL = {"R": (255, 70, 70), "L": (70, 160, 255), "C": (90, 255, 90)}
def zoom(im, box, H):
    box = box or (0, 0, im.width, im.height); f = H / (box[3] - box[1]); return im.crop(tuple(map(int, box))).resize((round((box[2] - box[0]) * f), H), Image.LANCZOS), box, f
def stick(im, P, box, f, w=4):
    d = ImageDraw.Draw(im); q = lambda n: ((P[n][0] - box[0]) * f, (P[n][1] - box[1]) * f)
    for a, b, c in LIMBS:
        if a in P and b in P: d.line((*q(a), *q(b)), fill=COL[c], width=w)
    for n in P: x, y = q(n); d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 255, 0), outline=(0, 0, 0))
    return im
if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("what"); p.add_argument("a", nargs="+"); p.add_argument("--every", type=int, default=1); p.add_argument("--cols", type=int); p.add_argument("--box", type=float, nargs=4); p.add_argument("--h", type=int); p.add_argument("--step", type=int, default=50); o = p.parse_args(); D = o.a[0]
    if o.what == "contact":
        ks = sorted(int(f[1:5]) for f in os.listdir(D) if f[0] == "p" and f.endswith(".png"))[::o.every]; out = o.a[1]
        S = tile([label(zoom(photo(D, k), o.box, o.h or 230)[0], str(k)) for k in ks], o.cols or 8)
    elif o.what == "mark":
        L = []; out = o.a[1]
        for k in o.a[2:]:
            im, b, f = zoom(photo(D, k), o.box, o.h or 900); d = ImageDraw.Draw(im, "RGBA"); s = o.step
            for x in range(int(-(-b[0] // s) * s), int(b[2]), s): X = (x - b[0]) * f; d.line((X, 0, X, im.height), fill=(255, 255, 255, 110 if x % (2 * s) else 190)); d.text((X + 2, im.height - 16), str(x), fill=(255, 255, 0), font=font(14), stroke_width=2, stroke_fill=(0, 0, 0))
            for y in range(int(-(-b[1] // s) * s), int(b[3]), s): Y = (y - b[1]) * f; d.line((0, Y, im.width, Y), fill=(255, 255, 255, 110 if y % (2 * s) else 190)); d.text((2, Y + 1), str(y), fill=(255, 255, 0), font=font(14), stroke_width=2, stroke_fill=(0, 0, 0))
            L.append(label(im, "photo " + k))
        S = tile(L, o.cols or min(3, len(L)))
    else:
        J = json.load(open(o.a[1])); K = J["poses"]
        if o.what == "check":
            out = o.a[2]; want = set(map(int, o.a[3:])); K = [k for k in K if "pts" in k and (not want or k["photo"] in want)]; L = []
            for k in K: im, b, f = zoom(photo(D, k["photo"]), o.box, o.h or 480); L.append(label(stick(im, k["pts"], b, f), str(k["photo"])))
            S = tile(L, o.cols or 5)
        else:
            R, out = o.a[2], o.a[3]; L = []; H = o.h or 300
            for k in K:
                r = f"{R}/k{k['photo']:04d}.png"
                if not os.path.exists(r): continue
                a = zoom(photo(D, k["photo"]), o.box, H)[0]; b = Image.open(r).convert("RGB"); b = b.resize((round(b.width * H / b.height), H)); c = Image.new("RGB", (a.width + b.width, H)); c.paste(a, (0, 0)); c.paste(b, (a.width, 0)); L.append(label(c, str(k["photo"])))
            S = tile(L, o.cols or 4)
    if S.width > 2400: S = S.resize((2400, round(S.height * 2400 / S.width)))
    S.save(out); print(out, S.size)
