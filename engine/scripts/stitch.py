#!/usr/bin/env python3
"""Stitch several assembled scenes into one video (multi-surface stories: deck -> desktop app -> another tool; and
slides-then-demo: stage slides -> the live take).

usage: stitch.py <story.json>

story.json:
{
  "out": "out/<slug>-web-16x9.mp4",
  "format": "16x9", "fps": 30,                  # optional: output aspect (16x9|9x16|1x1|4x5) and rate; default = the first
                                                #   scene's size and 30 fps. Scenes of another aspect are fitted and padded.
  "scenes": [                                   # in order; each an MP4 already assembled (assemble_live.py with
    {"file": "slides/out/slides.mp4", "chapter": "Intro"},          #  "music": null, or a rendered card/stage)
    {"file": "demo/out/demo.mp4", "chapter": "Live demo", "transition": "section"},
    {"file": "scenes/02-tour.mp4", "chapter": "Workspaces", "trim": [0.0, null], "marks": [[31.5, "Reporting"]]}
  ],
  "crossfade": 0.5,                             # seconds of video+audio crossfade between scenes (0 = hard cut)
  "music": {"file": "music/bed.mp3", "under_lu": 14, "duck_db": 8},   # one bed across the whole story, optional
  "description": "chapters.txt"                 # optional: write YouTube chapters (0:00 Intro ...) here
}
Joins. A scene must open on the screen the previous one closed on (similarity >= "min_join", 0.95: a real continuation
scores ~1.0; a tab change in the same app ~0.82), unless it declares why it doesn't:
  "transition": "app-switch"   the viewer moves to another app: slides in from the right (slideleft, `crossfade` s)
  "transition": "section"      a declared section change, e.g. slides -> demo, demo -> closing card: a 0.25 s dissolve,
                               never refused (the similarity is logged), and the next scene starts a chapter. For
                               slides -> demo the last slide zooms a browser frame holding the demo's UNCAPTIONED first frame
                               (assemble_live writes out/first_frame.png) to full bleed, so the two frames already match.
Otherwise stitch refuses.
Why separate from assemble_live: each surface is its own take with its own clock, so each is assembled alone without music,
then this joins them, lays ONE music bed under the whole film (ducked by the narration via sidechain compression, no duck
reset at a join), and normalises once to -16 LUFS with a true-peak limiter (audio_level.fit).
ffmpeg 8.1 deadlock rule (live-demo.md): the long graphs have NO demuxed inputs. Scenes are movie= / amovie= sources read
in-graph from short symlinks in <story dir>/.stitch_src; the audio renders on its own to a WAV, the picture on its own, then
both are muxed (-c:v copy). Every ffmpeg call goes through ffrun (stall watchdog).
"""
import json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ffrun import run as ffrun   # ffmpeg stall watchdog (ffrun.py)
from audio_level import fit, loudnorm_json

SIZES = {'16x9': (1920, 1080), '9x16': (1080, 1920), '1x1': (1080, 1080), '4x5': (1080, 1350)}
SECTION_XF = 0.25


def dur(f):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f]).decode())


def size(f):
    return [int(x) for x in subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                                                     '-of', 'csv=p=0', f]).decode().strip().split(',')[:2]]


def has_audio(f):
    return bool(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', f]).decode().strip())


def join_ssim(fa, ta, fb, tb, tmp):
    """similarity of scene A's last frame and scene B's first (grey, 320 px); 1.0 = the same screen"""
    pa, pb = tmp + '_a.png', tmp + '_b.png'
    for f, t, pth in ((fa, ta, pa), (fb, tb, pb)):
        ffrun(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{max(0, t):.3f}', '-i', f, '-frames:v', '1',
               '-vf', 'scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2,format=gray', pth], check=True)
    o = ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-i', pa, '-i', pb, '-lavfi', 'ssim', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(o.split('All:')[1].split()[0]) if 'All:' in o else 0.0


