"""Joints from a body tracker instead of marks by eye: PROJECT/Photos -> PROJECT/joints.npz -> PROJECT/Out/motion.json, one pose for every photo.
  python track.py PROJECT
Reads PROJECT/dance.json: {"name", "loop": true, "head": angles by eye (optional), "first": photo to begin with, "period": photos in one repeat (found by itself when left out),
"last": last photo when it does not loop, "mirror", "smooth": 1.0, "hidden": [[157, 166, "legs"], [163, 166]], "walk": [lens in px, middle of the whole picture in px] for a dancer who comes nearer, "straight": [[388, 417, "r"]] = a leg that is straight to the eye, "dip": 0.2 when tilted shin blocks lift the feet off the floor, "fps": 60 for more frames than photos, "rig", "rig_map"}. 30 or 60 photos per second.
The tracker is MediaPipe's pose model; its file is ~/.cache/dance-to-roblox/pose_landmarker_heavy.task (ask before downloading it)."""
import sys, os, json, glob, subprocess
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.expanduser("~/.cache/dance-to-roblox/pose_landmarker_heavy.task")
FLIP = [0, 4, 5, 6, 1, 2, 3, 8, 7, 10, 9] + [i + (1 if i % 2 else -1) for i in range(11, 33)]
def detect(P, part, of, flip):
    """One worker: tracks every of-th photo."""
    import cv2, mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    L = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=open(MODEL, "rb").read()), running_mode=vision.RunningMode.IMAGE, num_poses=1)); R = {}
    for f in sorted(glob.glob(P + "/Photos/p*.png"))[part::of]:
        im = cv2.imread(f); im = im[:, ::-1].copy() if flip else im; r = L.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(im, cv2.COLOR_BGR2RGB)))
        if not r.pose_landmarks: continue
        a = np.array([[p.x * im.shape[1], p.y * im.shape[0], p.visibility, w.x, w.y, w.z] for p, w in zip(r.pose_landmarks[0], r.pose_world_landmarks[0])])
        if flip: a = a[FLIP]; a[:, 0] = im.shape[1] - 1 - a[:, 0]; a[:, 3] *= -1
        R[int(os.path.basename(f)[1:5])] = a
    np.savez(f"{P}/_j{part}_{int(flip)}.npz", i=np.array(list(R), int), v=np.array(list(R.values())).reshape(-1, 33, 6))
def joints(P):
    """All photos, as they are and mirrored; the mean of both has less jitter and less left-right bias. Kept in joints.npz."""
    n = len(glob.glob(P + "/Photos/p*.png")); f = P + "/joints.npz"
    if os.path.exists(f) and (z := np.load(f))["n"] == n: return z["i"], z["v"], z["gap"]
    if not os.path.exists(MODEL): sys.exit("the tracker's model file is missing: " + MODEL)
    W = 3; jobs = [subprocess.Popen([sys.executable, __file__, P, "worker", str(k), str(W), str(m)], stderr=subprocess.PIPE, text=True) for k in range(W) for m in (0, 1)]
    for j in jobs:
        e = j.communicate()[1]
        if j.returncode: print(e[-800:]); sys.exit("the tracker failed")
    D = []
    for m in (0, 1):
        d = {}
        for k in range(W): z = np.load(f"{P}/_j{k}_{m}.npz"); d.update(zip(z["i"].tolist(), z["v"])); z.close(); os.remove(f"{P}/_j{k}_{m}.npz")
        D.append(d)
    I = sorted(set(D[0]) | set(D[1])); A, B = (np.array([d[i] if i in d else D[1 - m][i] for i in I]) for m, d in enumerate(D)); gap = np.linalg.norm(A[..., :2] - B[..., :2], axis=-1); V = (A + B) / 2
    from scipy.ndimage import median_filter
    g = np.median(gap[:, 11:], axis=1); bad = np.flatnonzero(g > max(15, 3 * np.median(g))); ok = np.setdiff1d(np.arange(len(I)), bad)      # the two disagree: keep the one that fits the photos before and after
    for b in bad:
        near = V[ok[np.argsort(np.abs(ok - b))[:4]]].mean(0); e = [np.median(np.linalg.norm(c[b, 11:, :2] - near[11:, :2], axis=1)) for c in (A, B)]; V[b] = (A, B)[int(np.argmin(e))][b] if min(e) < 3 * max(15, 3 * np.median(g)) else near
    if len(bad): print("one of the two readings was wrong and left out in photos", [I[b] for b in bad])
    np.savez(f, i=I, v=V, gap=gap, n=n); return np.array(I), V, gap
