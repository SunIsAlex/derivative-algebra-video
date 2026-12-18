"""Parallel & GitHub-Actions-sharded 10-chapter renderer and MP4/SRT muxer for 《求导妙解数学题》."""

import argparse
import json
import os
import subprocess
import time
from multiprocessing import Pool
from pathlib import Path

import render


def load_or_build_timeline(rebuild=False):
    tl_path = Path("build/timeline.json")
    if tl_path.exists() and not rebuild:
        return json.loads(tl_path.read_text(encoding="utf-8"))
    import tts

    timeline = []
    start = 0.0
    for si, sc in enumerate(tts.SCENES):
        cur = start + tts.LEAD
        cues = []
        for li, ln in enumerate(sc["lines"]):
            text = ln[0]
            _, path = tts.clip(si, li)
            if not os.path.exists(path):
                raise FileNotFoundError(f"Missing audio clip: {path}")
            dur = tts.duration(path)
            cues.append(dict(file=path, start=cur, end=cur + dur, text=text))
            cur += dur + tts.GAP
        end = cur - tts.GAP + tts.TAIL
        timeline.append(dict(kind=sc["kind"], title=sc["title"], cues=cues, start=start, end=end))
        start = end
    tl_path.parent.mkdir(parents=True, exist_ok=True)
    tl_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    return timeline


def warmup_cache(timeline):
    """Precompile all MathJax formulas and warm up every cue start/mid/end so worker shards never invoke Node."""
    render.precompile_all(timeline)
    for s in timeline:
        # Warm up every cue start/mid/end plus fine-grained fractions so transient animation states are cached
        times = []
        for c in s["cues"]:
            dur = c["end"] - c["start"]
            times.extend([c["start"] + 0.02, c["start"] + 0.5 * dur, c["end"] - 0.02])
        times.extend(
            s["start"] + (i / 20.0) * (s["end"] - s["start"])
            for i in range(21)
        )
        for t in times:
            render.frame(s, t)
    render.render_cover()
    print(f"Cache warm-up complete across {len(timeline)} chapters.", flush=True)


def render_part(args):
    si, s = args
    os.makedirs("build", exist_ok=True)
    path = "build/part%02d.mp4" % si
    start, end = s["start"], s["end"]
    n_start, n_end = round(start * 24), round(end * 24)
    print(f"Rendering chapter {si:02d} ({end - start:.2f}s, {n_end - n_start} frames)", flush=True)
    t0 = time.time()
    tmp = path + ".tmp.mp4"
    enc = subprocess.Popen(
        (
            "ffmpeg -y -loglevel error -f rawvideo -pixel_format rgb24 "
            "-video_size 1920x1080 -framerate 24 -i - "
            "-c:v libx264 -preset ultrafast -crf 16 -pix_fmt yuv420p " + tmp
        ).split(),
        stdin=subprocess.PIPE,
    )
    for n in range(n_start, n_end):
        enc.stdin.write(render.frame(s, n / 24).tobytes())
    enc.stdin.close()
    assert enc.wait() == 0
    os.replace(tmp, path)
    dt = time.time() - t0
    print(f"Done chapter {si:02d} in {dt:.1f}s ({(n_end - n_start) / max(0.1, dt):.1f} fps)", flush=True)
    return si


def merge_all(timeline):
    parts = []
    for si in range(len(timeline)):
        p = Path("build/part%02d.mp4" % si)
        if not p.exists():
            raise FileNotFoundError(f"Missing rendered chapter segment: {p}")
        parts.append(f"file 'part{si:02d}.mp4'")
    Path("build/parts.txt").write_text("\n".join(parts) + "\n", encoding="utf-8")

    render.audio(timeline)
    subprocess.run(
        "ffmpeg -loglevel warning -y -f concat -safe 0 -i build/parts.txt -i build/voice.wav "
        "-c:v copy -c:a aac -b:a 128k -movflags +faststart 求导妙解数学题.mp4".split(),
        check=True,
    )
    render.render_cover()
    print("ALL DONE:", round(timeline[-1]["end"], 2), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true", help="Precompile MathJax cache & verify glyphs")
    ap.add_argument("--chapter", type=int, default=None, help="Render a single chapter index (0..9)")
    ap.add_argument("--merge", action="store_true", help="Concat parts, mux audio/SRT, render cover")
    ap.add_argument("--force", action="store_true", help="Force re-render existing local parts")
    ap.add_argument("--workers", type=int, default=4, help="Parallel local worker count")
    args = ap.parse_args()

    timeline = load_or_build_timeline()

    if args.prepare:
        warmup_cache(timeline)
        subprocess.run(["python3", "render.py", "subcheck"], check=True)
        return

    if args.chapter is not None:
        si = args.chapter
        if not (0 <= si < len(timeline)):
            raise ValueError(f"Invalid chapter index {si}, expected 0..{len(timeline) - 1}")
        render_part((si, timeline[si]))
        return

    if args.merge:
        merge_all(timeline)
        return

    # Default local full pipeline
    warmup_cache(timeline)
    jobs = []
    for si, s in enumerate(timeline):
        path = "build/part%02d.mp4" % si
        if args.force or not os.path.exists(path):
            jobs.append((si, s))
    if jobs:
        with Pool(min(args.workers, len(jobs))) as pool:
            pool.map(render_part, jobs)
    merge_all(timeline)
    subprocess.run(["python3", "render.py", "preview"], check=True)


if __name__ == "__main__":
    main()
