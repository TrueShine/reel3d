"""Validate the episode JSON before starting Blender or the compositor."""

from math import isfinite
import re

from .sound import KINDS


def _check(condition, path, message):
    if not condition:
        raise ValueError(f"{path}: {message}")


def _object(value, path):
    _check(isinstance(value, dict), path, "객체여야 합니다.")
    return value


def _list(value, path, *, nonempty=False):
    _check(isinstance(value, list), path, "배열이어야 합니다.")
    if nonempty:
        _check(value, path, "항목이 하나 이상 필요합니다.")
    return value


def _number(value, path):
    valid = type(value) in (int, float)
    if valid:
        try:
            valid = isfinite(value)
        except OverflowError:
            valid = False
    _check(valid, path, "유한한 숫자여야 합니다.")
    return value


def _text(value, path):
    _check(
        isinstance(value, str) and value.strip(),
        path,
        "비어 있지 않은 문자열이 필요합니다.",
    )
    return value


def _row(value, path, width):
    _list(value, path)
    _check(len(value) == width, path, f"숫자 {width}개가 필요합니다.")
    return [_number(n, f"{path}[{i}]") for i, n in enumerate(value)]


def _camera_values(obj, path, partial=False):
    for key in ("eye", "aim", "focus", "width", "fstop"):
        if partial and key not in obj:
            continue
        field = f"{path}.{key}"
        if key in ("width", "fstop"):
            _check(_number(obj.get(key), field) > 0, field, "양수여야 합니다.")
        else:
            _row(obj.get(key), field, 3)


def _check_finite_json(value, path="$"):
    if type(value) in (int, float):
        _number(value, path)
    elif isinstance(value, dict):
        for key, child in value.items():
            _check_finite_json(child, f"{path}.{key}")
    elif isinstance(value, list):
        for i, child in enumerate(value):
            _check_finite_json(child, f"{path}[{i}]")


