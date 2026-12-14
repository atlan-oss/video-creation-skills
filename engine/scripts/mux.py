#!/usr/bin/env python3
"""Frames + per-line narration -> MP4 at -16 LUFS (true peak <= -1.5 dBTP). usage: mux.py <videoDir> <framesDir> <out.mp4> [fps]"""
import json, subprocess, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ffrun import run as ffrun   # ffmpeg stall watchdog (ffrun.py)
D, fr, out = sys.argv[1:4]; fps = sys.argv[4] if len(sys.argv) > 4 else '25'
tl = json.load(open(os.path.join(D, 'timeline.json'))); inputs, filt, names = [], [], []

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_level import tail_cut, fit, loudnorm_json   # tail_cut stays importable from here
src = tl['clips'] if tl.get('clips') else [{'file': os.path.join(D, 'clips_kokoro', l['id'] + '.wav'), 'start': l['start'], 'tempo': l.get('tempo', 1.0)} for l in tl['lines']]
if not src:   # voice-free timeline (a reel): picture + a silent track; music_bed.py lays the bed in as the only soundtrack
    ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-framerate', fps, '-i', os.path.join(fr, 'f_%05d.jpg'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono',
           '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
           '-t', f"{tl['total']:.3f}", '-movflags', '+faststart', out], check=True)
    print('muxed (no voice)', out, tl['total']); sys.exit()
for i, l in enumerate(src):
    inputs += ['-i', l['file']]; ms = int(round(l['start'] * 1000))
    tp = float(l.get('tempo', 1.0)); st = f",atempo={tp:.4f}" if abs(tp - 1) > 1e-3 else ""
    # soft edges: TTS clips open on a hard onset, and ElevenLabs sometimes leaves a click in the last ~60 ms after ~250+ ms
    # of silence (heard as "a word starting"). 10 ms in / 200 ms out removes both without touching speech.
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', l['file']]).decode()) / tp
    fd = f",afade=t=in:d=0.010,afade=t=out:st={max(0, dur - 0.2):.3f}:d=0.200"
    # a short burst after a pause at the very end (the next beat's first syllable) is cut at the end of speech instead
    cut = tail_cut(l['file'])
    if cut:
        ct = cut / tp   # fades run after atempo, so times are in output seconds
        fd = f",atrim=0:{ct:.3f},afade=t=in:d=0.010,afade=t=out:st={ct - 0.04:.3f}:d=0.040"
        print('trimmed stray tail:', os.path.basename(l['file']), f'at {cut:.2f}s')
    filt.append(f"[{i+1}:a]aformat=sample_rates=44100:channel_layouts=mono{st}{fd},adelay={ms}|{ms}[a{i}]"); names.append(f"[a{i}]")
mix = ''.join(names) + f"amix=inputs={len(names)}:normalize=0:dropout_transition=0,apad=whole_dur={tl['total']:.3f}"
# loudness: one linear gain to -16 LUFS; a true-peak limiter only when the peaks need it (audio_level.fit). Measured on
# the audio graph alone (no frames decoded). MUX_LIMITER=0 restores the old peak-capped gain.
def measure(chain):
    o = ffrun(['ffmpeg', '-nostdin', '-hide_banner', '-nostats'] + inputs[:] + ['-filter_complex', ';'.join(
        [f.replace(f"[{k + 1}:a]", f"[{k}:a]", 1) for k, f in enumerate(filt)] + [mix + (',' + chain if chain else '') + ",loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json[m]"]),
        '-map', '[m]', '-f', 'null', '-'], capture_output=True, text=True).stderr
    r = loudnorm_json(o)
    if not r: print(o[-1500:]); sys.exit(1)
    return r
ln = fit(measure, mode=False if os.environ.get('MUX_LIMITER') == '0' else 'auto')
fc = ';'.join(filt + [mix + "," + ln + "[aout]"])
ffrun(['ffmpeg', '-nostdin', '-y', '-loglevel', 'error', '-framerate', fps, '-i', os.path.join(fr, 'f_%05d.jpg')] + inputs + ['-filter_complex', fc, '-map', '0:v', '-map', '[aout]',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-t', f"{tl['total']:.3f}", '-movflags', '+faststart', out], check=True)
print('muxed', out, tl['total'])
