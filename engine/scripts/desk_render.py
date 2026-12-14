#!/usr/bin/env python3
"""Bake a desktop take's post-drawn cursor into a plain video, so the take can be an edl_cut.py source.

usage: desk_render.py <take.mp4> <out.mp4> [--crop x y w h] [--reveal t dy]   (window points, e.g. --crop 0 0 1280 660)

--reveal t dy: from narration time t, ease the crop down by dy points over 0.5 s, so something the app shows below the
crop (a "Prompt copied" toast at the window bottom) comes into view with a continuous camera tilt, not a cut. The crop
must stay at the scene's size so the join with the previous scene still matches.

deskdrive records the window without a pointer and logs the cursor path (<take>.shots.json, <take>.sync.json);
assemble_live.py draws it in post. A take cut by edl_cut.py (a bridge between scenes, a hand-off) skips assemble_live,
so without this it would play with no cursor and its clicks would happen untouched. Output starts at narration t = 0
(the take's t0), at the capture's pixel size (or the crop), 30 fps, no audio.
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import post_layers

def main():
    a = sys.argv[1:]; crop = None; rev = None
    if '--reveal' in a:
        i = a.index('--reveal'); rev = [float(x) for x in a[i + 1:i + 3]]; del a[i:i + 3]
    if '--crop' in a:
        i = a.index('--crop'); crop = [float(x) for x in a[i + 1:i + 5]]; del a[i:i + 5]
    take, out = os.path.abspath(a[0]), os.path.abspath(a[1]); base = os.path.splitext(take)[0]
    shots = json.load(open(base + '.shots.json')); sync = json.load(open(base + '.sync.json'))
    sc = float(sync.get('scale', 2)); t0 = float(sync['t0_in_video'])
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', take]).decode()) - t0
    tmp = os.path.dirname(out); os.makedirs(tmp, exist_ok=True)
    spr, X, Y, nm, nc = post_layers.cursor_layer(shots, sync, sc, dur, tmp)
    cy = f"{int(crop[1] * sc)}" if crop else '0'
    if crop and rev:                                  # ease-out cubic over 0.5 s, then hold
        u = f"min(max((t-{rev[0]:.3f})/0.5\\,0)\\,1)"; cy = f"{int(crop[1] * sc)}+{int(rev[1] * sc)}*(1-pow(1-{u}\\,3))"
    cf = f",crop={int(crop[2] * sc)}:{int(crop[3] * sc)}:{int(crop[0] * sc)}:'{cy}'" if crop else ''
    fc = (f"[0:v]trim=start={t0:.3f},setpts=PTS-STARTPTS,fps=30,format=rgba[b];[1:v]format=rgba[c];"
          f"[b][c]overlay=x='{X}':y='{Y}':eval=frame:eof_action=pass{cf},format=yuv420p[v]")
    r = subprocess.run(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-i', take, '-i', spr, '-filter_complex', fc, '-map', '[v]',
                        '-an', '-c:v', 'libx264', '-crf', '12', '-preset', 'fast', out], capture_output=True, text=True)
    if r.returncode: print(r.stderr[-2000:]); sys.exit(1)
    print(f"wrote {out}: {dur:.2f}s from narration t=0, cursor {nm} moves, {nc} clicks")

if __name__ == '__main__':
    main()
