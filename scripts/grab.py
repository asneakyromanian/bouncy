"""Photos of a video, without downloading it.
  python grab.py screen OUT --start 0 --fps 10 --n 151 [--timeout 100]   photographs what capture.js shows in the browser
  python grab.py file VIDEO OUT --start 0 --end 15 --fps 10      photos from a video file that the user gave
OUT gets p0000.png, p0001.png ... and photos.json with the time of each."""
import sys, os, json, time, argparse, subprocess, ctypes
import numpy as np
from PIL import Image, ImageGrab
from scipy.ndimage import label

def magenta(a): return (a[..., 0] > 200) & (a[..., 1] < 70) & (a[..., 2] > 200)

def find(a):
    """Box inside the magenta frame, or None."""
    m = magenta(a)
    if m.sum() < 3000: return None
    lab, _ = label(m); k = np.bincount(lab.ravel())[1:].argmax() + 1; m = lab == k      # the biggest connected piece, so other pink things on the screens do not matter
    ys, xs = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0)); x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
    if x1 - x0 < 100 or y1 - y0 < 100: return None
    cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
    def run(line): k = np.flatnonzero(~line); return int(k[0]) if len(k) else 0
    l, r = run(m[cy, x0:x1 + 1]), run(m[cy, x0:x1 + 1][::-1]); t, b = run(m[y0:y1 + 1, cx]), run(m[y0:y1 + 1, cx][::-1])
    if min(l, r, t, b) < 3: return None
    return x0 + l, y0 + t, x1 + 1 - r, y1 + 1 - b

def code(a):
    """Photo number in the strip above the picture, or None while it changes."""
    h, w = a.shape[:2]; y = int(h * .025); g = a[max(0, y - 2):y + 3].mean((0, 2)); c = [g[int((k + .3) * w / 16):int((k + .7) * w / 16)].mean() for k in range(16)]
    if any(60 < v < 195 for v in c): return None
    b = [int(v > 128) for v in c]
    if b[0] != 1 or b[1] != 0 or b[15] != 1 or sum(b[2:14]) % 2 != b[14]: return None
    return int("".join(map(str, b[2:14])), 2)

def screen(o):
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception: pass
    vm = ctypes.windll.user32.GetSystemMetrics; ox, oy = vm(76), vm(77)
    box, seen, t0, last = None, {}, time.time(), time.time()
    while time.time() - t0 < o.timeout and not (o.n and len(seen) >= o.n):
        if box is None:
            f = find(np.asarray(ImageGrab.grab(all_screens=True).convert("RGB")))
            if f is None:
                if time.time() - last > (3 if seen else o.wait): break
                time.sleep(.1); continue
            box = (f[0] + ox, f[1] + oy, f[2] + ox, f[3] + oy)
        im = ImageGrab.grab(bbox=box, all_screens=True).convert("RGB"); a = np.asarray(im); k = code(a)
        if k is None:
            if time.time() - last > 2: box = None
            continue
        last = time.time()
        if k not in seen: seen[k] = 1; pic = im.crop((0, round(a.shape[0] * .05) + 1, a.shape[1], a.shape[0])); (pic.resize(o.size, Image.LANCZOS) if o.size else pic).save(f"{o.out}/p{k:04d}.png", compress_level=1)
    return sorted(seen)

def file(o):
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(o.start)] + (["-t", str(o.end - o.start + .5 / o.fps)] if o.end else []) + ["-i", o.video, "-vf", f"fps={o.fps}:round=near,scale=-2:'min(1080,ih)'", "-start_number", "0", o.out + "/p%04d.png"]
    subprocess.run(cmd, check=True); return sorted(int(f[1:5]) for f in os.listdir(o.out) if f.startswith("p") and f.endswith(".png"))

if __name__ == "__main__":
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="how", required=True)
    for n in ("screen", "file"):
        q = s.add_parser(n)
        if n == "file": q.add_argument("video"); q.add_argument("--end", type=float)
        q.add_argument("out"); q.add_argument("--start", type=float, default=0); q.add_argument("--fps", type=float, default=10); q.add_argument("--wait", type=float, default=12, help="seconds to wait for the first photo"); q.add_argument("--add", action="store_true", help="put missed photos into a folder that has photos"); q.add_argument("--n", type=int, help="stop after this many photos"); q.add_argument("--timeout", type=float, default=100)
    o = p.parse_args(); os.makedirs(o.out, exist_ok=True)
    old = sorted(int(f[1:5]) for f in os.listdir(o.out) if f[0] == "p" and f.endswith(".png"))
    if old and not o.add: sys.exit("the folder already holds photos, use a new one: " + o.out)
    o.size = Image.open(f"{o.out}/p{old[0]:04d}.png").size if old else None      # added photos get the size of the others
    ks = globals()[o.how](o)
    if not ks: sys.exit("no photos: the magenta frame was not seen on the screen (is the browser window visible and capture.js running?)")
    dark = [k for k in ks[::max(1, len(ks) // 12)] if np.asarray(Image.open(f"{o.out}/p{k:04d}.png").convert("L")).max() < 25]
    if o.how == "screen": print("added", len(set(ks) - set(old)), "new photos"); ks = sorted(set(ks) | set(old))
    json.dump({"fps": o.fps, "start": o.start, "photos": {k: round(k / o.fps, 4) for k in ks}}, open(o.out + "/photos.json", "w"))
    miss = sorted(set(range(ks[-1] + 1)) - set(ks)); print(len(ks), "photos, size", Image.open(f"{o.out}/p{ks[0]:04d}.png").size, "missing", miss or "none", "| BLACK PICTURES, the site protects this video" if len(dark) > 3 else "")
