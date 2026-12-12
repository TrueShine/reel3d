import copy
import json
from pathlib import Path
import re
import unittest

from studio.sound import KINDS
from studio.validate import validate


STORIES = Path(__file__).resolve().parents[1] / "stories"


class StoryValidation(unittest.TestCase):
    def setUp(self):
        camera = dict(
            eye=[0, -5, 2], aim=[0, 0, 1], focus=[0, 0, 1], width=2, fstop=1.4
        )
        self.story = {
            "channel": "쇼츠",
            "episode": "01",
            "series": "네온 고양이",
            "title": "벨",
            "scene": "bell",
            "duration": 10,
            "palette": {"bell": "fc1234"},
            "shots": [dict(camera, at=0, to={"width": 1.6}), dict(camera, at=5)],
            "acting": [[0] * 7, [10, 0, 0, 0, 0, 0, 0]],
            "blinks": [[1, 0.1]],
            "captions": [
                dict(start=0, end=2, text="벨 한 번", accent="한 번"),
                dict(start=2, end=10, text="다시"),
            ],
            "sounds": [dict(at=0.5, kind="ding")],
            "presses": [[0.5, 1, 0.9]],
        }

    def test_examples(self):
        for path in sorted(STORIES.glob("*.json")):
            with self.subTest(path=path):
                story = json.loads(path.read_text(encoding="utf-8"))
                self.assertIs(validate(story), story)

    def test_extensions_and_all_sounds(self):
        self.story["extra"] = {"author": "제작팀"}
        self.story["style"] = "neon"
        self.story["sounds"] = [dict(at=0, kind=kind) for kind in sorted(KINDS)]
        self.story["escape"] = 2
        self.story["palette"]["bowl"] = "#12aBef"
        self.assertIs(validate(self.story), self.story)
        self.story["style"] = "day"
        validate(self.story)

    def test_errors_point_to_the_field(self):
        cases = [
            (("episode",), 1, "episode"),
            (("scene",), [], "scene"),
            (("style",), "night", "style"),
            (("duration",), 181, "duration"),
            (("duration",), True, "duration"),
            (("duration",), 0, "duration"),
            (("shots",), [], "shots"),
            (("shots", 0, "at"), 0.1, "shots[0].at"),
            (("shots", 1, "at"), 0, "shots[1].at"),
            (("shots", 0, "focus"), [0, 1], "shots[0].focus"),
            (("shots", 0, "fstop"), 0, "shots[0].fstop"),
            (("shots", 0, "to", "width"), -1, "shots[0].to.width"),
            (("acting", 0), [0] * 6, "acting[0]"),
            (("acting", 1, 0), 0, "acting[1][0]"),
            (("blinks", 0, 1), 0.008, "blinks[0][1]"),
            (("captions", 1, "start"), 0.5, "captions[1].start"),
            (("captions", 0, "text"), "하나\n둘\n셋", "captions[0].text"),
            (("captions", 0, "accent"), "없는 문구", "captions[0].accent"),
            (("captions", 0, "y"), 1.01, "captions[0].y"),
            (("captions", -1, "end"), 181, "captions[1].end"),
            (("sounds", 0, "kind"), "unknown", "sounds[0].kind"),
            (("sounds", 0, "gain"), -1, "sounds[0].gain"),
            (("sounds", 0, "pitch"), 0, "sounds[0].pitch"),
            (("sounds", 0, "at"), 10, "sounds[0].at"),
            (("sounds", 0, "length"), -3, "sounds[0].length"),
            (("palette", "bell"), "#123", "palette.bell"),
            (("presses",), [], "presses"),
            (("presses", 0, 1), 2.0, "presses[0][1]"),
            (("presses", 0, 2), -0.1, "presses[0][2]"),
            (("presses", 0), [9, 5, 0.7], "presses[0]"),
            (("escape",), 10, "escape"),
            (("extra",), {"x": float("nan")}, "extra.x"),
            (("duration",), float("inf"), "duration"),
        ]
        for route, bad, expected in cases:
            with self.subTest(path=expected, value=bad):
                story = copy.deepcopy(self.story)
                node = story
                for key in route[:-1]:
                    node = node[key]
                node[route[-1]] = bad
                with self.assertRaisesRegex(ValueError, re.escape(expected)):
                    validate(story)

    def test_minimal_story_and_duration_endpoint(self):
        self.story["captions"] = []
        self.story["blinks"] = []
        for key in ("sounds", "palette", "style", "description"):
            self.story.pop(key, None)
        self.story["presses"] = [[self.story["duration"] - 1, 2, 0.917]]
        validate(self.story)

    def test_press_configuration_is_scene_specific(self):
        self.story["scene"] = "cups"
        with self.assertRaisesRegex(ValueError, "presses"):
            validate(self.story)
        del self.story["presses"]
        self.story["escape"] = 3
        with self.assertRaisesRegex(ValueError, "escape"):
            validate(self.story)

    def test_required_fields(self):
        for key in (
            "scene",
            "series",
            "title",
            "episode",
            "channel",
            "duration",
            "acting",
            "blinks",
            "shots",
            "captions",
            "presses",
        ):
            with self.subTest(missing=key):
                story = self.story.copy()
                del story[key]
                with self.assertRaisesRegex(ValueError, key):
                    validate(story)


if __name__ == "__main__":
    unittest.main()
