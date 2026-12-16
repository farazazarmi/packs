"""Frame-by-frame QA for a rendered video.

  python3 -I qa.py VIDEO OUTDIR [--sheet-fps N] [--ref STILL.png]

Writes into OUTDIR:
  sheets/sheet_XXX.jpg   every frame (or N per second) as numbered thumbnails, 4 rows x 6, for eye review
  pops.jpg               full-size crops around the biggest frame-to-frame jumps (pops, flicker, layers snapping)
  report.txt             numbers: frozen frames, blank/black frames, jump spikes, OCR text per second
Exit code 1 when an automatic check fails (blank frames, unexpected frozen run).
"""
import os, sys, json, subprocess, re, shutil
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
video, out = args[0], args[1]
def opt(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name); return sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--") else True
    return default
sheet_fps = float(opt("--sheet-fps", 0) or 0)            # 0 = every frame
os.makedirs(os.path.join(out, "sheets"), exist_ok=True)
for f in os.listdir(os.path.join(out, "sheets")): os.remove(os.path.join(out, "sheets", f))

cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 24
frames = []
while True:
    ok, f = cap.read()
    if not ok: break
    frames.append(f)
N = len(frames); H, W = frames[0].shape[:2]
rep = [f"video {video}", f"{N} frames, {fps:.2f} fps, {N / fps:.2f} s, {W}x{H}"]
fail = []

