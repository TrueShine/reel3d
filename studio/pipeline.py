"""Shared render cache and FFmpeg finishing pipeline. No third-party Python modules."""

import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from dataclasses import dataclass
from fractions import Fraction

from .motion import impacts
from .sound import synthesize
from .validate import validate

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "studio"


@dataclass(frozen=True)
class Quality:
    width: int
    out_width: int
    samples: int
    fps: int

    @property
    def height(self):
        return self.width * 16 // 9

    @property
    def out_height(self):
        return self.out_width * 16 // 9


PRESETS = {
    "draft": Quality(360, 360, 3, 12),
    "story": Quality(540, 540, 4, 12),
    "final": Quality(720, 1080, 6, 24),
    "master": Quality(1080, 1080, 20, 24),
}


def executable(key):
    binary = os.environ.get(key.upper()) or shutil.which(key)
    if not binary and key == "blender":
        binary = "/Applications/Blender.app/Contents/MacOS/Blender"
    if not binary or not Path(binary).is_file():
        raise RuntimeError(
            f"{key} 실행 파일을 찾을 수 없습니다. {key.upper()} 환경 변수를 확인하세요."
        )
    return str(binary)


def run(args):
    subprocess.run([str(x) for x in args], check=True)


def read_story(source):
    path = Path(source).expanduser()
    if not path.is_file():
        path = ROOT / "stories" / f"{source}.json"
    story = json.loads(path.read_text(encoding="utf-8-sig"))
    validate(story)
    story.setdefault("style", "neon")
    return story


def write_json(path, payload):
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def canonical(value):
    # Editors that round-trip JSON through JS write 1.0 as 1.
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {k: canonical(v) for k, v in value.items()}
    if isinstance(value, list):
        return [canonical(x) for x in value]
    return value


def visual_key(story, quality):
    """Post-production changes should not require another 3D render."""
    excluded = {
        "title",
        "channel",
        "series",
        "description",
        "episode",
        "captions",
        "sounds",
        "music",
    }
    data = {k: v for k, v in story.items() if k not in excluded}
    h = hashlib.sha256()
    h.update(
        json.dumps(
            [canonical(data), vars(quality)], sort_keys=True, ensure_ascii=False
        ).encode()
    )
    for name in ["render", "geometry", "motion", "props", story["scene"], "neon"] + (
        ["night"]
        if story.get("style", "neon") == "neon"
        else ["tabby", "kitchen", "room"]
    ):
        filename = STUDIO / (name if "." in name else f"{name}.py")
        h.update(filename.read_bytes())
    return h.hexdigest()


def frame_count(story, quality):
    return max(1, round(story["duration"] * quality.fps))


def valid_png(path, q):
    if not path.is_file() or path.stat().st_size < 40:
        return False
    with path.open("rb") as f:
        header = f.read(24)
        f.seek(-12, 2)
        return (
            header.startswith(b"\x89PNG\r\n\x1a\n")
            and header[16:24] == struct.pack(">II", q.width, q.height)
            and f.read()[4:8] == b"IEND"
        )


def frame_path(folder, index):
    return folder / f"{index:05d}.png"


