"""The video beside the character, as one video: once at normal speed, once at half speed.
  python versus.py PHOTOS FRAMES motion.json OUT.mp4 [--marks tracked.json] [--box x0 y0 x1 y1] [--h 720]
FRAMES holds f0000.png ... (dance.py makes and removes them). When there are more frames than photos, a photo stays until the next one."""
import os, json, argparse, subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
from sheet import photo, zoom, font
p = argparse.ArgumentParser(); p.add_argument("a", nargs=4); p.add_argument("--marks"); p.add_argument("--box", type=float, nargs=4); p.add_argument("--h", type=int, default=720); o = p.parse_args(); D, F, m, out = o.a
M = json.load(open(m)); n = len(M["move"]); T = json.load(open(o.marks)) if o.marks else {}; have = sorted(int(f[1:5]) for f in os.listdir(D) if f[0] == "p" and f.endswith(".png"))
at = T.get("frames") or np.interp(range(n), [k["frame"] for k in M["keys"]], [k["photo"] for k in M["keys"]])
def side(im, t):
    d = ImageDraw.Draw(im); f = font(26); w = d.textlength(t, font=f); d.rectangle((0, 0, w + 20, 38), fill=(0, 0, 0)); d.text((10, 4), t, fill=(255, 255, 0), font=f); return im
def picture(i):
    k = max((h for h in have if h <= at[i] + 1e-6), default=have[0])
    a = side(zoom(photo(D, k), o.box, o.h)[0], "VIDEO"); r = Image.open(f"{F}/f{i:04d}.png").convert("RGB"); r = side(r.resize((round(r.width * o.h / r.height), o.h), Image.LANCZOS), "ROBLOX R15"); W = (a.width + r.width) // 2 * 2; c = Image.new("RGB", (W, o.h // 2 * 2)); c.paste(a, (0, 0)); c.paste(r, (a.width, 0)); return c
def slow(i): c = picture(i); d = ImageDraw.Draw(c); h = c.height; d.rectangle((0, h - 38, 160, h), fill=(0, 0, 0)); d.text((10, h - 34), "half speed", fill=(255, 255, 0), font=font(26)); return c
end = n - 1 if M.get("loop") else n; W, H = picture(0).size                         # a loop's last frame is its first one again
P = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(M["fps"]), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", out], stdin=subprocess.PIPE)
with ThreadPoolExecutor(min(6, max(2, (os.cpu_count() or 4) // 2))) as E:
    for make, times in ((picture, 1), (slow, 2)):
        for a in range(0, end, 48):                        # a few pictures at a time, all of them would fill the memory
            for c in E.map(make, range(a, min(end, a + 48))): b = c.tobytes(); [P.stdin.write(b) for _ in range(times)]
P.stdin.close()
if P.wait(): raise SystemExit("ffmpeg failed")
print(out, (W, H), f"{end * 3 / M['fps']:.1f} s")
