"""Writes the dance on the armature 'R15' as a Roblox KeyframeSequence. It reads the bones, so changes made by hand in Blender are kept.
  blender -b NAME.blend --python export.py -- OUT.rbxmx [loop]
It also reads a user's own rig, as long as its armature has bones with the 15 part names."""
import bpy, sys, os, math
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r15 import PARTS, ORDER, REST_Y
import userrig
def transforms(R):
    """Rotation of every joint relative to its parent part, and the LowerTorso's shift, in Roblox axes."""
    C, k = userrig.axes(R); Ci = C.transposed(); W = {n: R.pose.bones[n].matrix @ R.pose.bones[n].bone.matrix_local.inverted() for n in ORDER}; D = {n: Ci @ w.to_3x3().normalized() @ C for n, w in W.items()}
    root = C @ Vector((0, REST_Y * k, 0)); s = Ci @ (W["LowerTorso"] @ root - root) / k; return {n: (D[p].transposed() @ D[n] if p else D[n], Vector() if p else s) for n, (p, *_) in PARTS.items()}
def check(R, M):
    """Largest difference between what the body really does and the solved dance: degrees, studs."""
    from mathutils import Quaternion
    sc = bpy.context.scene; a = d = 0
    for f in range(len(M["move"])):
        sc.frame_set(f); T = transforms(R); d = max(d, (T["LowerTorso"][1] - Vector(M["move"][f])).length)
        for n in ORDER: x = (T[n][0].transposed() @ Quaternion(M["rot"][n][f]).to_matrix()).to_quaternion(); a = max(a, 2 * math.degrees(math.atan2(Vector(x[1:]).length, abs(x[0]))))
    print(f"CHECKED body against the solved dance over {len(M['move'])} frames: at most {a:.3f} degrees and {d:.4f} studs off"); return a, d
def write(R, path, loop):
    sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; ref = [0]; kids = {n: [c for c in ORDER if PARTS[c][0] == n] for n in ORDER}
    def item(cls, name, props, inner=""): ref[0] += 1; return f'<Item class="{cls}" referent="R{ref[0]}"><Properties><string name="Name">{name}</string>{props}</Properties>{inner}</Item>\n'
    def cf(m, t): return '<CoordinateFrame name="CFrame"><X>%.5f</X><Y>%.5f</Y><Z>%.5f</Z>' % tuple(t) + "".join("<R%d%d>%.6f</R%d%d>" % (i, j, m[i][j], i, j) for i in range(3) for j in range(3)) + "</CoordinateFrame>"
    def one(n, T): return item("Pose", n, cf(*T[n]) + '<float name="Weight">1</float>', "".join(one(c, T) for c in kids[n]))
    keys = []
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f); T = transforms(R); keys.append(item("Keyframe", "Keyframe", '<float name="Time">%.5f</float>' % ((f - sc.frame_start) / fps), item("Pose", "HumanoidRootPart", cf(Matrix.Identity(3), Vector()) + '<float name="Weight">0</float>', one("LowerTorso", T))))
    name = os.path.splitext(os.path.basename(path))[0]
    with open(path, "w", encoding="utf8") as h: h.write('<roblox version="4">\n' + item("KeyframeSequence", name, f'<bool name="Loop">{str(bool(loop)).lower()}</bool><token name="Priority">2</token>', "".join(keys)) + "</roblox>")
    print("EXPORTED", path, len(keys), "keyframes")
if __name__ == "__main__" and "--" in sys.argv: a = sys.argv[sys.argv.index("--") + 1:]; write(userrig.find(), os.path.abspath(a[0]), "loop" in a)
