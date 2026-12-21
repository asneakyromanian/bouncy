"""Builds the Bouncy Model: a blocky R15 character with a colour and a letter for every side, FK controls, and IK for hands and feet.
  blender -b --factory-startup --python bouncy.py -- OUT.blend [PREVIEW.png]
The bones have Roblox's 15 part names, so dance.json can use it as "rig". It tests its own IK before saving."""
import bpy, bmesh, sys, os, math
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r15 import PARTS, ORDER, REST_Y, fk
from build import b3, material, stage
out, pic = [*sys.argv[sys.argv.index("--") + 1:], None][:2]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.name = "Bouncy Model"
at = fk({n: np.eye(3) for n in ORDER}, (0, REST_Y, 0)); joint = {n: b3(at[n] + PARTS[n][2]) for n in ORDER}
# the character faces -Y; its right side is at -X. Every side has its own colour and letter
SIDES = [("Front", (0, -1, 0), (.80, .10, .09), "F"), ("Back", (0, 1, 0), (.05, .24, .62), "B"), ("Right", (-1, 0, 0), (.04, .42, .16), "R"), ("Left", (1, 0, 0), (.88, .47, .04), "L"), ("Top", (0, 0, 1), (.10, .52, .72), "U"), ("Bottom", (0, 0, -1), (.40, .16, .58), "D")]
mats = [material(n, c) for n, _, c, _ in SIDES] + [material("Letters", (.93, .93, .93)), material("Head", (.36, .37, .39)), material("Face", (.03, .03, .03))]
LETTER, HEAD, FACE = 6, 7, 8
def collection(n): c = bpy.data.collections.new(n); sc.collection.children.link(c); return c
body, shapes = collection("Bouncy Model"), collection("Control shapes")
def put(bm, me, M, mat):
    old = set(bm.faces); bm.from_mesh(me); new = [f for f in bm.faces if f not in old]
    bmesh.ops.transform(bm, matrix=M, verts=list({v for f in new for v in f.verts}))
    for f in new: f.material_index = mat
    bpy.data.meshes.remove(me)
def word(s, size):
    c = bpy.data.curves.new("t", "FONT"); c.body, c.size, c.align_x, c.align_y, c.offset = s, size, "CENTER", "CENTER", .008; c.resolution_u = 3; o = bpy.data.objects.new("t", c); body.objects.link(o); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); bpy.data.curves.remove(c); me.materials.clear(); return me
