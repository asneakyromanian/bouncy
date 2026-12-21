"""Puts the dance on the user's own R15 rig: finds its armature, keys its controls, leaves everything else in the file alone.
Used by build.py when it gets rig=PATH. A rig with other control names needs a map {part: control bone} (poses.json "rig_map")."""
import bpy
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from r15 import PARTS, ORDER, REST_Y, globals_, q2m
def limbs(up, low, end, fmt): return {S + a: fmt.format(b, S[0]) for S in ("Left", "Right") for a, b in ((up[0], up[1]), (low[0], low[1]), (end[0], end[1]))}
KNOWN = [   # known control rigs: how to recognise them, part -> control, switches to set, bone collections to show and hide
    {"name": "MrXen0 R15 (FK controls)", "map": {"LowerTorso": "TORSO", "UpperTorso": "UpTorso", "Head": "HEAD", **limbs(("UpperArm", "UpperArm"), ("LowerArm", "LowerArm"), ("Hand", "Hand"), "FK_{}.{}"), **limbs(("UpperLeg", "UpperLeg"), ("LowerLeg", "LowerLeg"), ("Foot", "Foot"), "FK_{}.{}")},
     "props": ("PROPERTIES", {"ARM_IK_FK.L": 0., "ARM_IK_FK.R": 0., "LEG_IK_FK.L": 0., "LEG_IK_FK.R": 0.}), "show": ("ARM_FK.L", "ARM_FK.R", "LEG_FK.L", "LEG_FK.R"), "hide": ("ARM_IK.L", "ARM_IK.R", "LEG_IK.L", "LEG_IK.R")},
    {"name": "plain R15 bones", "map": {n: n for n in ORDER}}]
def find():
    """The armature that has a bone for all 15 parts."""
    A = [o for o in bpy.context.scene.objects if o.type == "ARMATURE" and all(n in o.pose.bones for n in ORDER)]
    if not A: raise SystemExit("RIG: no armature with the 15 R15 part names as bones; armatures: " + str([(o.name, len(o.data.bones)) for o in bpy.data.objects if o.type == "ARMATURE"]))
    return A[0]
def axes(R):
    """Roblox axes -> this armature's axes, and its size against the standard character."""
    b = R.data.bones; s = 1 if b["RightUpperArm"].head_local.x > 0 else -1; k = (b["Head"].head_local.z - b["UpperTorso"].head_local.z) / 1.6; return Matrix(((s, 0, 0), (0, 0, -s), (0, 1, 0))), k
def animate(R, M, C, k, custom=None):
    known = {"name": "rig_map", "map": custom} if custom else next(x for x in KNOWN if all(c in R.pose.bones for c in x["map"].values())); ctl = known["map"]; sc = bpy.context.scene; print("RIG", R.name, "->", known["name"], "| faces", "+Y" if C[0][0] > 0 else "-Y", "| size", round(k, 3))
    blocked = [c for c in ctl.values() if any(not x.mute and x.influence > 0 for x in R.pose.bones[c].constraints)]
    if blocked: print("CHECK these bones are driven by constraints, so keys on them may do nothing; give a rig_map with the controls:", blocked)
    sc.render.fps = int(M["fps"]); sc.render.fps_base = 1; n = len(M["move"]); sc.frame_start, sc.frame_end = 0, n - 1; R.animation_data_create(); old = R.animation_data.action
    if old: old.use_fake_user = True                       # the user's own action stays in the file
    act = bpy.data.actions.new(M["name"]); act.use_fake_user = True; R.animation_data.action = act; sc.frame_set(0)
    for b in R.pose.bones: 
        if b.name in ctl.values(): b.matrix_basis = Matrix.Identity(4)
    if "props" in known:
        h, P = known["props"]; h = R.pose.bones[h]
        for a, v in P.items(): h[a] = v; h.keyframe_insert(f'["{a}"]', frame=0, group=h.name)
    for c in R.data.collections_all: c.is_visible = True if c.name in known.get("show", ()) else False if c.name in known.get("hide", ()) else c.is_visible
    depth = lambda n: 0 if PARTS[n][0] is None else 1 + depth(PARTS[n][0]); levels = [[x for x in ORDER if depth(x) == d] for d in range(max(map(depth, ORDER)) + 1)]; root = C @ Vector((0, REST_Y * k, 0)); Ci = C.transposed(); last = {}
    for f in range(n):
        G = globals_({p: q2m(np.array(M["rot"][p][f])) for p in ORDER})
        for lv in levels:
            for p in lv:
                pb = R.pose.bones[ctl[p]]; D = (C @ Matrix(G[p].tolist()) @ Ci).to_4x4()
                if p == "LowerTorso": pb.matrix = Matrix.Translation(root + C @ Vector(M["move"][f]) * k) @ D @ Matrix.Translation(-root) @ pb.bone.matrix_local
                else: pb.matrix = D @ pb.bone.matrix_local; pb.location = (0, 0, 0)
                pb.scale = (1, 1, 1)
                if pb.rotation_mode == "QUATERNION":
                    if p in last and pb.rotation_quaternion.dot(last[p]) < 0: pb.rotation_quaternion.negate()
                    last[p] = pb.rotation_quaternion.copy(); ch = "rotation_quaternion"
                elif pb.rotation_mode == "AXIS_ANGLE": pb.rotation_mode = "QUATERNION"; pb.matrix = pb.matrix; ch = "rotation_quaternion"
                else:
                    e = pb.matrix_basis.to_quaternion().to_euler(pb.rotation_mode, *([last[p]] if p in last else [])); pb.rotation_euler = e; last[p] = e.copy(); ch = "rotation_euler"
                pb.keyframe_insert(ch, frame=f, group=pb.name)
                if p == "LowerTorso": pb.keyframe_insert("location", frame=f, group=pb.name)
            bpy.context.view_layer.update()
    for q in M["keys"]: sc.timeline_markers.new(f"photo {q['photo']}", frame=q["frame"])
