#!/usr/bin/env python3
"""Product footage for shorts, square posts and launches: cut a clip (or a still) of a live take / screenshot to any aspect,
centred on the part of the screen that matters, as a silent H.264 MP4 a stage plays in sync
(<video data-sync="b2_0" src="footage/x.mp4" muted>) inside a .shot card, a .phone frame (mobile UI only) or full bleed.

usage: clip9x16.py <take.mp4|screen.png> --out footage/clip.mp4 [--at 12.4] [--dur 4] [--focus 0.62,0.35] [--must "SCORE IN"]
                   [--size 1840x1840] [--height 1.0] [--push 1.0] [--fps 30] [--no-textsafe]
  --out     put footage in <video>/footage/ (never clips/: that folder is the ElevenLabs voice); a bare name goes to ./footage/
  --at      source seconds where the clip starts (videos)
  --focus   centre of the crop, as fractions of the source width,height (or pixels when > 1); default the centre
  --must    text that must be whole inside the crop (OCR): the crop is centred on the line containing it
  --size    output size. For a .shot card cut at 2x the card (920 px card -> 1840 wide) so a data-cam push up to 2x stays sharp:
            1840x1840 (1:1, the 9:16 default card), 1840x1036 (16:9). 1080x1920 = full bleed.
  --height  crop height as a share of the source height (1.0 = full height; 0.6 = tighter on the focus)
  --push    zoom reached at the end of the clip (1.0 = static, the default with .shot: push with data-cam on the stage instead)
TEXT-SAFE (a NEVER rule: a crop never cuts through text): the source is OCR'd (textsafe.py) and the crop is the
tightest rectangle of the output aspect, near --focus / around --must, whose edges cross no text line, at least as large as
--height asks. If none exists the script stops and prints a .textcard snippet (the product's text, verbatim, labelled with its
source) to show after the real screen. The output gets its own <out>.text.json so the stage camera stays text-safe too.
Wide text (a terminal answer, SQL) rarely fits a 1:1 crop whole at a legible size: use a still of the exact frame, a wider
card, or the text card. Runs through ffrun (one input, -nostdin).
"""
import argparse, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ffrun import run as ffrun
import textsafe

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('src'); ap.add_argument('--out', required=True); ap.add_argument('--at', type=float, default=0.0)
ap.add_argument('--dur', type=float, default=4.0); ap.add_argument('--focus', default=None); ap.add_argument('--size', default='1080x1920')
ap.add_argument('--height', type=float, default=1.0); ap.add_argument('--push', type=float, default=1.0); ap.add_argument('--fps', type=int, default=30)
ap.add_argument('--must', default=None); ap.add_argument('--no-textsafe', action='store_true'); ap.add_argument('--source', default='the product')
a = ap.parse_args()
if os.sep not in a.out: a.out = os.path.join('footage', a.out)
W, H = [int(x) for x in a.size.lower().split('x')]
sw, sh = [int(x) for x in subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                                                    '-of', 'csv=p=0', a.src]).decode().strip().split(',')[:2]]
still = os.path.splitext(a.src)[1].lower() in ('.png', '.jpg', '.jpeg', '.webp')
fx, fy = [float(x) for x in (a.focus or '0.5,0.5').split(',')]
fx = fx * sw if fx <= 1 else fx; fy = fy * sh if fy <= 1 else fy
ch = min(sh, sh * a.height); cw = ch * W / H
if cw > sw: cw = sw; ch = cw * H / W                  # source narrower than the target aspect: full width
cx = min(max(fx - cw / 2, 0), sw - cw); cy = min(max(fy - ch / 2, 0), sh - ch)
bs = []
if not a.no_textsafe:
    # OCR the frames the clip covers (a still: itself), then snap the crop so no text line straddles an edge
    ts = None if still else [a.at + a.dur * f for f in (0.05, 0.5, 0.95)]
    _, _, bs = textsafe.boxes(a.src, ts, write=still)
    mb = textsafe.find(bs, a.must) if a.must else None
    if a.must and not mb: sys.exit(f'clip9x16: OCR found no line containing "{a.must}"')
    if textsafe.cuts(bs, cx, cy, cw, ch) or mb:
        foc = (fx, fy) if (a.focus or not mb) else None
        r = textsafe.safe_crop(sw, sh, bs, W / H, foc, mb[:4] if mb else None, min_w=min(1.0, cw / sw * 0.999)) \
            or textsafe.safe_crop(sw, sh, bs, W / H, foc, mb[:4] if mb else None, min_w=0.15)
        if not r:
            print(f'clip9x16: NO crop of aspect {W}x{H} near the focus keeps every text line whole (rule: never cut text).')
            print('  Options: a wider/taller --size, a tighter --focus on a narrower block, or a text card after the real screen:')
            if mb: print('  ' + textsafe.card_html(bs, (0, max(0, mb[1] - 6), sw, mb[3] + 12), a.source))
            sys.exit(2)
        if (r[2], r[3]) != (round(cw), round(ch)) or abs(r[0] - cx) > 2 or abs(r[1] - cy) > 2:
            print(f'clip9x16: text-safe crop {r[2]}x{r[3]}+{r[0]}+{r[1]} (asked {round(cw)}x{round(ch)}+{round(cx)}+{round(cy)})')
        cx, cy, cw, ch = r
        if not a.focus and mb: fx, fy = mb[0] + mb[2] / 2, mb[1] + mb[3] / 2
