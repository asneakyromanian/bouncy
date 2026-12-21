"""The video's sound for the dance.
  python sound.py cut REC.f32 ZERO_MS FROM TO PROJECT/sound.wav [VOLUME]     FROM, TO: seconds in the video where the dance starts and ends; ZERO_MS: clock time (Date.now()) at which the video was at 0; VOLUME: the player's, it is undone
  python sound.py mux VIDEO.mp4 PROJECT/sound.wav [half]                     puts the sound under a finished video; half: once at normal speed, then once at half speed"""
import sys, os, json, subprocess
def cut(rec, zero, a, b, out, vol=1):
    import numpy as np; from scipy.io import wavfile
    m = json.load(open(rec + ".json")); r = m["rate"]; x = np.fromfile(rec, np.float32).reshape(-1, m["channels"])[:, :2]; i = round((float(zero) - m["start_ms"]) * r / 1000 + float(a) * r); n = round((float(b) - float(a)) * r)
    if i < 0 or i + n > len(x): sys.exit("the recording does not cover this part")
    x = x[i:i + n] / float(vol); p = np.abs(x).max()
    if p < .001 or np.abs(x[:r // 2]).max() < .0005 * p: sys.exit("the recording is silent here: was the player muted, or did its sound start late?")
    x = x / max(1, p / .98); k = r // 10; x[-k:] *= np.linspace(1, 0, k)[:, None]; k = r // 200; x[:k] *= np.linspace(0, 1, k)[:, None]      # no click at the cuts
    wavfile.write(out, r, (x * 32767).astype(np.int16)); print(out, round(len(x) / r, 3), "s, peak", round(float(np.abs(x).max()), 2))
def mux(video, wav, half=None):
    d = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0", video], capture_output=True, text=True, check=True).stdout); one = d / 3 if half else d; t = video + ".tmp.mp4"
    f = f"[1:a]apad,atrim=0:{one},asetpts=N/SR/TB" + (f",asplit[a][b];[b]atempo=0.5,apad,atrim=0:{2 * one}[c];[a][c]concat=n=2:v=0:a=1[s]" if half else "[s]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", wav, "-filter_complex", f, "-map", "0:v", "-map", "[s]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(d), t], check=True); os.replace(t, video)
if __name__ == "__main__": {"cut": cut, "mux": mux}[sys.argv[1]](*sys.argv[2:])
