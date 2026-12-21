"""MOTION.json -> R15 character with the dance in Blender, pictures of the key poses, a preview video and the Roblox file.
  blender -b --factory-startup --python build.py -- MOTION.json OUTDIR [keys] [video] [side] [rig=FILE.blend] [map={"LowerTorso":"control",...}] [sound=FILE.wav]
Always writes OUTDIR/<name>.blend and OUTDIR/<name>.rbxmx. keys: OUTDIR/keys/k0012.png for each key pose. video: OUTDIR/<name>.mp4. side: from the character's right side.
rig: use the user's own R15 rig instead of the built one; the file itself is never changed."""
import bpy, sys, os, json, math, subprocess
import numpy as np
from mathutils import Matrix, Vector, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r15 import PARTS, ORDER, REST_Y, fk
import export, userrig
C = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))                       # Roblox axes -> Blender axes; the character faces -Y (Blender's front view)
b3 = lambda v: C @ Vector([float(x) for x in v])
def material(n, c):
    m = bpy.data.materials.new(n); m.diffuse_color = (*c, 1); m.use_nodes = True; p = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"); p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = .6; return m
def box(n, size, mat, bevel=.06):
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(size[0], size[2], size[1]), verts=bm.verts); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", profile=.6)
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free(); me.materials.append(mat); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o); return o
def rig():
    """Armature 'R15' with one bone per part at the part's joint; one block per bone."""
    sc = bpy.context.scene; G = {n: np.eye(3) for n in ORDER}; at = fk(G, (0, REST_Y, 0)); arm = bpy.data.armatures.new("R15"); R = bpy.data.objects.new("R15", arm); sc.collection.objects.link(R); bpy.context.view_layer.objects.active = R; bpy.ops.object.mode_set(mode="EDIT")
    r = arm.edit_bones.new("HumanoidRootPart"); r.head, r.tail = (0, 0, 3), (0, 0, 4)
    for n, (p, a, b, s) in PARTS.items():
        e = arm.edit_bones.new(n); j = at[n] + b; e.head = b3(j); up = 1 if n in ("LowerTorso", "UpperTorso", "Head") else -1; e.tail = e.head + Vector((0, 0, up * max(.3, abs((at[n] - j)[1]) + s[1] / 2))); e.parent = arm.edit_bones[p or "HumanoidRootPart"]; e.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT"); arm.display_type = "STICK"; R.show_in_front = True
    skin, shirt, legs, shoe, dark = material("Skin", (.95, .72, .42)), material("Shirt", (.1, .35, .85)), material("Trousers", (.13, .14, .2)), material("Shoes", (.85, .85, .88)), material("Face", (.03, .03, .03))
    right = material("RightSide", (.85, .2, .2))                    # right arm and leg have another colour, so that left and right are never confused
    for n, (_, _, _, s) in PARTS.items():
        m = skin if n in ("Head",) or "Hand" in n else shoe if "Foot" in n else right if n.startswith("Right") else legs if "Leg" in n or n == "LowerTorso" else shirt; o = box(n, s, m, .16 if n == "Head" else .05); o.matrix_world = Matrix.Translation(b3(at[n])); hold(o, R, n)
    for k, (x, y, w, h) in enumerate(((.24, .12, .13, .26), (-.24, .12, .13, .26), (0, -.24, .5, .09))): o = box(f"Face{k}", (w, h, .06), dark, .02); o.matrix_world = Matrix.Translation(b3(at["Head"] + (x, y, -.6))); hold(o, R, "Head")
    for k in ("Left", "Right"): o = box(k + "Toe", (.9, .12, .08), dark, .02); o.matrix_world = Matrix.Translation(b3(at[k + "Foot"] + (0, 0, -.5))); hold(o, R, k + "Foot")
    return R
def hold(o, R, bone): bpy.context.view_layer.update(); w = o.matrix_world.copy(); o.parent, o.parent_type, o.parent_bone = R, "BONE", bone; bpy.context.view_layer.update(); o.matrix_world = w
def animate(R, M):
    sc = bpy.context.scene; sc.render.fps = int(M["fps"]); n = len(M["move"]); sc.frame_start, sc.frame_end = 0, n - 1; R.animation_data_create(); act = bpy.data.actions.new(M["name"]); act.use_fake_user = True; R.animation_data.action = act
    for part in ORDER:
        pb = R.pose.bones[part]; pb.rotation_mode = "QUATERNION"; B = pb.bone.matrix_local.to_3x3(); last = None
        for f in range(n):
            q = (B.inverted() @ C @ Quaternion(M["rot"][part][f]).to_matrix() @ C.transposed() @ B).to_quaternion()
            if last and q.dot(last) < 0: q = -q
            pb.rotation_quaternion = last = q; pb.keyframe_insert("rotation_quaternion", frame=f, group=part)
            if part == "LowerTorso": pb.location = B.inverted() @ b3(M["move"][f]); pb.keyframe_insert("location", frame=f, group=part)
    for k in M["keys"]: sc.timeline_markers.new(f"photo {k['photo']}", frame=k["frame"])
