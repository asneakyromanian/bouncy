"""POSES.json (joints read from the photos) -> MOTION.json (R15 joint rotations, 30 per second).
  python solve.py POSES.json MOTION.json          the format is in references/marking.md"""
import sys, json, os
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r15 import *
X, Y, Z = np.eye(3); WARN, NODEPTH = [], []
SIDE = {"r": "Right", "l": "Left"}
def heading(yaw): a = np.radians(yaw); return np.array([-np.sin(a), 0, -np.cos(a)])       # 0 = to the camera, 90 = to the picture's right
def basis(x, y):
    """Rotation with this up axis and an X axis as near as possible to x."""
    y = unit(y); x = unit(x - y * (x @ y)); return np.column_stack([x, y, np.cross(x, y)])
def limb(P, a, b, L, dep, s, what):
    u, v = P[b][0] - P[a][0], P[b][1] - P[a][1]; d = np.array([-u, -v, 0.]) / s; p = np.linalg.norm(d[:2]) / L
    if isinstance(dep, (int, float)) and not isinstance(dep, bool): e = np.radians(dep); return unit(unit(d) * np.cos(e) + np.array([0, 0, -np.sin(e)]))
    if p > 1.2: WARN.append(f"{what}: {p:.2f} times too long, check its two points (or height_px)")
    if dep in ("+", "-"): return unit(unit(d) * min(p, 1) + np.array([0, 0, -1 if dep == "+" else 1]) * np.sqrt(max(0, 1 - min(p, 1) ** 2)))
    if dep is None and what[-1] == "a" and what[-3:] != "ine": NODEPTH.append(what[6:])
    elif p < .8: WARN.append(f"{what}: only {p:.2f} of its length is visible, so it points to or from the camera; give its depth")
    return unit(d)
def swing(R, d):
    """R turned the shortest way so that its -Y axis points along d."""
    a = -R[:, 1]; c = np.cross(a, d); s, k = np.linalg.norm(c), a @ d
    return (rot(c, np.degrees(np.arctan2(s, k))) if s > 1e-6 else np.eye(3) if k > 0 else rot(R[:, 2], 180)) @ R
def chain(R, d1, d2, leg):
    """Rotations of the upper and lower part from their directions. The bend decides only a part of the twist, and nothing when the limb is almost
    straight: the bend's plane is unsure there, and a block limb that spins around itself looks wrong. The directions always stay exact."""
    U = swing(R, d1); h = np.cross(d2, d1) if leg else np.cross(d1, d2); s = np.linalg.norm(h); w = np.clip((s - .3) / .5, 0, 1); h = unit(h)
    t = np.degrees(np.arctan2(np.cross(U[:, 0], h) @ -d1, U[:, 0] @ h))
    if leg: w *= np.clip((140 - abs(t)) / 50, 0, 1)    # a knee cannot bend forwards: the points are a little off
    U = rot(-d1, w * 48 * np.sin(np.radians(t))) @ U; return U, swing(U, d2)
def pose(k, J, s):
    P = {n: np.array(v, float) for n, v in k["pts"].items()}; B = BODY[J.get("body", "human")]; dep = k.get("depth", {}); nm = f"photo {k['photo']} "
    P["neck"], P["hip"] = (P["rs"] + P["ls"]) / 2, (P["rh"] + P["lh"]) / 2
    up = -limb(P, "neck", "hip", B["spine"], -k.get("lean", 0), s, nm + "spine"); G = {}
    cy = k.get("chest_yaw", 0); hy = k.get("hips_yaw", cy)
    for part, a, b, yaw in (("LowerTorso", "rh", "lh", hy), ("UpperTorso", "rs", "ls", cy)):
        x = np.cross(heading(yaw), Y); d = P[a] - P[b]; key = "hips_tilt" if part[0] == "L" else "chest_tilt"
        t = np.radians(k[key]) if key in k else np.arctan2(-d[1], max(abs(d[0]), .5 * np.hypot(*d))) if abs(np.cos(np.radians(yaw))) > .5 else None
        if t is not None and part[0] == "U" and key not in k: t = None if J.get("body") == "r15" else t * .6        # a raised arm lifts the shoulder without tilting the chest
        if t is None: G[part] = basis(x, up)
        else: t = np.clip(t, -.7, .7); x = unit(x * np.cos(t) + Y * np.sin(t)); y = unit(up - x * (up @ x)); G[part] = np.column_stack([x, y, np.cross(x, y)])
    h = k.get("head", {}); f, r = h.get("yaw", cy), np.radians(h.get("roll", 0)); H = basis(np.cross(heading(f), Y), Y) @ rot(X, h.get("pitch", 0)); G["Head"] = rot(Z, np.degrees(r)) @ H
    for q, S in SIDE.items():
        d1 = limb(P, q + "s", q + "e", B["ua"], dep.get(q + "ua"), s, nm + q + "ua"); d2 = limb(P, q + "e", q + "w", B["la"], dep.get(q + "la"), s, nm + q + "la")
        G[S + "UpperArm"], G[S + "LowerArm"] = chain(G["UpperTorso"], d1, d2, False); G[S + "Hand"] = G[S + "LowerArm"] @ rot(X, k.get("hand", {}).get(q, 0))
        d1 = limb(P, q + "h", q + "k", B["th"], dep.get(q + "th"), s, nm + q + "th"); d2 = limb(P, q + "k", q + "a", B["sh"], dep.get(q + "sh"), s, nm + q + "sh")
        G[S + "UpperLeg"], G[S + "LowerLeg"] = chain(G["LowerTorso"], d1, d2, True); x = G[S + "LowerLeg"][:, 0]
        if q.upper() in k.get("floor", "RL"): t = k.get("toes", {}).get(q); fw = heading(t) if t is not None else unit(np.cross(Y, x) * (1, 0, 1)); G[S + "Foot"] = basis(np.cross(fw, Y), Y) @ rot(X, -k.get("heel", {}).get(q, 0))
        else: G[S + "Foot"] = G[S + "LowerLeg"] @ rot(X, -k.get("point", {}).get(q, 20))
    return G