def render_frames(story, q, indices, folder, *, cpu=False, fresh=False):
    folder.mkdir(parents=True, exist_ok=True)
    pending = [i for i in indices if fresh or not valid_png(frame_path(folder, i), q)]
    if not pending:
        print(f"렌더 캐시 사용 · {len(indices)}장")
        return
    job = dict(
        script=story,
        fps=q.fps,
        width=q.width,
        height=q.height,
        samples=q.samples,
        indices=pending,
        frames=str(folder.resolve()),
        gpu=not cpu,
    )
    print(f"Blender · {q.width}×{q.height} · {len(pending)}장 렌더링", flush=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "render.json"
        write_json(path, job)
        run(
            [
                executable("blender"),
                "-b",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                STUDIO / "render.py",
                "--",
                path,
            ]
        )
    if any(not valid_png(frame_path(folder, i), q) for i in pending):
        raise RuntimeError("불완전한 프레임이 있습니다. 같은 명령으로 다시 시작하세요.")


def cues(story):
    events = list(story.get("sounds", []))
    if story["scene"] == "bell":
        events.extend(
            dict(at=t, kind="ding", gain=0.74) for t, _, _ in story["presses"]
        )
        night = story.get("style", "neon") == "neon"
        events.extend(
            dict(at=t, kind="drop" if night else "biscuit", gain=0.91)
            for t in impacts(story)
        )
    return events


def srt_time(seconds):
    sec, ms = divmod(round(seconds * 1000), 1000)
    minute, sec = divmod(sec, 60)
    hour, minute = divmod(minute, 60)
    return f"{hour:02d}:{minute:02d}:{sec:02d},{ms:03d}"


def write_notes(story, video):
    blocks = [
        f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n"
        for i, c in enumerate(story["captions"], 1)
    ]
    video.with_suffix(".srt").write_text("\n".join(blocks), encoding="utf-8")
    text = story["title"] + "\n\n" + story.get("description", "") + "\n"
    video.with_suffix(".txt").write_text(text, encoding="utf-8")


def inspect_video(path):
    data = subprocess.check_output(
        [
            executable("ffprobe"),
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames,sample_rate,channels,pix_fmt,duration",
            "-of",
            "json",
            str(path),
        ]
    )
    return {s["codec_type"]: s for s in json.loads(data)["streams"]}


def verify(path, width, frames, fps):
    streams = inspect_video(path)
    v, a = streams.get("video", {}), streams.get("audio", {})
    if not (
        v.get("codec_name") == "h264"
        and v.get("width") == width
        and v.get("height") == width * 16 // 9
        and Fraction(v.get("avg_frame_rate", "0")) == fps
        and int(v.get("nb_frames", 0)) == frames
        and v.get("pix_fmt") == "yuv420p"
        and a.get("codec_name") == "aac"
        and a.get("sample_rate") == "48000"
        and a.get("channels") == 2
        and abs(float(a.get("duration", 0)) - frames / fps) < 0.055
    ):
        raise RuntimeError(f"출력 검증 실패 · {streams}")
    return streams


def cached_clip(story, q):
    folder = ROOT / "previews"
    base = folder / (story["scene"] + ".mp4")
    manifest = folder / "manifest.json"
    if base.is_file() and manifest.is_file():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if data.get(story["scene"]) == visual_key(story, q):
            verify(base, q.width, frame_count(story, q), q.fps)
            return base
    return None


def overlay_files(story, q, tmp, brand, captions, frame=None):
    if not brand and not captions:
        return []
    script = tmp / "story.json"
    write_json(script, story)
    run(
        [
            executable("swift"),
            "-module-cache-path",
            tmp.parent / "swift-cache",
            ROOT / "tools/titles.swift",
            script,
            tmp,
            q.out_width,
            q.out_height,
        ]
    )
    layers = [(tmp / "brand.png", None)] if brand else []
    if captions:
        for i, c in enumerate(story["captions"]):
            start, end = (math.ceil(c[k] * q.fps - 1e-7) for k in ("start", "end"))
            if frame is None or start <= frame < end:
                layers.append(
                    (tmp / f"{i:03d}.png", (start, end) if frame is None else None)
                )
    return layers


def finish(
    story,
    q,
    source,
    dest,
    tmp,
    *,
    brand=True,
    captions=True,
    music=True,
    frame=None,
    narration=None,
    base=False,
):
    """Composite either a frame folder or a checked clean master. Never overwrite the source."""
    still = frame is not None
    frames = frame_count(story, q)
    tmp.mkdir(exist_ok=True, parents=True)
    dest.parent.mkdir(exist_ok=True, parents=True)
    cmd = [
        executable("ffmpeg"),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-filter_complex_threads",
        "3",
    ]
    if source.is_dir():
        if still:
            cmd += ["-i", frame_path(source, frame)]
        else:
            cmd += ["-framerate", q.fps, "-start_number", 0, "-i", source / "%05d.png"]
    else:
        if still:
            cmd += ["-ss", f"{frame / q.fps:.7f}"]
        cmd += ["-i", source]
    width = q.width if base else q.out_width
    filters = []
    preprocess = "setsar=1,"
    if source.is_dir() and not still:
        preprocess += "hqdn3d=0.42:0.35:0.90:0.7,"
    filters.append(
        f"[0:v]{preprocess}scale={width}:-2:flags=lanczos:out_color_matrix=bt709,format=yuv420p[v0]"
    )
    layers = overlay_files(
        story, q, tmp, brand and not base, captions and not base, frame
    )
    for i, (file, interval) in enumerate(layers, 1):
        cmd += ["-i", file]
        when = (
            ""
            if interval is None
            else f":enable='gte(n,{interval[0]})*lt(n,{interval[1]})'"
        )
        filters.append(f"[v{i - 1}][{i}:v]overlay=x=0:y=0:repeatlast=1{when}[v{i}]")
    if not still:
        snd = tmp / "mix.wav"
        duration = frames / q.fps
        synthesize(
            snd,
            duration,
            cues(story),
            music=music,
            neon=story.get("style", "neon") == "neon",
        )
        cmd += ["-i", snd]
        i = len(layers) + 1
        if narration:
            cmd += ["-i", narration]
            filters.append(f"[{i}:a]volume=0.45[bed]")
            filters.append(f"[{i + 1}:a]aresample=48000,apad[voice]")
            filters.append(
                "[bed][voice]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.78:level=0:latency=1[mix]"
            )
        else:
            # Leave room for transient peaks after AAC encoding.
            if story["scene"] == "bell":
                filters.append(f"[{i}:a]alimiter=limit=0.78:level=0:latency=1[mix]")
            else:
                filters.append(
                    f"[{i}:a]volume=3.75dB,aresample=192000,"
                    "alimiter=limit=0.42:level=false:latency=1:release=110,aresample=48000[mix]"
                )
    cmd += ["-filter_complex", ";".join(filters), "-map", f"[v{len(layers)}]"]
    if still:
        cmd += ["-frames:v", "1", "-pix_fmt", "rgb24"]
    else:
        cmd += [
            "-map",
            "[mix]",
            "-t",
            f"{duration:.8f}",
            "-c:v",
            "libx264",
            "-crf",
            "13" if base else "16",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-g",
            q.fps * 2,
            "-c:a",
            "aac",
            "-ar",
            48000,
            "-ac",
            2,
            "-b:a",
            "192k",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-metadata",
            "title=" + story["title"],
            "-metadata",
            "artist=" + story["channel"],
            "-movflags",
            "+faststart",
        ]
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        partial = Path(temp) / ("composite" + dest.suffix)
        run(cmd + [partial])
        if not still:
            verify(partial, width, frames, q.fps)
        partial.replace(dest)
    if not still and not base:
        write_notes(story, dest)
    return dest
