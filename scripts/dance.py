"""One command for the whole second half: PROJECT/poses.json -> character, comparison pictures and Roblox file.
  python dance.py PROJECT [video] [open]
Needs PROJECT/Photos (from grab.py); the settings are in PROJECT/dance.json (optional), or in PROJECT/poses.json for joints marked by eye. Writes PROJECT/Out: <name>.blend, <name>.rbxmx, compare.png (photo | character),
"rig": "file.blend" in poses.json puts the dance on the user's own rig.
check.png (your marks on the photos), side.png (the key poses from the character's right side). video: also an mp4, and <name>_vs_video.mp4 with the video beside the character. open: opens the .blend in a Blender window."""
import sys, os, json, glob, subprocess
S = os.path.dirname(os.path.abspath(__file__)); P = os.path.abspath(sys.argv[1]); opt = sys.argv[2:]; O = P + "/Out"; os.makedirs(O, exist_ok=True); TRACK = not os.path.exists(P + "/poses.json"); f = P + ("/dance.json" if TRACK else "/poses.json"); J = json.load(open(f)) if os.path.exists(f) else {}; name = J.get("name", "Dance")
B = os.environ.get("BLENDER") or (sorted(glob.glob("C:/Program Files/Blender Foundation/Blender */blender.exe"), key=lambda p: [int(x) for x in p.split("Blender ")[-1].split("\\")[0].split("/")[0].split(".")]) or ["blender"])[-1]
MARKS = O + "/tracked.json" if TRACK else P + "/poses.json"
r = subprocess.run([sys.executable, S + "/track.py", P] if TRACK else [sys.executable, S + "/solve.py", P + "/poses.json", O + "/motion.json"]); r.returncode and sys.exit(1)
rig = ["rig=" + os.path.join(P, J["rig"])] if J.get("rig") else []; rig += ["map=" + json.dumps(J["rig_map"])] if J.get("rig_map") else []
snd = P + "/sound.wav" if os.path.exists(P + "/sound.wav") else ""; rig += ["sound=" + snd] if snd else []      # the video's sound, made by sound.py
def blender(*a): return subprocess.Popen([B, "-b", "--factory-startup", "--python-exit-code", "1", "--python", S + "/build.py", "--", O + "/motion.json", O, *a, *rig], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
V = min(5, max(2, (os.cpu_count() or 4) // 3)) if "video" in opt else 0; jobs = [blender("keys"), blender("keys", "side")] + [blender(f"part={k}/{V}") for k in range(V)]
for j in jobs:
    t = j.communicate()[0]
    if j.returncode: print(t[-1500:]); sys.exit("Blender failed")
    print("\n".join(x for x in t.splitlines() if x.startswith(("RIG", "CHECK")) and j is jobs[0]) or "", end="\n" if j is jobs[0] else "")
box = [str(v) for v in J["box"]] if "box" in J else []; b = ["--box", *box] if box else []
if V:
    n = len(json.load(open(O + "/motion.json"))["move"]); d = O + "/_frames"; fr = [f"{d}/f{f:04d}.png" for f in range(n)]; miss = [f for f in fr if not os.path.exists(f)]
    if miss: sys.exit(f"{len(miss)} pictures of the video are missing")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(json.load(open(O + "/motion.json"))["fps"]), "-i", d + "/f%04d.png", "-frames:v", str(n), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", f"{O}/{name}.mp4"], check=True)
    subprocess.run([sys.executable, S + "/versus.py", P + "/Photos", d, O + "/motion.json", f"{O}/{name}_vs_video.mp4", *(["--marks", MARKS] if TRACK else []), *b], check=True); [os.remove(f) for f in fr]; snd and [subprocess.run([sys.executable, S + "/sound.py", "mux", f"{O}/{name}{k}.mp4", snd, *h], check=True) for k, h in (("", []), ("_vs_video", ["half"]))]; os.listdir(d) or os.rmdir(d)
subprocess.run([sys.executable, S + "/sheet.py", "compare", P + "/Photos", MARKS, O + "/keys", O + "/compare.png", *b], check=True); subprocess.run([sys.executable, S + "/sheet.py", "check", P + "/Photos", MARKS, O + "/check.png", *b], check=True)
sys.path.insert(0, S); from sheet import tile, label; from PIL import Image
tile([label(Image.open(f).convert("RGB").resize((round(Image.open(f).width / 2), 300)), str(int(os.path.basename(f)[1:5]))) for f in sorted(glob.glob(O + "/keys_side/k*.png"))], 6).save(O + "/side.png")
print("DONE", *sorted(os.listdir(O)))
if "open" in opt: subprocess.run(["powershell", "-NoProfile", "-Command", f"Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{CommandLine='\"{B}\" \"{O}/{name}.blend\"'}} | Out-Null"])
