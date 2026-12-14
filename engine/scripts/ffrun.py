#!/usr/bin/env python3
"""ffrun: run ffmpeg with a stall watchdog. Every long ffmpeg call in the skill goes through run().

ffmpeg 8's threaded scheduler can deadlock on big graphs (all threads parked, 0% CPU, output without a moov atom;
hangs of 51 min, 8 h and 15 h on 2026-10-17). Nothing in ffmpeg times that out, so this does:

  - `-nostdin` always; `-progress <tmpfile> -stats_period 1` is added, and the run is killed when the progress counters
    (frame, out_time, total_size) stop moving for `stall` seconds (default 90; FFRUN_STALL overrides) AND the process's
    CPU time stopped moving too. A deadlock parks every thread at 0% CPU; a legitimately slow first frame (a --scale 3
    take with a long pre-roll, perspective on every frame, a loaded machine) burns minutes of CPU before its first
    progress line, and was killed as a "stall" in testing. Rising CPU time is progress;
  - before starting it waits while a take holds the recording lock (scripts/wait_idle.sh --for render): a render that
    starts mid-take slows the take's pages and frames off the narration clock. VIDEO_CREATION_SKILLS_NO_WAIT=1 skips the wait;
  - on a stall it retries once with `fallback` (a different argv, e.g. the safe configuration), or the same argv when
    none is given, with `-filter_threads 1 -filter_complex_threads 1` added;
  - if the retry stalls too it raises FFStall with a clear message (what stalled, where, the saved command) instead of
    hanging. Nothing is ever left running: the child is killed on any exit path.

usage (as subprocess.run, same return type):
    from ffrun import run
    r = run(['ffmpeg', '-y', ...], label='main render', capture_output=True, text=True)
    run(argv, label='pre-pass', check=True)          # raises CalledProcessError on a non-zero exit, like subprocess
CLI (wrap any ffmpeg command):  ffrun.py [--stall S] [--label L] -- ffmpeg ...
"""
import os, subprocess, sys, tempfile, time

STALL = float(os.environ.get('FFRUN_STALL', 90))


class FFStall(RuntimeError):
    pass


def _prep(argv, extra=()):
    a = list(argv)
    assert os.path.basename(a[0]) == 'ffmpeg', a[0]
    head = [a[0]]
    if '-nostdin' not in a: head.append('-nostdin')
    return head + list(extra) + a[1:]


def _counters(path):
    """The last progress block's moving counters, or None before the first block."""
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 4096)); txt = f.read().decode('utf-8', 'replace')
    except OSError:
        return None
    blk = txt.rsplit('progress=', 2)
    if len(blk) < 2: return None
    last = blk[-2] if txt.rstrip().endswith(('progress=continue', 'progress=end')) else blk[-1]
    kv = dict(l.split('=', 1) for l in last.splitlines() if '=' in l)
    return tuple(kv.get(k, '') for k in ('frame', 'out_time_us', 'total_size'))


