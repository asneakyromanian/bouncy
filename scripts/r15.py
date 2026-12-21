"""The Roblox R15 block character: sizes and joint places in studs, and where every part ends up for a given pose.
Roblox axes: X = the character's right, Y = up, -Z = the way the character faces. Needs numpy only."""
import numpy as np
# part: (parent, joint place on the parent, joint place on the part, size)
PARTS = {
    "LowerTorso": (None, (0, 0, 0), (0, -.2, 0), (2, .4, 1)),
    "UpperTorso": ("LowerTorso", (0, .2, 0), (0, -.8, 0), (2, 1.6, 1)),
    "Head": ("UpperTorso", (0, .8, 0), (0, -.6, 0), (1.2, 1.2, 1.2)),
    "RightUpperArm": ("UpperTorso", (1, .563, 0), (-.5, .394, 0), (1, 1.169, 1)),
    "RightLowerArm": ("RightUpperArm", (0, -.334, 0), (0, .259, 0), (1, 1.052, 1)),
    "RightHand": ("RightLowerArm", (0, -.501, 0), (0, .125, 0), (1, .3, 1)),
    "RightUpperLeg": ("LowerTorso", (.5, -.2, 0), (0, .421, 0), (1, 1.217, 1)),
    "RightLowerLeg": ("RightUpperLeg", (0, -.401, 0), (0, .379, 0), (1, 1.193, 1)),
    "RightFoot": ("RightLowerLeg", (0, -.547, 0), (0, .102, 0), (1, .3, 1)),
}
for _n in [n for n in PARTS if n.startswith("Right")]:
    _p, _a, _b, _s = PARTS[_n]; PARTS[_n.replace("Right", "Left")] = (_p.replace("Right", "Left"), (-_a[0], *_a[1:]), (-_b[0], *_b[1:]), _s)
PARTS = {k: (p, np.array(a, float), np.array(b, float), np.array(s, float)) for k, (p, a, b, s) in PARTS.items()}
ORDER = list(PARTS); REST_Y = 2.0          # height of the root joint (bottom of LowerTorso) above the floor when standing
THIGH, SHIN, TALL = .822, .926, 5.2
# lengths between joints as parts of the standing height: a person, and the block character itself (for videos of Roblox dances)
BODY = {"human": dict(ua=.172, la=.157, th=.245, sh=.246, spine=.288), "r15": dict(ua=.728 / TALL, la=.76 / TALL, th=THIGH / TALL, sh=SHIN / TALL, spine=1.763 / TALL)}
def unit(v): n = np.linalg.norm(v); return v / n if n > 1e-9 else v * 0
def fk(G, root):
    """Centres of all parts. G = {part: 3x3 rotation in the root's space}, root = place of the root joint."""
    C = {}
    for n, (p, a, b, _) in PARTS.items(): C[n] = (np.asarray(root, float) if p is None else C[p] + G[p] @ a) - G[n] @ b
    return C
def corners(n, G, C): h = PARTS[n][3] / 2; return np.array([C[n] + G[n] @ (h * (x, y, z)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
def q2m(q):
    w, x, y, z = q / np.linalg.norm(q); return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
def m2q(m):
    K = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0], [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0], [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], np.trace(m)]]) / 3
    v = np.linalg.eigh(K)[1][:, 3]; q = v[[3, 0, 1, 2]]; return q if q[0] >= 0 else -q
def rot(axis, deg): a = unit(np.array(axis, float)) * np.sin(np.radians(deg) / 2); return q2m(np.array([np.cos(np.radians(deg) / 2), *a]))
def globals_(T):
    G = {}
    for n, (p, *_) in PARTS.items(): G[n] = T[n] if p is None else G[p] @ T[n]
    return G
def locals_(G): return {n: G[n] if p is None else G[p].T @ G[n] for n, (p, *_) in PARTS.items()}