def leg_ik(G, S, hip, ankle):
    d = ankle - hip; L = np.clip(np.linalg.norm(d), .2, THIGH + SHIN - 1e-3); u = unit(d); knee = -G[S + "UpperLeg"][:, 1] * THIGH; pole = knee - u * (knee @ u)
    if np.linalg.norm(pole) < .05: pole = -G[S + "UpperLeg"][:, 2] - u * (-G[S + "UpperLeg"][:, 2] @ u)
    c = np.clip((THIGH ** 2 + L ** 2 - SHIN ** 2) / (2 * THIGH * L), -1, 1); k = (u * c + unit(pole) * np.sqrt(1 - c * c)) * THIGH
    G[S + "UpperLeg"], G[S + "LowerLeg"] = swing(G[S + "UpperLeg"], unit(k)), swing(G[S + "LowerLeg"], unit(u * L - k))
def solve(J):
    K = [dict(k) for k in J["poses"]]; by = {k["photo"]: k for k in K}; t0 = K[0]["photo"]; rate = J["photo_fps"]
    for i, k in enumerate(K):
        if "same_as" in k: K[i] = {**by[k["same_as"]], **{a: b for a, b in k.items() if a != "same_as"}}
    s = float(J["height_px"]); fps = J.get("fps", 30); t = np.array([(k["photo"] - t0) / rate for k in K])
    if (np.diff(t) <= 0).any(): sys.exit("photo numbers must go up")
    GK, done = [], {}
    for k, raw in zip(K, J["poses"]):                  # a repeated pose is copied, not solved again, so that a loop closes exactly
        g = done[raw["same_as"]] if "same_as" in raw else pose(k, J, s * k.get("zoom", 1)); done[k["photo"]] = g; GK.append(g)
    TK = [locals_(g) for g in GK]; Q = {n: np.array([m2q(x[n]) for x in TK]) for n in ORDER}
    for n, q in Q.items():
        for i in range(1, len(q)):
            if q[i] @ q[i - 1] < 0: q[i] *= -1
            a = 2 * np.degrees(np.arccos(min(1, abs(q[i] @ q[i - 1]))))
            if a > 130: WARN.append(f"photo {K[i - 1]['photo']} to {K[i]['photo']}: {n} turns {a:.0f} degrees; mark a photo in between")
    loop, T = J.get("loop", False), t[-1]; N = int(round(T * fps)) + 1; tt = np.minimum(np.arange(N) / fps, T)
    def curve(v):
        v = np.asarray(v, float).reshape(len(t), -1)
        if len(t) == 1: return np.repeat(v, N, 0)
        if loop and len(t) > 2:
            sg = np.where((v[-1] @ v[0]) < 0, -1, 1) if v.shape[1] == 4 else 1; off = 0 if v.shape[1] == 4 else v[-1] - v[0]
            return PchipInterpolator(np.r_[t[-2] - T, t, T + t[1]], np.vstack([v[-2] * sg - off, v, v[1] * sg + off]))(tt)
        return PchipInterpolator(t, v)(tt)
    QF = {n: curve(q) for n, q in Q.items()}; mid = np.array([(np.array(k["pts"]["rh"], float) + k["pts"]["lh"]) / 2 for k in K]); gx = curve(-(mid[:, 0] - mid[0, 0]) / s * TALL)[:, 0]; gz = curve([-k.get("near", 0) * TALL for k in K])[:, 0]; air = curve([k.get("air", 0) * TALL for k in K])[:, 0]
    seg = np.clip(np.searchsorted(t, tt, "right") - 1, 0, max(0, len(t) - 2)); lock = {}
    for q in SIDE:
        on = [q.upper() in k.get("floor", "RL") for k in K]; pt = np.array([k["pts"][q + "a"] for k in K], float); ok = [on[i] and on[i + 1] and np.linalg.norm(pt[i + 1] - pt[i]) < .05 * s and not k_slide(K, i, q) for i in range(len(K) - 1)] or [on[0]]; lock[q] = np.array(ok)[seg]
    keys = [{"photo": k["photo"], "frame": int(round(x * fps))} for k, x in zip(K, t)]
    return finish(J.get("name", "Dance"), fps, loop, QF, gx, gz, air, lock, keys, J.get("mirror"))