def _cpu(pid):
    try: return subprocess.run(['ps', '-o', 'time=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
    except Exception: return '?'


def _cpu_s(pid):
    """the process's CPU time in seconds (user + system), or None"""
    t = _cpu(pid)
    try:
        d, _, hms = t.rpartition('-'); parts = [float(x) for x in hms.split(':')]
        sec = sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
        return sec + (int(d) * 86400 if d else 0)
    except Exception: return None


def _wait_for_take(label):
    if '1' in (os.environ.get('VIDEO_CREATION_SKILLS_NO_WAIT'), os.environ.get('EXPLAINER_NO_WAIT'), os.environ.get('FFRUN_NO_WAIT')): return   # EXPLAINER_NO_WAIT: legacy
    sh = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wait_idle.sh')
    if os.path.exists(sh): subprocess.run(['bash', sh, '--for', 'render', '--max', os.environ.get('FFRUN_TAKE_WAIT', '3600')])


def _once(argv, stall, label, input_bytes, cwd):
    """-> (returncode | None on stall, stdout bytes, stderr bytes, last counters)"""
    pf = tempfile.NamedTemporaryFile(prefix='ffrun_', suffix='.progress', delete=False); pf.close()
    of = tempfile.TemporaryFile(); ef = tempfile.TemporaryFile()   # files, not pipes: a full pipe can't block ffmpeg
    full = _prep(argv, ['-progress', pf.name, '-stats_period', '1'])
    p = subprocess.Popen(full, stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL, stdout=of, stderr=ef, cwd=cwd)
    try:
        if input_bytes is not None:
            p.stdin.write(input_bytes); p.stdin.close()
        last, moved = None, time.time(); cpu0, cpu_t = None, 0.0
        while True:
            try:
                rc = p.wait(timeout=1.0); break
            except subprocess.TimeoutExpired:
                pass
            c = _counters(pf.name)
            if c != last: last, moved = c, time.time()
            elif time.time() - cpu_t > 10:            # every 10 s: is it computing? (a deadlock sits at 0% CPU)
                cs = _cpu_s(p.pid); cpu_t = time.time()
                if cs is not None and cpu0 is not None and cs - cpu0 > 2.0: moved = time.time()
                if cs is not None: cpu0 = cs
            if time.time() - moved > stall:
                cpu = _cpu(p.pid)
                p.kill(); p.wait()
                return None, b'', _read(ef), (last, cpu)
        return rc, _read(of), _read(ef), (last, None)
    finally:
        if p.poll() is None: p.kill(); p.wait()
        for f in (of, ef): f.close()
        try: os.unlink(pf.name)
        except OSError: pass


def _read(f):
    f.seek(0); return f.read()


def run(argv, *, label='ffmpeg', stall=None, fallback=None, check=False, capture_output=False, text=False, input=None,
        cwd=None, timeout=None, **_ignored):
    """subprocess.run-compatible ffmpeg runner with a stall watchdog and one retry (see module doc)."""
    stall = float(stall or STALL)
    _wait_for_take(label)
    retry = list(fallback) if fallback else _prep(argv, ['-filter_threads', '1', '-filter_complex_threads', '1'])
    inp = input.encode() if isinstance(input, str) else input
    for attempt, a in enumerate((argv, retry)):
        rc, out, err, (last, cpu) = _once(a, stall, label, inp, cwd)
        if rc is not None: break
        where = f"frame={last[0]} out_time_us={last[1]}" if last else 'before the first frame'
        print(f"ffrun: {label}: no progress for {stall:.0f}s at {where} (cpu {cpu}); killed"
              + ('; retrying with the fallback configuration' if attempt == 0 else ''), file=sys.stderr, flush=True)
    else:
        save = os.path.join(tempfile.gettempdir(), f"ffrun_stalled_{int(time.time())}.txt")
        with open(save, 'w') as f: f.write(repr(list(argv)) + '\n' + repr(retry) + '\n')
        raise FFStall(f"ffmpeg stalled twice ({label}): no progress for {stall:.0f}s, also with the fallback. "
                      f"Commands saved to {save}. stderr tail: {err[-800:].decode('utf-8', 'replace')}")
    if not capture_output:                            # behave like subprocess.run without capture: pass output through
        if out: sys.stdout.buffer.write(out); sys.stdout.flush()
        if err: sys.stderr.buffer.write(err); sys.stderr.flush()
        out = err = None
    elif text:
        out, err = out.decode('utf-8', 'replace'), err.decode('utf-8', 'replace')
    cp = subprocess.CompletedProcess(argv, rc, out, err)
    if check and rc: raise subprocess.CalledProcessError(rc, argv, out, err)
    return cp


if __name__ == '__main__':
    args = sys.argv[1:]; st = None; lab = 'ffmpeg'
    while args and args[0] != '--':
        if args[0] == '--stall': st = float(args[1]); args = args[2:]
        elif args[0] == '--label': lab = args[1]; args = args[2:]
        else: sys.exit(__doc__)
    if not args: sys.exit(__doc__)
    try: sys.exit(run(args[1:], label=lab, stall=st).returncode)
    except FFStall as e: sys.exit(f'ffrun: {e}')