def stage(M, side=False, C=C):
    sc = bpy.context.scene; mv = np.array(M["move"]); lo, hi = mv.min(0), mv.max(0); face = 1 if C[0][0] > 0 else -1; cx, cy, _ = C @ Vector([float(v) for v in (lo + hi) / 2]); spread = (hi[2] - lo[2]) if side else (hi[0] - lo[0])
    fl = box("Floor", (60, .1, 60), material("FloorMat", (.55, .57, .6)), .01); fl.location = (0, 0, -.05)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"; top = 7.2 + max(0, hi[1]); wide = max(top * .75, spread + 6.5); cam.data.ortho_scale = max(top, wide)
    sc.render.resolution_y = 600; sc.render.resolution_x = int(600 * wide / top) // 2 * 2; sc.render.resolution_percentage = 100
    cam.location = (30 * face, cy, top / 2 - .4 + 2) if side else (cx, 30 * face, top / 2 - .4 + 2); cam.rotation_euler = (math.radians(86), 0, math.radians(90 * face) if side else math.radians(90 + 90 * face))
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 3; sun.rotation_euler = (.7, .2, -.5); sc.collection.objects.link(sun)
    w = bpy.data.worlds.new("World"); w.color = (.5, .55, .62); sc.world = w
    sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True; sh.show_shadows = True; sc.render.image_settings.file_format = "PNG"
def shot(f, path): sc = bpy.context.scene; sc.frame_set(f); sc.render.filepath = path; bpy.ops.render.render(write_still=True)
def main(a):
    M = json.load(open(a[0])); out = os.path.abspath(a[1]); os.makedirs(out, exist_ok=True); opt = dict(x.split("=", 1) for x in a if x.startswith(("rig=", "map=", "sound="))); side = "side" in a; blend = f"{out}/{M['name']}.blend"
    if "rig" in opt:
        src = os.path.abspath(opt["rig"])
        if os.path.normcase(src) == os.path.normcase(os.path.abspath(blend)): raise SystemExit("the rig file would be overwritten; change the dance's name")
        bpy.ops.wm.open_mainfile(filepath=src, load_ui=False, use_scripts=False); bpy.context.preferences.filepaths.save_version = 0; R = userrig.find(); C2, k = userrig.axes(R); userrig.animate(R, M, C2, k, json.loads(opt["map"]) if "map" in opt else None)
    else: bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.preferences.filepaths.save_version = 0; C2, k = C, 1; R = rig(); animate(R, M); stage(M, side)
    part = [int(v) for x in a if x.startswith("part=") for v in x[5:].split("/")]
    if not side and not part:
        deg, off = export.check(R, M)
        if deg > 1 or off > .02: raise SystemExit("the body does not follow the solved dance: the controls or the map are wrong")
        export.write(R, f"{out}/{M['name']}.rbxmx", M["loop"]); sc = bpy.context.scene
        if "sound" in opt: ed = sc.sequence_editor_create(); s = ed.strips.new_sound("Sound", os.path.abspath(opt["sound"]), 1, 0); s.sound.pack(); sc.sync_mode = "AUDIO_SYNC"     # plays with the timeline, inside the file
        bpy.context.scene.frame_set(0); bpy.ops.wm.save_as_mainfile(filepath=blend)
    if "rig" in opt:                                       # floor, camera and light are only for the pictures, not in the saved file
        for o in {b.custom_shape for b in R.pose.bones if b.custom_shape} | {o for o in bpy.context.scene.objects if o.name.startswith("WGT")}: o.hide_render = True
        stage({**M, "move": [[x * k for x in v] for v in M["move"]]}, side, C2); bpy.context.scene.display.shading.color_type = "TEXTURE"
    if part:                                               # only a share of the video's pictures; dance.py runs several of these at once and joins them
        n = len(M["move"]); sc = bpy.context.scene; sc.frame_start, sc.frame_end = part[0] * n // part[1], (part[0] + 1) * n // part[1] - 1; os.makedirs(out + "/_frames", exist_ok=True); sc.render.filepath = out + "/_frames/f"; bpy.ops.render.render(animation=True); return
    if "keys" in a:
        d = out + ("/keys_side" if "side" in a else "/keys"); os.makedirs(d, exist_ok=True); [os.remove(f"{d}/{x}") for x in os.listdir(d) if x[0] == "k" and x.endswith(".png")]
        for k in M["keys"]: shot(k["frame"], f"{d}/k{k['photo']:04d}.png")
    if "video" in a:
        d = out + ("/_frames_side" if "side" in a else "/_frames"); os.makedirs(d, exist_ok=True); bpy.context.scene.render.filepath = d + "/f"; bpy.ops.render.render(animation=True); n = len(M["move"])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(M["fps"]), "-start_number", "0", "-i", d + "/f%04d.png", "-frames:v", str(n), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", f"{out}/{M['name']}{'_side' if 'side' in a else ''}.mp4"], check=True)
        for f in range(n): os.remove(f"{d}/f{f:04d}.png")
        if not os.listdir(d): os.rmdir(d)
    print("BUILT", out, "frames", len(M["move"]))
if __name__ == "__main__": main(sys.argv[sys.argv.index("--") + 1:])