def plan(cfg, lens):
    """per scene: (start in the output, the join's transition, its crossfade seconds), and the total. Shared with review.py."""
    XF = float(cfg.get('crossfade', 0.5)); sc = cfg['scenes']; out = [(0.0, None, 0.0)]; t = lens[0]
    for i in range(1, len(sc)):
        tr = sc[i].get('transition'); x = SECTION_XF if tr == 'section' and XF > 0 else XF
        off = t - x; out.append((off, tr, x)); t = off + lens[i]
    return out, t


def main():
    cfgp = os.path.abspath(sys.argv[1]); D = os.path.dirname(cfgp); cfg = json.load(open(cfgp))
    sc = cfg['scenes']; OUT = os.path.join(D, cfg['out']); os.makedirs(os.path.dirname(OUT), exist_ok=True)
    files = [os.path.join(D, s['file']) for s in sc]
    W, H = SIZES[cfg['format']] if cfg.get('format') else size(files[0]); FPS = int(cfg.get('fps', 30))
    lens, trims = [], []
    for s, f in zip(sc, files):
        a, b = (s.get('trim') or [0.0, None]); trims.append(a); lens.append((b if b is not None else dur(f)) - a)
    joins, total = plan(cfg, lens)
    # continuity (an abrupt screen change can never happen)
    tmp = os.path.join(D, '.join'); bad = []
    for i in range(1, len(sc)):
        tr = sc[i].get('transition')
        if tr == 'app-switch': print(f'join {i}: declared app-switch (slide in)'); continue
        sim = join_ssim(files[i - 1], trims[i - 1] + lens[i - 1] - 0.1, files[i], trims[i] + 0.05, tmp)
        if tr == 'section':
            print(f"join {i}: declared section change {os.path.basename(files[i - 1])} -> {os.path.basename(files[i])} "
                  f"({SECTION_XF:.2f} s dissolve, similarity {sim:.2f}; chapter '{sc[i].get('chapter', '')}')"); continue
        print(f"join {i}: {os.path.basename(files[i - 1])} -> {os.path.basename(files[i])} similarity {sim:.2f}")
        if sim < float(cfg.get('min_join', 0.95)): bad.append(i)
    for x in ('_a.png', '_b.png'):
        if os.path.exists(tmp + x): os.remove(tmp + x)
    if bad and not cfg.get('allow_jumps'):
        sys.exit(f"stitch: scene(s) {bad} open on a different screen than the last scene closed on. Record the next scene "
                 "from the previous one's final state (a bridge take), declare \"transition\": \"app-switch\" if the viewer is "
                 "moving to another app, or \"section\" for a declared section change (slides -> demo, -> closing card).")
    # sources: short symlinks, read in-graph (movie= / amovie=): no demuxer threads idle until their scene
    SRC = os.path.join(D, '.stitch_src'); shutil.rmtree(SRC, ignore_errors=True); os.makedirs(SRC)
    names = []
    for i, f in enumerate(files):
        n = f's{i:02d}{os.path.splitext(f)[1].lower()}'; os.symlink(os.path.abspath(f), os.path.join(SRC, n)); names.append(n)
    vf, af = [], []
    for i, (n, a, L) in enumerate(zip(names, trims, lens)):
        vf.append(f"movie={n},trim=start={a}:duration={L},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,"
                  f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p,settb=AVTB[v{i}]")
        src = f"amovie={n}," if has_audio(files[i]) else "anullsrc=r=44100:cl=stereo,"
        af.append(f"{src}atrim=start={a}:duration={L},asetpts=PTS-STARTPTS,aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]")
    v, a_ = '[v0]', '[a0]'
    for i in range(1, len(sc)):
        off, tr, x = joins[i]
        if x > 0:
            kind = 'slideleft' if tr == 'app-switch' else 'fade'
            vf.append(f"{v}[v{i}]xfade=transition={kind}:duration={x:.3f}:offset={off:.3f}[vx{i}]")
            af.append(f"{a_}[a{i}]acrossfade=d={x:.3f}:c1=tri:c2=tri[ax{i}]")
        else:
            vf.append(f"{v}[v{i}]concat=n=2:v=1:a=0[vx{i}]"); af.append(f"{a_}[a{i}]concat=n=2:v=0:a=1[ax{i}]")
        v, a_ = f'[vx{i}]', f'[ax{i}]'
    voice = a_; mus = cfg.get('music'); v_i = None
    def lufs(fc, lab):
        o = ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-filter_complex', fc, '-map', lab, '-f', 'null', '-'],
                  label='stitch loudness', cwd=SRC, capture_output=True, text=True).stderr
        r = loudnorm_json(o)
        if not r: print(o[-2000:]); sys.exit(1)
        return r
    if mus:
        mf = os.path.join(D, mus['file']); bn = 'bed' + os.path.splitext(mf)[1].lower(); os.symlink(os.path.abspath(mf), os.path.join(SRC, bn))
        v_i = lufs(';'.join(af) + f";{voice}loudnorm=print_format=json[m]", '[m]')[0]
        m_i = lufs(f"amovie={bn},atrim=0:60,loudnorm=print_format=json[m]", '[m]')[0]
        vol = (v_i - float(mus.get('under_lu', 14))) - m_i
        af += [f"{voice}asplit=2[vo][vk]",
               f"amovie={bn}:loop=0,atrim=0:{total:.3f},asetpts=PTS-STARTPTS,aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
               f"volume={vol:.2f}dB,afade=t=in:d=1.0,afade=t=out:st={total - 1.5:.3f}:d=1.5[bed]",
               "[bed][vk]sidechaincompress=threshold=0.02:ratio=6:attack=150:release=600:makeup=1[duck]",
               "[vo][duck]amix=inputs=2:normalize=0:duration=first[mix]"]
        a_ = '[mix]'
    # loudness: one linear gain to -16 LUFS + a true-peak limiter only where the peaks need it (audio_level.fit)
    LEVEL = fit(lambda chain: lufs(';'.join(af) + f";{a_}{chain + ',' if chain else ''}loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json[mm]", '[mm]'))
    AUD, VID = os.path.join(D, '.stitch_audio.wav'), os.path.join(D, '.stitch_video.mp4')
    r = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-filter_complex', ';'.join(af) + f";{a_}{LEVEL}[aout]", '-map', '[aout]',
               '-c:a', 'pcm_f32le', '-ar', '44100', '-t', f'{total:.3f}', AUD], label='stitch audio', cwd=SRC, capture_output=True, text=True)
    if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
    r = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-filter_complex', ';'.join(vf), '-map', v, '-c:v', 'libx264', '-preset', 'medium',
               '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-t', f'{total:.3f}', VID], label='stitch video', cwd=SRC, capture_output=True, text=True)
    if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
    r = ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-i', VID, '-i', AUD, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac',
               '-b:a', '192k', '-ar', '44100', '-t', f'{total:.3f}', '-movflags', '+faststart', OUT], label='stitch mux', capture_output=True, text=True)
    if r.returncode: print(r.stderr[-3000:]); sys.exit(1)
    for f_ in (AUD, VID): os.remove(f_)
    shutil.rmtree(SRC, ignore_errors=True)
    if cfg.get('description'):
        marks = []                                    # scene chapter + optional "marks": [[t_in_scene, label], ...]
        for (st, _, _), s_ in zip(joins, sc):
            marks.append((st, s_.get('chapter', s_['file'])))
            marks += [(st + float(m[0]) - float((s_.get('trim') or [0])[0]), m[1]) for m in s_.get('marks', [])]
        lines = [f"{int(t_ // 60)}:{int(t_ % 60):02d} {lab}" for t_, lab in sorted(marks)]
        open(os.path.join(D, cfg['description']), 'w').write('\n'.join(lines) + '\n')
    o = ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-i', OUT, '-af', 'loudnorm=print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    lj = json.loads(o[o.rindex('{'):o.rindex('}') + 1])
    print(f"wrote {OUT} {total:.1f}s {W}x{H}@{FPS}, {len(sc)} scenes, {float(lj['input_i']):.1f} LUFS, true peak {float(lj['input_tp']):.1f} dBTP"
          + (f", music bed {v_i - float(mus.get('under_lu', 14)):.1f} LUFS, sidechain-ducked" if mus else ''))


if __name__ == '__main__':
    main()
