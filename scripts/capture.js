// Runs in the page that plays the video. Shows one moment at a time in a magenta frame, with the
// photo number as black and white cells above it, so grab.py can photograph the screen and know which moment it sees.
// Nothing is downloaded and no pixels are read: the page only shows the pictures.
// crop: [x0, y0, x1, y1] as parts of the picture, e.g. [0.27, 0, 0.73, 1], to fill the frame with the dancer (a narrow pane
// makes the whole picture tiny). Not pixels: the site changes the resolution when the pane changes size.
// photos: [26, 27, 66] takes only these photo numbers again, for ones that were missed (grab.py: --add --n 3).
// Call: danceCapture({start: 0, end: 15, fps: 10, hold: 180, crop: null})   progress: window.__dance
window.danceCapture = async function ({ start = 0, end = null, fps = 10, hold = 180, crop = null, photos = null } = {}) {
  const vids = [...document.querySelectorAll('video')].filter(v => v.videoWidth);
  const v = vids.sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0];
  if (!v) return (window.__dance = { error: 'no playing video found on this page' });
  end = Math.min(end ?? v.duration, v.duration - 0.02);
  const n = Math.floor((end - start) * fps) + 1, st = window.__dance = { i: -1, n, done: false, stop: false, size: [v.videoWidth, v.videoHeight] };
  if (n > 4096) return (window.__dance = { error: 'too many photos, shorten the part or lower fps' });
  const wasMuted = v.muted, wasTime = v.currentTime; v.muted = true; v.pause();
  const B = 10, [x0, y0, x1, y1] = (crop || [0, 0, 1, 1]).map((f, k) => f * (k % 2 ? v.videoHeight : v.videoWidth)), a = (x1 - x0) / (y1 - y0);
  const W = Math.min(innerWidth, document.documentElement.clientWidth || innerWidth) - 2 * B, H = innerHeight - 2 * B;   // without the scrollbar
  let ch = H * 0.95; if (ch * a > W) ch = W / a;
  const cw = Math.round(ch * a), sh = Math.round(ch / 0.95 * 0.05); ch = Math.round(ch);
  const box = document.createElement('div'), strip = document.createElement('div'), c = document.createElement('canvas');
  box.style.cssText = `position:fixed;left:0;top:0;z-index:2147483647;background:rgb(255,0,255);padding:${B}px;width:${cw}px;height:${ch + sh}px;box-sizing:content-box;margin:0`;
  strip.style.cssText = `display:flex;width:${cw}px;height:${sh}px;margin:0`;
  const cells = [...Array(16)].map(() => { const d = document.createElement('div'); d.style.cssText = 'flex:1;height:100%;background:#000'; strip.appendChild(d); return d; });
  const dpr = devicePixelRatio || 1; c.width = Math.round(cw * dpr); c.height = Math.round(ch * dpr); c.style.cssText = `display:block;width:${cw}px;height:${ch}px`;
  box.append(strip, c); (document.fullscreenElement || document.body).appendChild(box);
  const g = c.getContext('2d'), sleep = ms => new Promise(r => setTimeout(r, ms));
  const seek = t => new Promise(r => {
    let ok = false; const fin = () => { if (!ok) { ok = true; r(); } };
    v.addEventListener('seeked', () => { if (v.requestVideoFrameCallback) { v.requestVideoFrameCallback(fin); setTimeout(fin, 120); } else setTimeout(fin, 60); }, { once: true });
    setTimeout(fin, 8000); v.currentTime = t;
  });
  try {
    for (const i of photos || Array(n).keys()) {
      if (st.stop) break;
      await seek(start + i / fps + 0.001); g.drawImage(v, x0, y0, x1 - x0, y1 - y0, 0, 0, c.width, c.height);
      const bits = [1, 0]; for (let k = 11; k >= 0; k--) bits.push((i >> k) & 1);
      bits.push(bits.slice(2).reduce((x, y) => x ^ y, 0), 1);          // parity, then a white end cell
      cells.forEach((d, k) => d.style.background = bits[k] ? '#fff' : '#000'); st.i = i; await sleep(hold);
    }
  } finally { st.done = true; await sleep(400); box.remove(); v.muted = wasMuted; v.currentTime = wasTime; }
  return st;
};