def validate(story):
    """Return the original validated dictionary. Report the first invalid JSON path."""
    _object(story, "$")
    _check_finite_json(story)
    for key in ("channel", "series", "episode", "title"):
        _text(story.get(key), key)
    if "description" in story:
        _check(
            isinstance(story["description"], str), "description", "문자열이어야 합니다."
        )
    scene = story.get("scene")
    _check(
        scene in ("bell", "cups", "signs"),
        "scene",
        "bell, cups 또는 signs를 선택하세요.",
    )
    _check(
        story.get("style", "neon") in ("day", "neon"),
        "style",
        "day 또는 neon을 선택하세요.",
    )
    duration = _number(story.get("duration"), "duration")
    _check(0 < duration <= 180, "duration", "0초보다 길고 180초 이하여야 합니다.")

    palette = _object(story.get("palette", {}), "palette")
    for name, value in palette.items():
        _check(
            isinstance(value, str) and re.fullmatch(r"#?[a-fA-F0-9]{6}", value),
            f"palette.{name}",
            "6자리 RGB 색상 코드가 필요합니다.",
        )

    previous = -1
    for i, shot in enumerate(_list(story.get("shots"), "shots", nonempty=True)):
        path = f"shots[{i}]"
        _object(shot, path)
        at = _number(shot.get("at"), path + ".at")
        _check(i or at == 0, path + ".at", "첫 번째 샷은 0초에서 시작해야 합니다.")
        _check(
            previous < at < duration,
            path + ".at",
            "시작 시각은 증가해야 하며 영상 끝보다 빨라야 합니다.",
        )
        previous = at
        _camera_values(shot, path)
        if "to" in shot:
            _camera_values(
                _object(shot["to"], path + ".to"), path + ".to", partial=True
            )

    previous = -1
    for i, cue in enumerate(_list(story.get("acting"), "acting", nonempty=True)):
        path = f"acting[{i}]"
        at, *_ = _row(cue, path, 7)
        _check(
            0 <= at <= duration and at > previous,
            path + "[0]",
            "영상 범위 안에서 시각이 증가해야 합니다.",
        )
        previous = at
    for i, blink in enumerate(_list(story.get("blinks"), "blinks")):
        path = f"blinks[{i}]"
        at, width = _row(blink, path, 2)
        _check(0 <= at <= duration, path + "[0]", "영상 범위 안의 시각이 필요합니다.")
        _check(
            width > 0.008, path + "[1]", "눈 깜빡임의 반폭은 0.008초를 초과해야 합니다."
        )

    previous_end = 0
    for i, item in enumerate(_list(story.get("captions"), "captions")):
        path = f"captions[{i}]"
        _object(item, path)
        start = _number(item.get("start"), path + ".start")
        end = _number(item.get("end"), path + ".end")
        _check(
            previous_end <= start,
            path + ".start",
            "이전 자막과 겹치거나 0초보다 빠릅니다.",
        )
        _check(
            start < end <= duration,
            path + ".end",
            "시작보다 늦고 영상 길이 이내여야 합니다.",
        )
        previous_end = end
        text = _text(item.get("text"), path + ".text")
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        _check(len(lines) <= 2, path + ".text", "자막은 최대 두 줄입니다.")
        if "accent" in item:
            accent = item["accent"]
            _check(
                isinstance(accent, str) and any(accent in line for line in lines),
                path + ".accent",
                "강조 문구는 자막 한 줄 안에 있어야 합니다.",
            )
        y = _number(item.get("y", 0.72), path + ".y")
        _check(0 <= y <= 1, path + ".y", "화면 높이에 대한 비율은 0~1입니다.")

    for i, event in enumerate(_list(story.get("sounds", []), "sounds")):
        path = f"sounds[{i}]"
        _object(event, path)
        kind = _text(event.get("kind"), path + ".kind")
        _check(
            kind in KINDS,
            path + ".kind",
            "지원하는 효과음은 " + ", ".join(sorted(KINDS)) + "입니다.",
        )
        at = _number(event.get("at"), path + ".at")
        _check(
            0 <= at < duration, path + ".at", "영상이 끝나기 전의 시각이 필요합니다."
        )
        for key, default in (("gain", 1), ("pitch", 1), ("length", 0.5)):
            n = _number(event.get(key, default), f"{path}.{key}")
            _check(
                n > 0 if key == "pitch" else n >= 0,
                f"{path}.{key}",
                "양수여야 합니다." if key == "pitch" else "음수가 될 수 없습니다.",
            )

    if scene == "bell":
        for i, press in enumerate(
            _list(story.get("presses"), "presses", nonempty=True)
        ):
            path = f"presses[{i}]"
            at, count, delay = _row(press, path, 3)
            _check(
                0 <= at < duration,
                path + "[0]",
                "영상이 끝나기 전의 시각이 필요합니다.",
            )
            _check(
                type(count) is int and count >= 1,
                path + "[1]",
                "간식 개수는 1 이상의 정수여야 합니다.",
            )
            _check(delay >= 0, path + "[2]", "간식 지연 시간은 음수가 될 수 없습니다.")
            _check(
                at + delay + (count - 1) * 0.083 <= duration + 1e-9,
                path,
                "마지막 간식이 떨어지는 시각이 영상 길이를 넘습니다.",
            )
        if "escape" in story:
            at = _number(story["escape"], "escape")
            _check(
                0 < at < duration, "escape", "영상 시작과 끝 사이의 시각이 필요합니다."
            )
    else:
        for key in ("presses", "escape"):
            _check(key not in story, key, "bell 장면에서만 사용할 수 있습니다.")
    if scene == "signs":

        def curve(rows, path, mod):
            last = -1
            for i, row in enumerate(_list(rows, path, nonempty=True)):
                key = f"{path}[{i}]"
                t, x, y, z, scale, *extras = _row(row, key, mod)
                _check(
                    last < t <= duration and t >= 0,
                    key,
                    "키 시각은 범위 안에서 순서대로 입력하세요.",
                )
                _check(
                    scale >= 0 and (mod == 6 or scale <= 1),
                    key,
                    "크기는 0 이상, 앞발 뻗기는 0~1입니다.",
                )
                last = t

        if "paw" in story:
            curve(story["paw"], "paw", 5)
        for i, sign in enumerate(_list(story.get("signs"), "signs", nonempty=True)):
            path = f"signs[{i}]"
            _object(sign, path)
            _check(
                sign.get("shape") in (
                    "star", "bus", "moon", "fish", "bubble", "heart",
                    "umbrella", "cloud", "drop", "bolt", "music", "gift",
                ),
                path + ".shape",
                "지원하지 않는 네온 모양입니다.",
            )
            hue = sign.get("color")
            _check(
                isinstance(hue, str) and re.fullmatch(r"[a-fA-F0-9]{6}", hue),
                path + ".color",
                "6자리 RGB 코드를 입력하세요.",
            )
            curve(sign.get("keys"), path + ".keys", 6)
    return story
