#!/usr/bin/env python3
"""Render Korean 9:16 stories from a JSON timeline with Blender and FFmpeg."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from studio.pipeline import (
    ROOT,
    PRESETS,
    read_story,
    visual_key,
    cached_clip,
    render_frames,
    finish,
    frame_count,
    write_json,
    executable,
)


def parser():
    app = argparse.ArgumentParser(description="Reel3D 제작 도구")
    ops = app.add_subparsers(dest="command", required=True)
    new = ops.add_parser("new", help="기존 이야기를 복사해 대본 만들기")
    new.add_argument("story", help="bell, cups, star, day 또는 JSON 파일")
    new.add_argument("path", type=Path, help="만들 JSON 파일 경로")
    check = ops.add_parser("check", help="에피소드와 실행 도구 확인")
    check.add_argument("story", nargs="?", default="bell")
    for name, description in [
        ("still", "지정한 시각의 세로 스틸 한 장"),
        ("render", "동영상과 자막, 업로드용 문구 만들기"),
    ]:
        op = ops.add_parser(name, help=description)
        op.add_argument("story", help="bell, cups, star, day 또는 JSON 파일")
        op.add_argument(
            "--quality", choices=PRESETS, default="final", help="기본값 final"
        )
        op.add_argument("--out", type=Path, help="결과 파일 경로")
        op.add_argument(
            "--work",
            type=Path,
            default=ROOT / ".cache",
            help="중간 렌더와 Swift 캐시 경로",
        )
        op.add_argument("--cpu", action="store_true", help="Blender에서 GPU 사용 안 함")
        op.add_argument(
            "--fresh",
            action="store_true",
            help="저장한 3D 프레임을 무시하고 다시 렌더링",
        )
        op.add_argument("--no-brand", action="store_true", help="시리즈 이름 숨기기")
        op.add_argument("--no-captions", action="store_true", help="한글 자막 숨기기")
        if name == "still":
            op.add_argument("--at", type=float, default=0, help="초 단위 시각")
        else:
            op.add_argument("--no-music", action="store_true", help="배경 음악 제외")
            op.add_argument("--voice", type=Path, help="직접 녹음한 내레이션 파일")
    return app


def main(args=None):
    opts = parser().parse_args(args)
    story = read_story(opts.story)
    if opts.command == "check":
        print(
            f"{story['title']} · {story['duration']}초 · {len(story['shots'])}컷 · 대본 검증 통과"
        )
        for key in ["blender", "ffmpeg", "ffprobe", "swift"]:
            print("  " + executable(key))
        return
    if opts.command == "new":
        path = opts.path.expanduser()
        if path.exists() or path.suffix.lower() != ".json":
            raise ValueError("아직 존재하지 않는 .json 경로를 입력하세요.")
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, story)
        print(path.resolve())
        return
    still = opts.command == "still"
    voice = getattr(opts, "voice", None)
    if voice and not voice.is_file():
        raise ValueError("내레이션 파일이 없습니다.")
    q = PRESETS[opts.quality]
    count = frame_count(story, q)
    frame = None
    if still:
        if not 0 <= opts.at < story["duration"]:
            raise ValueError("스틸 시각은 0초부터 영상이 끝나기 전까지 입력하세요.")
        frame = min(count - 1, round(opts.at * q.fps))
    ext = ".png" if still else ".mp4"
    name = (
        Path(opts.story).stem
        + "-"
        + opts.quality
        + (f"-{frame:05d}" if still else "")
        + ext
    )
    dest = (opts.out or ROOT / "build" / name).expanduser().resolve()
    if dest.suffix.lower() != ext:
        raise ValueError(f"출력 경로는 {ext}로 끝나야 합니다.")
    if (ROOT / "previews") in dest.parents:
        raise ValueError("원본을 보호하기 위해 previews 밖의 경로를 사용하세요.")
    if voice and voice.resolve() == dest:
        raise ValueError("내레이션과 출력 경로를 분리하세요.")
    work = opts.work.expanduser().resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = None if opts.fresh else cached_clip(story, q)
    if source:
        print("기본 영상 재사용 · " + source.name, flush=True)
    else:
        source = work / visual_key(story, q)[:24]
        render_frames(
            story,
            q,
            [frame] if still else range(count),
            source,
            cpu=opts.cpu,
            fresh=opts.fresh,
        )
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        finish(
            story,
            q,
            source,
            dest,
            Path(tmp),
            brand=not opts.no_brand,
            captions=not opts.no_captions,
            frame=frame,
            music=not getattr(opts, "no_music", False),
            narration=voice,
        )
    print(f"완료 · {dest}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"제작 중단 · {error}")