def finish(name, fps, loop, QF, gx, gz, air, lock, keys, mirror=False, dip=0):
    """Joint rotations and the hips' path -> feet on the floor, planted feet that do not slide, a closed loop, and the dance as motion.json.
    dip: how far the corner of a tilted shin block may sink into the floor (studs), so that it does not lift the feet off it; a shin that would sink deeper lifts its own leg, not the body."""
    lowest = lambda G, C, d=0: min(corners(n, G, C)[:, 1].min() + (d if "LowerLeg" in n else 0) for n in ORDER)
    N = len(gx); k30 = fps / 30; SEAM = int(round(8 * k30))        # the smoothing is meant for 30 frames a second; k30 keeps it the same in seconds
    mode = "wrap" if loop else "nearest"; hop = gaussian_filter1d(np.where(np.any(list(lock.values()), 0), 0, np.maximum(0, air)), .7 * k30, mode=mode)       # added after the hips are eased, which would flatten a short hop
    F, root, anchor = [], np.zeros((N, 3)), {}; rel = []
    for f in range(N):
        G = globals_({n: q2m(QF[n][f]) for n in ORDER}); F.append(G); C = fk(G, (0, 0, 0)); rel.append({q: C[S + "Foot"] + G[S + "Foot"] @ PARTS[S + "Foot"][2] for q, S in SIDE.items()})
        low = lowest(G, C, 9 if dip else 0); root[f, 1] = -low
        g = np.array([gx[f], gz[f]]); prev = root[f - 1, [0, 2]] if f else g; on = [q for q in SIDE if lock[q][f] and q in anchor]
        if on: xz = np.mean([anchor[q] - rel[f][q][[0, 2]] for q in on], 0)
        else: xz = prev + (g - np.array([gx[f - 1], gz[f - 1]]) if f else 0); xz = xz + (g - xz) * (1 - .88 ** (1 / k30))
        root[f, [0, 2]] = xz
        for q in SIDE:
            if not lock[q][f]: anchor.pop(q, None)
            elif q not in anchor: anchor[q] = xz + rel[f][q][[0, 2]]
    if loop: root[:, [0, 2]] -= np.outer(np.arange(N) / max(1, N - 1), root[-1, [0, 2]] - root[0, [0, 2]])
    root[:, [0, 2]] = gaussian_filter1d(root[:, [0, 2]], 1.5 * k30, axis=0, mode=mode); hold = {}
    for f, G in enumerate(F):
        C = fk(G, root[f]); low = 0
        for q, S in SIDE.items():                       # hips come down until every planted leg can reach the floor
            if not lock[q][f]: continue
            hip = C["LowerTorso"] + G["LowerTorso"] @ PARTS[S + "UpperLeg"][1]; at = root[f] + rel[f][q]; at[1] -= corners(S + "Foot", G, C)[:, 1].min(); d = at - hip
            low = max(low, hip[1] - at[1] - np.sqrt(max(.1, (THIGH + SHIN - .004) ** 2 - d[0] ** 2 - d[2] ** 2)))
        root[f, 1] -= low
    r = max(1, int(round(3 * k30))); w = np.exp(-.5 * (np.arange(-r, r + 1) / (r / 2)) ** 2); w /= w.sum(); pad = "wrap" if loop else "edge"; y = root[:-1, 1] if loop else root[:, 1]      # the hips ease into a dip instead of dropping in one frame, and never sit higher than the legs reach
    y = np.convolve(np.lib.stride_tricks.sliding_window_view(np.pad(y, 2 * r, mode=pad), 2 * r + 1).min(1), w, "valid"); root[:, 1] = (np.r_[y, y[:1]] if loop else y) + hop
    for f, G in enumerate(F):
        C = fk(G, root[f])
        for q, S in SIDE.items():
            if not lock[q][f]: hold.pop(q, None); continue
            hip = C["LowerTorso"] + G["LowerTorso"] @ PARTS[S + "UpperLeg"][1]; hold.setdefault(q, (root[f] + rel[f][q])[[0, 2]]); drop = (corners(S + "Foot", G, C)[:, 1].min() - (root[f] + rel[f][q])[1])
            leg_ik(G, S, hip, np.array([hold[q][0], -drop, hold[q][1]]))
        for q, S in SIDE.items():                       # a foot in the air never goes through the floor
            for _ in range(3):
                C = fk(G, root[f]); under = corners(S + "Foot", G, C)[:, 1].min()
                if lock[q][f] or under > -.002: break
                leg_ik(G, S, C["LowerTorso"] + G["LowerTorso"] @ PARTS[S + "UpperLeg"][1], C[S + "Foot"] + G[S + "Foot"] @ PARTS[S + "Foot"][2] - (0, under, 0))
            for _ in range(4 if dip else 0):
                C = fk(G, root[f]); u = corners(S + "LowerLeg", G, C)[:, 1].min() + dip
                if u > -.002: break
                leg_ik(G, S, C["LowerTorso"] + G["LowerTorso"] @ PARTS[S + "UpperLeg"][1], C[S + "Foot"] + G[S + "Foot"] @ PARTS[S + "Foot"][2] - (0, u, 0))
    out = [locals_(g) for g in F]; qs = {n: np.array([m2q(x[n]) for x in out]) for n in ORDER}
    if loop and N > 12 * k30:                                  # what the foot lock left open at the seam is closed over the last frames
        c = np.linspace(0, 1, SEAM + 1)[1:, None]; c = c * c * (3 - 2 * c); root[-SEAM:] += c * (root[0] - root[-1])
        for n, q in qs.items():
            for i in range(1, N): q[i] *= 1 if q[i] @ q[i - 1] >= 0 else -1
            q[-SEAM:] += c * (q[0] * (1 if q[0] @ q[-1] >= 0 else -1) - q[-1]); q /= np.linalg.norm(q, axis=1, keepdims=True)
    for n, q in qs.items():                             # a foot that lands or lets go does not jerk the leg
        for i in range(1, N): q[i] *= 1 if q[i] @ q[i - 1] >= 0 else -1
        if "Leg" in n or "Foot" in n:
            if loop and q[0] @ q[-1] > 0: q[:-1] = gaussian_filter1d(q[:-1], k30, axis=0, mode="wrap"); q[-1] = q[0]
            elif not loop: q[:] = gaussian_filter1d(q, k30, axis=0, mode="nearest")
            q /= np.linalg.norm(q, axis=1, keepdims=True)
    under = np.zeros(N)                                  # what is still below the floor lifts the body, gently and before it happens
    for f in range(N): g = globals_({n: q2m(qs[n][f]) for n in ORDER}); C = fk(g, root[f]); under[f] = lowest(g, C, dip)
    u = np.maximum(0, -.002 - under); u = u[:-1] if loop else u; u = np.convolve(np.lib.stride_tricks.sliding_window_view(np.pad(u, 2 * r, mode=pad), 2 * r + 1).max(1), w, "valid"); root[:, 1] += np.r_[u, u[:1]] if loop else u
    if mirror:
        sw = lambda n: n.replace("Right", "#").replace("Left", "Right").replace("#", "Left"); qs = {sw(n): q * (1, 1, -1, -1) for n, q in qs.items()}; root = root * (-1, 1, 1)
    move = root - (root[0, 0], REST_Y, root[0, 2])
    return {"name": name, "fps": fps, "loop": bool(loop), "keys": keys, "rot": {n: np.round(qs[n], 6).tolist() for n in ORDER}, "move": np.round(move, 5).tolist()}
def k_slide(K, i, q): return q.upper() in K[i].get("slide", "") or q.upper() in K[i + 1].get("slide", "")
if __name__ == "__main__":
    J = json.load(open(sys.argv[1])); M = solve(J); json.dump(M, open(sys.argv[2], "w")); mv = np.array(M["move"])
    print(len(M["keys"]), "key poses,", len(mv), "frames,", round((len(mv) - 1) / M["fps"], 2), "s | travel in studs: side", np.ptp(mv[:, 0]).round(2), "up", np.ptp(mv[:, 1]).round(2), "depth", np.ptp(mv[:, 2]).round(2))
    if NODEPTH: print("CHECK arms without a depth, drawn flat in the picture (write 0 if that is right):", ", ".join(NODEPTH))
    for w in dict.fromkeys(WARN): print("CHECK", w)