def flat(points): me = bpy.data.meshes.new("f"); me.from_pydata([(*p, 0) for p in points], [], [range(len(points))]); return me
def part(n):
    s = PARTS[n][3]; half = Vector((s[0], s[2], s[1])) / 2; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=half * 2, verts=bm.verts); head = n == "Head"
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.2 if head else .045, segments=5 if head else 2, affect="EDGES", profile=.5)
    for f in bm.faces: f.material_index = HEAD if head else max(range(6), key=lambda k: f.normal.dot(Vector(SIDES[k][1]))); f.smooth = head
    def on(side, x=0, y=0):                                # a flat picture on that side, just above the surface
        N = Vector(SIDES[side][1]); up = Vector((0, 0, 1)) if side < 4 else Vector((0, -1, 0)) if side == 5 else Vector((0, 1, 0)); X = up.cross(N); return Matrix.Translation(N * (abs(N.dot(half)) + .004) + X * x + up * y) @ Matrix((X, up, N)).transposed().to_4x4()
    if head:
        for x in (-.2, .2): put(bm, flat([(.055 * math.cos(a), .1 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)]), on(0, x, .12), FACE)
        arc = np.linspace(math.radians(215), math.radians(325), 20); put(bm, flat([(.3 * math.cos(a), .3 * math.sin(a)) for a in arc] + [(.25 * math.cos(a), .25 * math.sin(a) + .012) for a in arc[::-1]]), on(0, 0, .02), FACE)
    elif n == "UpperTorso": [put(bm, word(t, .5), on(k), LETTER) for k, t in ((0, "FRONT"), (1, "BACK"), (2, "R"), (3, "L"))]
    elif s[1] > 1: [put(bm, word(SIDES[k][3], .42), on(k), LETTER) for k in range(4)]
    elif "Hand" in n: put(bm, word("D", .42), on(5), LETTER)
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free(); [me.materials.append(m) for m in mats]; o = bpy.data.objects.new(n, me); body.objects.link(o); o.matrix_world = Matrix.Translation(b3(at[n])); return o
def wire(n, V, E): me = bpy.data.meshes.new(n); me.from_pydata(V, E, []); o = bpy.data.objects.new(n, me); shapes.objects.link(o); o.hide_render = True; return o
def ring(n, P): return wire(n, [(x, 0, z) for x, z in P], [(i, (i + 1) % len(P)) for i in range(len(P))])
square = ring("Shape square", [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]); circle = ring("Shape circle", [(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)])
diamond = wire("Shape diamond", [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], [(a, b) for a in range(6) for b in range(a + 1, 6) if a // 2 != b // 2])
# ---- bones
arm = bpy.data.armatures.new("Bouncy Model"); R = bpy.data.objects.new("Bouncy Model", arm); body.objects.link(R); bpy.context.view_layer.objects.active = R; bpy.ops.object.mode_set(mode="EDIT")
def bone(n, head, tail, parent=None, deform=False): e = arm.edit_bones.new(n); e.head, e.tail = head, tail; e.align_roll((0, -1, 0)); e.use_deform = deform; e.parent = arm.edit_bones[parent] if parent else None; return e
Z = Vector((0, 0, 1)); bone("Root", (0, 0, 0), Z); bone("HumanoidRootPart", (0, 0, 3), (0, 0, 4), "Root"); LIMBS = []
for n, (p, a, b, s) in PARTS.items():
    j = joint[n]; end = {"LowerArm": "Hand", "LowerLeg": "Foot"}.get(n.replace("Right", "").replace("Left", ""))
    # the end of a forearm or shin sits a hair off the straight line, so that IK knows which way the elbow or knee bends
    tail = joint[n[:-8] + end] + Vector((0, -.012 if end == "Hand" else .012, 0)) if end else j + Z * (1 if "Torso" in n or n == "Head" else -1) * max(.3, abs((at[n] - at[n] - b)[1]) + s[1] / 2)
    bone(n, j, tail, p or "HumanoidRootPart", True)
for S, x in (("Left", ".L"), ("Right", ".R")):
    for up, low, end, way in (("UpperArm", "LowerArm", "Hand", 1), ("UpperLeg", "LowerLeg", "Foot", -1)):
        e = arm.edit_bones[S + end]; t = arm.edit_bones[S + low].tail.copy(); bone(f"IK_{end}{x}", t, t + (e.tail - e.head), "Root"); q = arm.edit_bones[S + low].head + Vector((0, 2 * way, 0)); bone(f"Pole_{end}{x}", q, q + Z * .3, "Root"); LIMBS.append((S, up, low, end, x, way))
bpy.ops.object.mode_set(mode="OBJECT"); P = R.pose.bones; arm.display_type = "WIRE"; R.show_in_front = True
fkc, ikc = arm.collections.new("FK controls"), arm.collections.new("IK controls")
def look(n, shape, size, shift, theme, c): b = P[n]; b.custom_shape, b.use_custom_shape_bone_size, b.custom_shape_scale_xyz, b.custom_shape_translation = shape, False, size, shift; b.color.palette = theme; c.assign(b.bone); b.rotation_mode = "QUATERNION"
look("Root", circle, (2.2,) * 3, (0, 0, 0), "THEME09", fkc); look("HumanoidRootPart", circle, (1.6,) * 3, (0, -1, 0), "THEME09", fkc)
for n in ORDER:
    s = PARTS[n][3]; c = b3(at[n]) - joint[n]; look(n, square, (s[0] + .18, 1, s[2] + .18), arm.bones[n].matrix_local.to_3x3().inverted() @ c, "THEME01" if n.startswith("Right") else "THEME04" if n.startswith("Left") else "THEME03", fkc); P[n].lock_scale = (True,) * 3
    if n != "LowerTorso": P[n].lock_location = (True,) * 3
for S, up, low, end, x, way in LIMBS:
    ik, pole = f"IK_{end}{x}", f"Pole_{end}{x}"; look(ik, square, (1.4, 1, 1.4), (0, 0, 0), "THEME06", ikc); look(pole, diamond, (.15,) * 3, (0, 0, 0), "THEME06", ikc)
    key = f"IK {'arm' if end == 'Hand' else 'leg'} {S.lower()}"; P["Root"][key] = 0.0; P["Root"].id_properties_ui(key).update(min=0, max=1, soft_min=0, soft_max=1, description="0: turn the bones yourself. 1: the limb follows its IK control")
    b = P[S + low]; b.lock_ik_y = b.lock_ik_z = b.use_ik_limit_x = True; b.ik_min_x, b.ik_max_x = (0, math.radians(155)) if way > 0 else (math.radians(-155), 0)
    k = b.constraints.new("IK"); k.target, k.subtarget, k.pole_target, k.pole_subtarget, k.chain_count, k.iterations = R, ik, R, pole, 2, 200; r = P[S + end].constraints.new("COPY_ROTATION"); r.target, r.subtarget = R, ik
    for c in (k, r): d = c.driver_add("influence").driver; d.type = "AVERAGE"; v = d.variables.new(); v.targets[0].id, v.targets[0].data_path = R, f'pose.bones["Root"]["{key}"]'
for n in ORDER: o = part(n); w = o.matrix_world.copy(); o.parent, o.parent_type, o.parent_bone = R, "BONE", n; bpy.context.view_layer.update(); o.matrix_world = w
ikc.is_visible = False; shapes.hide_viewport = shapes.hide_render = True
# ---- pole angles, then the test: rest pose must not move, bent limbs must reach and bend the right way
def switch(v):
    for k in list(P["Root"].keys()): P["Root"][k] = v
    R.update_tag(); bpy.context.view_layer.update()
def off(S, up): return max(abs(math.degrees((P[S + up].matrix.to_3x3() @ arm.bones[S + up].matrix_local.to_3x3().inverted()).to_quaternion().angle)), 0)
switch(1.0)
for S, up, low, end, x, way in LIMBS:
    k = P[S + low].constraints[0]
    def cost(a): k.pole_angle = math.radians(a); bpy.context.view_layer.update(); return off(S, up)
    best = min(range(-180, 180, 10), key=cost)
    for step in (2, .4, .08, .02): best = min((best + step * i for i in range(-6, 7)), key=cost)
    k.pole_angle = math.radians(best); print("POLE", S, end, round(best, 2), "rest off by", round(cost(best), 3)); bpy.context.view_layer.update(); assert off(S, up) < 2, ("rest pose moves", S, up, off(S, up))
for up_by, fwd in ((.5, .3), (.9, 0), (.8, .6)):
    for S, up, low, end, x, way in LIMBS: P[f"IK_{end}{x}"].matrix = Matrix.Translation((0, -fwd, up_by)) @ arm.bones[f"IK_{end}{x}"].matrix_local
    bpy.context.view_layer.update()
    for S, up, low, end, x, way in LIMBS:
        miss = (P[S + low].tail - P[f"IK_{end}{x}"].head).length; line = (P[S + up].head + P[S + low].tail) / 2; bend = (P[S + low].head - line).y * way; print("IK", S, end, up_by, fwd, "misses by", round(miss, 4), "bends", round(bend, 2)); assert miss < .02 and bend > .1, "IK"
if pic:
    stage({"move": [(0, 0, 0)]}); bpy.data.objects.remove(bpy.data.objects["Floor"]); cam = sc.camera; sc.display.shading.color_type = "MATERIAL"; sc.render.resolution_x, sc.render.resolution_y = 640, 720; sc.display.render_aa = "32"
    for i, (posed, turn) in enumerate(((0, 0), (0, 35), (1, -30))):
        if not posed: switch(0.0)
        else: switch(1.0)
        d = Matrix.Rotation(math.radians(turn), 3, "Z") @ Vector((0, -30, 5)); cam.location = d + Vector((0, 0, 2.6)); cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler(); cam.data.ortho_scale = 6.6; sc.render.filepath = f"{pic}.{i}.png"; bpy.ops.render.render(write_still=True)
    for n in ("Camera", "Sun"): bpy.data.objects.remove(bpy.data.objects[n])
    sc.world = None; sc.render.filepath = "//"
switch(0.0)
for b in P: b.matrix_basis = Matrix()
bpy.context.view_layer.update(); assert max(off("", n) for n in ORDER) < .01, "rest pose"; low = min((o.matrix_world @ v.co).z for o in body.objects if o.type == "MESH" for v in o.data.vertices); assert abs(low) < .001 and all(max(abs(a - b) for a, b in zip(bpy.data.objects[n].dimensions, (PARTS[n][3][0], PARTS[n][3][2], PARTS[n][3][1]))) < .01 for n in ORDER), "part sizes"; print("LOWEST", round(low, 3), "PARTS", sum(o.type == "MESH" for o in body.objects), "TRIS", sum(len(p.vertices) - 2 for o in body.objects if o.type == "MESH" for p in o.data.polygons))
bpy.data.orphans_purge(do_recursive=True); bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), compress=True); print("SAVED", out)