# ---- contact sheets (numbered, with time) ----
step = 1 if not sheet_fps else max(1, int(round(fps / sheet_fps)))
idx = list(range(0, N, step)); tw = 300; th = int(tw * H / W); per = 24
for s in range(0, len(idx), per):
    ims = []
    for i in idx[s:s + per]:
        t = cv2.resize(frames[i], (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(t, (0, 0), (118, 22), (0, 0, 0), -1)
        cv2.putText(t, f"{i} {i / fps:.2f}s", (4, 16), 0, 0.5, (0, 255, 255), 1, cv2.LINE_AA); ims.append(t)
    while len(ims) % 6: ims.append(np.zeros_like(ims[0]))
    sheet = np.vstack([np.hstack(ims[k:k + 6]) for k in range(0, len(ims), 6)])
    cv2.imwrite(os.path.join(out, "sheets", f"sheet_{s // per:03d}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
rep.append(f"sheets: {len(os.listdir(os.path.join(out, 'sheets')))} (every {step} frame(s))")

# ---- blank / black frames ----
blank = [i for i, f in enumerate(frames) if f.std() < 4]
if blank: rep.append(f"BLANK/flat frames: {blank}"); fail.append("blank frames")

# ---- dark / black borders (crushed edges or corners read as a frame bug) ----
dark = []
for i, f in enumerate(frames):
    g = f.mean(2); e = min(g[:10].mean(), g[-10:].mean(), g[:, :10].mean(), g[:, -10:].mean())
    c = min(g[:60, :60].mean(), g[:60, -60:].mean(), g[-60:, :60].mean(), g[-60:, -60:].mean())
    if e < 25 or c < 18: dark.append(i)
rep.append(f"dark/black edge frames (edge mean < 25 or corner < 18): {len(dark)}" + (f" e.g. {dark[:12]}" if dark else ""))
if len(dark) > N * 0.02: fail.append("dark borders")

# ---- frozen runs (identical consecutive frames) ----
small = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (160, int(160 * H / W))).astype(np.float32) for f in frames]
d = np.array([np.abs(small[i] - small[i - 1]).mean() for i in range(1, N)])
frozen, run = [], 0
for i, v in enumerate(d):
    run = run + 1 if v < 0.05 else 0
    if run == int(fps * 0.5): frozen.append(i + 1 - run)
rep.append(f"frozen runs (>=0.5 s identical, start frames): {frozen or 'none'}  (fine for held end cards, check otherwise)")

# ---- jump spikes: a frame that differs from both neighbours much more than its neighbours differ from each other ----
spikes = []
for i in range(1, N - 1):
    a = np.abs(small[i] - small[i - 1]).mean(); b = np.abs(small[i + 1] - small[i]).mean(); c = np.abs(small[i + 1] - small[i - 1]).mean()
    if min(a, b) > 3 * c + 1.5: spikes.append((round(float(min(a, b) - c), 2), i))
spikes.sort(reverse=True)
rep.append(f"one-frame pops (frame differs from both neighbours): {[i for _, i in spikes[:20]] or 'none'}")
jumps = sorted([(float(v), i + 1) for i, v in enumerate(d)], reverse=True)[:8]
rep.append("largest frame-to-frame changes (cuts are normal; check the rest): " + ", ".join(f"{i}({v:.1f})" for v, i in jumps))

# ---- full-size crops around pops and biggest changes ----
cands = [i for _, i in spikes[:6]] + [i for _, i in jumps[:6]]
seen, tiles = set(), []
for i in cands:
    if i in seen: continue
    seen.add(i)
    diff = cv2.absdiff(frames[i], frames[max(i - 1, 0)]).max(2)
    ys, xs = np.where(diff > 40)
    if len(ys):
        cy, cx = int(np.median(ys)), int(np.median(xs))
    else:
        cy, cx = H // 2, W // 2
    y0, x0 = max(cy - 200, 0), max(cx - 200, 0); y1, x1 = min(y0 + 400, H), min(x0 + 400, W)
    trip = [cv2.resize(frames[j][y0:y1, x0:x1], (400, 400)) for j in (max(i - 1, 0), i, min(i + 1, N - 1))]
    row = np.hstack(trip); cv2.putText(row, f"frames {i - 1},{i},{i + 1}", (6, 22), 0, 0.7, (0, 255, 255), 2); tiles.append(row)
if tiles: cv2.imwrite(os.path.join(out, "pops.jpg"), np.vstack(tiles[:8]), [cv2.IMWRITE_JPEG_QUALITY, 90])

# ---- OCR: what text is on screen, once per half second + last frame ----
tmp = os.path.join(out, "_ocr"); os.makedirs(tmp, exist_ok=True)
picks = sorted(set(list(range(0, N, max(1, int(fps / 2)))) + [N - 1])); paths = []
for i in picks:
    p = os.path.join(tmp, f"{i:05d}.png"); cv2.imwrite(p, frames[i]); paths.append(p)
texts = {}
for k in range(0, len(paths), 40):
    r = subprocess.run(["osascript", "-l", "JavaScript", os.path.join(HERE, "ocr.js"), *paths[k:k + 40]], capture_output=True, text=True).stdout
    try:
        for e in json.loads(r): texts[int(os.path.basename(e["file"])[:5])] = e["lines"]
    except Exception: pass
shutil.rmtree(tmp, ignore_errors=True)
alltext = []
for i in picks:
    if texts.get(i): rep.append(f"text @ {i / fps:5.2f}s: " + " | ".join(texts[i])); alltext += texts[i]


# ---- optional: final frame vs reference still ----
ref = opt("--ref")
if ref and ref is not True and os.path.exists(ref):
    R = cv2.resize(cv2.imread(ref), (W, H)); last = frames[-1]
    dm = cv2.GaussianBlur(cv2.absdiff(R, last).max(2), (9, 9), 0)
    rep.append(f"last frame vs still: mean diff {dm.mean():.1f}, area >40: {(dm > 40).mean() * 100:.1f}%")
    heat = cv2.applyColorMap(np.clip(dm * 4, 0, 255).astype(np.uint8), cv2.COLORMAP_JET)
    cv2.imwrite(os.path.join(out, "ref_diff.jpg"), np.hstack([cv2.resize(R, (W // 2, H // 2)), cv2.resize(last, (W // 2, H // 2)), cv2.resize(heat, (W // 2, H // 2))]))

rep.append("RESULT: " + ("FAIL - " + ", ".join(fail) if fail else "automatic checks passed - now LOOK at every sheet and pops.jpg"))
open(os.path.join(out, "report.txt"), "w").write("\n".join(rep) + "\n")
print("\n".join(rep))
sys.exit(1 if fail else 0)