inp = (['-loop', '1', '-framerate', str(a.fps), '-t', f'{a.dur:.3f}', '-i', a.src] if still else ['-ss', f'{a.at:.3f}', '-t', f'{a.dur:.3f}', '-i', a.src])
cw, ch, cx, cy = [int(round(v / 2) * 2) for v in (cw, ch, cx, cy)]
n = max(1, round(a.dur * a.fps))
px = min(1, max(0, (fx - cx) / cw)); py = min(1, max(0, (fy - cy) / ch))
if a.push > 1.0001 and bs:
    # the pushed end frame must be text-safe too; otherwise no push (push on the stage with data-cam: it is text-safe there)
    ew, eh = cw / a.push, ch / a.push; ex, ey = cx + px * (cw - ew), cy + py * (ch - eh)
    if textsafe.cuts(bs, ex, ey, ew, eh):
        print(f'clip9x16: --push {a.push} would end on a frame that cuts text: static clip; push on the stage (data-cam) instead'); a.push = 1.0
z = f"1+({a.push - 1:.4f})*(3*pow(on/{n},2)-2*pow(on/{n},3))"
vf = (f"fps={a.fps},crop={cw}:{ch}:{cx}:{cy},scale={2 * W}:{2 * H}:flags=lanczos,"
      f"zoompan=z='{z}':x='({px:.4f})*(iw-iw/zoom)':y='({py:.4f})*(ih-ih/zoom)':d=1:s={W}x{H}:fps={a.fps},format=yuv420p")
if a.push <= 1.0001: vf = f"fps={a.fps},crop={cw}:{ch}:{cx}:{cy},scale={W}:{H}:flags=lanczos,format=yuv420p"
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
r = ffrun(['ffmpeg', '-y', '-loglevel', 'error'] + inp + ['-vf', vf, '-frames:v', str(n), '-an', '-c:v', 'libx264', '-crf', '18',
          '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.out], label='clip9x16', capture_output=True, text=True)
if r.returncode: print(r.stderr[-1500:]); sys.exit(1)
if bs:   # the clip's own text boxes (output px), so the stage camera can stay text-safe (render.mjs reads <out>.text.json)
    k = W / cw; ob = [[round((b[0] - cx) * k), round((b[1] - cy) * k), round(b[2] * k), round(b[3] * k), b[4]] for b in bs
                      if b[0] + b[2] > cx and b[0] < cx + cw and b[1] + b[3] > cy and b[1] < cy + ch]
    json.dump({'v': 2, 'size': [W, H], 'boxes': ob}, open(a.out + '.text.json', 'w'))
    inside = [b for b in ob if b[0] >= 0 and b[1] >= 0 and b[0] + b[2] <= W and b[1] + b[3] <= H]
    med = sorted(b[3] for b in inside)[len(inside) // 2] if inside else 0
    print(f'text: {len(inside)} whole lines, none cut; median text height {med}px of {W}x{H} output')
print(f'wrote {a.out}: {W}x{H}, {a.dur:.1f}s from {os.path.basename(a.src)} crop {cw}x{ch}+{cx}+{cy}' + (f', push to {a.push}x' if a.push > 1 else ''))