def period(P, I, v):
    """Photos in one repeat: the shift at which the joints match themselves best."""
    x = v[:, 11:33, :2].reshape(len(I), -1); x = np.array([np.interp(np.arange(I[0], I[-1] + 1), I, c) for c in x.T]).T; n = len(x)
    e = {k: np.abs(x[k:] - x[:-k]).mean() for k in range(max(20, n // 5), n - 8)}; k = min(e, key=e.get); return k, e[k], float(np.median(list(e.values())))
def signals(J, I, v, k30=1.):
    """The joints for every frame of the dance: gaps filled, single wrong photos removed, light smoothing; when it loops, exactly one repeat."""
    from scipy.ndimage import median_filter
    from scipy.signal import savgol_filter
    first, a, b = J.get("first", int(I[0])), int(I[0]), int(I[-1]); t = np.arange(a, b + 1); x = v.reshape(len(I), -1); ok = np.ones((len(I), 33), bool)
    for p, q, *what in J.get("hidden", []): ok[(I >= p) & (I <= q), 25 if what else 0:] = False           # behind something: bridged from the photos around it; "legs" = only knees and down
    x = np.array([np.interp(t, I[ok[:, n // 6]], c[ok[:, n // 6]]) for n, c in enumerate(x.T)]).T
    m = median_filter(x, (int(round(2 * k30)) * 2 + 1, 1)); d = np.abs(x - m); lim = np.tile([25, 25, 9, .12, .12, .2], 33); x = np.where(d > lim, m, x); w = max(5, int(round(J.get("smooth", 1) * 3 * k30)) * 2 + 1)
    if not J.get("loop"): x = savgol_filter(x, w, 3, axis=0); k = np.arange(first, J.get("last", b) + 1); return x[k - a].reshape(len(k), 33, 6), k
    T = J.get("period") or period(None, I, v)[0]; out = np.zeros((T, x.shape[1])); sw = np.zeros(T); ramp = np.minimum(np.minimum(t - a, b - t) + 1, 8 * k30) / (8. * k30)
    for i, p in enumerate(t): out[(p - first) % T] += ramp[i] * x[i]; sw[(p - first) % T] += ramp[i]      # photos seen twice are averaged, so the seam has no step
    if (sw == 0).any(): sys.exit(f"one repeat is {T} photos, but only {b - a + 1} were taken")
    out = savgol_filter(out / sw[:, None], w, 3, axis=0, mode="wrap"); k = first + np.arange(T); return np.vstack([out, out[:1]]).reshape(T + 1, 33, 6), np.r_[np.where(k > b, k - T, k), first]
def denser(J, x, ph, up):
    """More frames than photos: the joints between two photos lie on a smooth curve through the photos around them (up = 2: 30 photos -> 60 frames)."""
    from scipy.interpolate import CubicSpline
    n = len(x); t = np.arange((n - 1) * up + 1) / up; loop = bool(J.get("loop")); y = CubicSpline(np.arange(n), x, axis=0, bc_type="periodic" if loop else "not-a-knot")(t)
    k = ph[0] + t; b = ph.max(); T = n - 1
    if loop: k = np.where(k > b, k - T, k); k[-1] = ph[0]
    return y, k
def poses(J, x, ph, k30=1., up=1):
    """Joints -> rotation of every part in every frame, planted feet, hips' path."""
    import solve; from solve import unit, basis, swing, chain, heading, X, Y, Z, SIDE; from r15 import ORDER, THIGH, SHIN, TALL, rot, locals_, m2q; from scipy.ndimage import gaussian_filter1d, median_filter
    N = len(x); loop = bool(J.get("loop")); mode = "wrap" if loop else "nearest"; sm = J.get("smooth", 1)
    def soft(a, s, k=k30):
        s = s * k
        return soft_(a, s)
    def soft_(a, s):                                         # smoothing that knows that the last frame of a loop is the first one again
        a = np.asarray(a, float)
        if s <= 0: return a
        return np.concatenate([(g := gaussian_filter1d(a[:-1], s, axis=0, mode="wrap")), g[:1]]) if loop else gaussian_filter1d(a, s, axis=0, mode="nearest")
    uv, W = x[..., :2], x[..., 3:]; id_ = {"r": dict(s=12, e=14, w=16, p=18, i=20, h=24, k=26, a=28, l=30, t=32), "l": dict(s=11, e=13, w=15, p=17, i=19, h=23, k=25, a=27, l=29, t=31)}
    near = np.ones(N)
    if J.get("walk"):                                        # size in every frame against the middle one: picture points against the tracker's metres
        a, b = (q[:, 11:] - q[:, 11:].mean(1, keepdims=True) for q in (uv, W[..., :2])); near = (a * b).sum((1, 2)) / (b * b).sum((1, 2)); near = soft(median_filter(near, int(round(4 * k30)) * 2 + 1, mode=mode), 4); near /= np.median(near)
    seen = lambda a, b: np.linalg.norm(uv[:, b] - uv[:, a], axis=1) / near; el = lambda a, b: np.degrees(np.arctan2(-(W[:, b, 2] - W[:, a, 2]), np.linalg.norm(W[:, b, :2] - W[:, a, :2], axis=1)))
    bias = lambda e: .8 * np.percentile(np.abs(e), 10)       # trackers bend the knees of people who stand straight: the straightest legs count as straight
    full = {}; D = {}
    for a, b, part, mix in (("s", "e", "ua", .9), ("e", "w", "la", .9), ("h", "k", "th", .5), ("k", "a", "sh", .5)):
        full[part] = max(np.percentile(seen(id_[q][a], id_[q][b]), 98) for q in id_) * .94    # length in the picture when the limb is flat to the camera
        for q in id_:                                       # which way it goes comes from the picture, how much it points to the camera from the tracker and from how short it looks
            i, j = id_[q][a], id_[q][b]; t = el(i, j); s = np.degrees(np.arccos(np.clip(seen(i, j) / full[part], 0, 1))) * np.tanh(t / 10); e = (1 - mix) * t + mix * (s if part in ("th", "sh") else np.sign(t) * np.minimum(np.abs(t), np.abs(s) / np.maximum(np.tanh(np.abs(t) / 10), .05))); e = np.sign(e) * np.maximum(0, np.abs(e) - bias(e)) if part in ("th", "sh") else e; e = np.radians(soft(e, .6 * sm)); d = uv[:, j] - uv[:, i]; d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
            D[q + part] = np.column_stack([-d[:, 0] * np.cos(e), -d[:, 1] * np.cos(e), -np.sin(e)])
    straight = {q: np.zeros(N) for q in id_}
    for p, l, q in J.get("straight", []):                    # legs that are straight to the eye though the tracker bends them away from the camera: hip to ankle, flat to the picture
        w = np.clip(np.minimum(ph - p, (l - ph) if l < ph.max() else np.inf) / 6 + 1, 0, 1); w = w * w * (3 - 2 * w); straight[q] = np.maximum(straight[q], w); d = uv[:, id_[q]["a"]] - uv[:, id_[q]["h"]]; d = np.column_stack([-d, np.zeros(N)]) / np.linalg.norm(d, axis=1, keepdims=True)
        for part in ("th", "sh"): e = D[q + part] * (1 - w[:, None]) + d * w[:, None]; D[q + part] = e / np.linalg.norm(e, axis=1, keepdims=True)
    H = (full["th"] + full["sh"]) / .491; R = lambda p: np.column_stack([-p[:, 0], -p[:, 1], p[:, 2]])      # tracker axes -> Roblox axes
    neck, hip = (uv[:, 11] + uv[:, 12]) / 2, (uv[:, 23] + uv[:, 24]) / 2; nw, hw = (W[:, 11] + W[:, 12]) / 2, (W[:, 23] + W[:, 24]) / 2
    lean = np.degrees(np.arctan2(-(nw - hw)[:, 2], np.linalg.norm((nw - hw)[:, :2], axis=1))); lean = soft(np.clip(.7 * (lean - np.median(lean)), -8, 30), 1.5 * sm)     # the tracker always sees people leaning forward: its middle value counts as upright
    yaw = {n: soft(np.degrees(np.arctan2(W[:, a, 2] - W[:, b, 2], W[:, a, 0] - W[:, b, 0])), 1.2 * sm) for n, a, b in (("U", 11, 12), ("L", 23, 24))}
    tilt = {n: soft(np.arctan2(uv[:, a, 1] - uv[:, b, 1], np.maximum(np.abs(uv[:, a, 0] - uv[:, b, 0]), 1)) * k, sm) for n, a, b, k in (("U", 11, 12, .6), ("L", 23, 24, .8))}
    ear = R(W[:, 8] - W[:, 7]); f = R(W[:, 0] - (W[:, 7] + W[:, 8]) / 2); hy = np.degrees(np.arctan2(-f[:, 0], -f[:, 2])); hp = np.degrees(np.arctan2(f[:, 1], np.hypot(f[:, 0], f[:, 2]))); hr = np.degrees(np.arctan2(ear[:, 1], np.hypot(ear[:, 0], ear[:, 2])))
    hy, hp, hr = soft(hy, 1.3 * sm), soft(hp - J.get("head_level", np.percentile(hp, 60)), 1.3 * sm), soft(hr, 1.3 * sm)
    if J.get("head"):                                       # angles read by eye, for hoods, masks and helmets that fool the tracker: [[photo, yaw, pitch, roll], ...]
        from scipy.interpolate import PchipInterpolator
        h = np.array(J["head"], float); T = N - 1; o = np.argsort(k0 := (h[:, 0] - ph[0]) * up % T if loop else (h[:, 0] - ph[0]) * up); h, k0 = h[o], k0[o]; u = np.r_[True, np.diff(k0) > 0]; h, k0 = h[u], k0[u]
        if loop: h, k0 = np.vstack([h[-2:], h, h[:2]]), np.r_[k0[-2:] - T, k0, k0[:2] + T]
        hy, hp, hr = PchipInterpolator(k0, h[:, 1:])(np.clip(np.arange(N), k0[0], k0[-1])).T
    plant, F = {}, {}; low = {q: np.maximum(uv[:, k["l"], 1], uv[:, k["t"], 1]) for q, k in id_.items()}; ground = np.percentile(np.concatenate(list(low.values())), 75); slack = .035
    still = lambda q, lim: np.linalg.norm(np.gradient(uv[:, id_[q]["t"]], axis=0), axis=1) * k30 < lim * H * near
    if J.get("walk"):                                        # the floor sinks in the picture as the dancer comes nearer: wherever the lower foot rests, there is the floor
        y = np.maximum(low["r"], low["l"]); rest = np.where(low["r"] > low["l"], still("r", .006), still("l", .006)) & ~np.any([(ph >= p) & (ph <= q) for p, q, *_ in J.get("hidden", [])] or [np.zeros(N, bool)], axis=0)
        rest = median_filter(rest.astype(int), int(round(2 * k30)) * 2 + 1, mode=mode) > 0
        if not rest.any(): sys.exit("walk: no photo with a resting foot, so the floor is unknown")
        ground = soft(np.interp(np.arange(N), np.flatnonzero(rest), y[rest]), 2); slack = .06
    for q, k in id_.items():
        v2 = np.linalg.norm(np.gradient(uv[:, k["t"]], axis=0), axis=1) * k30; on = (low[q] > ground - slack * H * near) & (v2 < .012 * H * near); plant[q] = median_filter(on.astype(int), int(round(2 * k30)) * 2 + 1, mode=mode) > 0; plant[q] |= (straight[q] > .5) & still(q, .012); F[q] = R(soft(W[:, k["t"]] - W[:, k["l"]], sm))
    down = lambda f: np.degrees(np.arctan2(-f[:, 1], np.hypot(f[:, 0], f[:, 2]))); flat = {q: np.percentile(down(F[q])[plant[q]], 25) if plant[q].any() else 25 for q in F}        # a foot flat on the floor seems to point down, because of the camera's height
    G = []
    for n in range(N):
        up = unit(np.array([-(neck - hip)[n, 0], -(neck - hip)[n, 1], 0.])); a = np.radians(lean[n]); up = unit(up * np.cos(a) - Z * np.sin(a)); g = {}
        for part, k in (("LowerTorso", "L"), ("UpperTorso", "U")):
            h = np.cross(heading(yaw[k][n]), Y); t = np.clip(tilt[k][n], -.6, .6); h = unit(h * np.cos(t) + Y * np.sin(t)); y = unit((up if k == "U" else unit(up + Y)) - h * (up @ h if k == "U" else unit(up + Y) @ h)); g[part] = np.column_stack([h, y, np.cross(h, y)])
        g["Head"] = rot(Z, np.clip(hr[n], -30, 30)) @ basis(np.cross(heading(hy[n]), Y), Y) @ rot(X, np.clip(hp[n], -60, 45))
        for q, S in SIDE.items():
            k = id_[q]; g[S + "UpperArm"], g[S + "LowerArm"] = chain(g["UpperTorso"], D[q + "ua"][n], D[q + "la"][n], False); g[S + "UpperLeg"], g[S + "LowerLeg"] = chain(g["LowerTorso"], D[q + "th"][n], D[q + "sh"][n], True)
            h = unit(R(((W[n, k["i"]] + W[n, k["p"]]) / 2 - W[n, k["w"]])[None])[0]); d2 = D[q + "la"][n]; h = unit(h * (1, 1, .4) + d2 * (0, 0, .6)); a = np.degrees(np.arccos(np.clip(h @ d2, -1, 1))); h = unit(d2 + (h - d2) * min(1, 60 / max(a, 1)) * .8); g[S + "Hand"] = swing(g[S + "LowerArm"], h)
            f = rot(X, flat[q]) @ F[q][n]; pitch = down(f[None])[0]; fy = np.array([f[0], 0, f[2]])
            if plant[q][n]: pitch = max(0, pitch - 8); fy = unit(fy); g[S + "Foot"] = basis(np.cross(fy, Y), Y) @ rot(X, -min(pitch, 50))
            else: s = -D[q + "sh"][n]; f = unit(f); y = unit(s - f * (s @ f) + 1e-3 * Y); r = np.cross(f, y); g[S + "Foot"] = np.column_stack([r, y, -f])
        G.append(g)
    T = [locals_(g) for g in G]; Q = {}
    for n in ORDER:
        q = np.array([m2q(t[n]) for t in T])
        for i in range(1, N): q[i] *= 1 if q[i] @ q[i - 1] >= 0 else -1
        q = soft(q, sm * (1.6 if "Hand" in n or "Foot" in n else .8)); Q[n] = q / np.linalg.norm(q, axis=1, keepdims=True)
    s = (THIGH + SHIN) / (full["th"] + full["sh"]); gx = -(hip[:, 0] - hip[0, 0]) * s; gz = np.zeros(N); air = np.maximum(0, (ground - np.maximum(low["r"], low["l"])) / near / H - (.03 if J.get("walk") else slack)) * TALL
    if J.get("walk"): gx = -(hip[:, 0] - J["walk"][1]) / near * s; gz = J["walk"][0] * s / near; gx, gz = gx - gx[0], gz - gz[0]
    print("height in the photos", round(H), "px | planted:", {q: f"{p.mean():.0%}" for q, p in plant.items()}, "| off the floor:", f"{(air > 0).mean():.0%}", "| flat foot looks", {q: round(float(a)) for q, a in flat.items()}, "deg down")
    return Q, soft(gx, sm), soft(gz, sm), soft(air, sm), plant
def main(P):
    import solve
    J = json.load(open(P + "/dance.json")) if os.path.exists(P + "/dance.json") else {}; I, v, gap = joints(P); print(len(I), "photos tracked | normal against mirrored, median px:", {n: round(float(np.median(gap[:, [k, k + 1]])), 1) for n, k in (("shoulder", 11), ("elbow", 13), ("wrist", 15), ("hip", 23), ("knee", 25), ("ankle", 27), ("toe", 31))})
    if J.get("loop"): T, e, u = period(P, I, v); print(f"best repeat {T} photos (joints differ {e:.1f} px, other shifts {u:.0f})")
    fps = json.load(open(P + "/Photos/photos.json"))["fps"]; k30 = fps / 30; x, ph = signals(J, I, v, k30); up = max(1, int(round(J.get("fps", fps) / fps)))
    if up > 1: x, ph = denser(J, x, ph, up); fps *= up; k30 *= up; print(f"{up - 1} of every {up} frames calculated between the photos")
    Q, gx, gz, air, lock = poses(J, x, ph, k30, up); os.makedirs(P + "/Out", exist_ok=True); N = len(x)
    st = J.get("pictures", int(round(6 * k30))); keys = [{"photo": int(ph[f]), "frame": f} for f in range(0, N, st)]; M = solve.finish(J.get("name", "Dance"), int(round(fps)), bool(J.get("loop")), Q, gx, gz, air, lock, keys, J.get("mirror"), J.get("dip", 0)); json.dump(M, open(P + "/Out/motion.json", "w"))
    c = {"rs": 12, "re": 14, "rw": 16, "ls": 11, "le": 13, "lw": 15, "rh": 24, "rk": 26, "ra": 28, "lh": 23, "lk": 25, "la": 27}; json.dump({"poses": [{"photo": k["photo"], "pts": {n: np.round(x[k["frame"], i, :2], 1).tolist() for n, i in c.items()}} for k in keys], "frames": [float(p) for p in ph]}, open(P + "/Out/tracked.json", "w"))
    mv = np.array(M["move"]); print(N, "frames,", round((N - 1) / fps, 2), "s, every frame tracked | travel in studs: side", np.ptp(mv[:, 0]).round(2), "up", np.ptp(mv[:, 1]).round(2))
if __name__ == "__main__":
    P = os.path.abspath(sys.argv[1])
    detect(P, int(sys.argv[3]), int(sys.argv[4]), sys.argv[5] == "1") if "worker" in sys.argv else main(P)
