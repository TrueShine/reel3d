"""Tests for retiming, motion, audio, cache reuse and the embedded editor drafts."""

from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
import wave

from studio.motion import bell_action, crumbs, impacts, track
from studio.pipeline import (
    ROOT,
    PRESETS,
    cues,
    frame_count,
    read_story,
    srt_time,
    visual_key,
)
from studio.sound import synthesize
from studio.validate import validate


class Production(unittest.TestCase):
    def test_timings(self):
        for name, duration in [("bell", 3), ("cups", 4), ("star", 3), ("day", 3)]:
            story = read_story(name)
            self.assertEqual(frame_count(story, PRESETS["final"]), duration * 24)
        self.assertEqual(srt_time(59.9999), "00:01:00,000")

    def test_paw_and_audio_synchronize(self):
        story = read_story("bell")
        self.assertEqual(len(impacts(story)), 2)
        sounds = cues(story)
        self.assertEqual(
            impacts(story),
            [
                e["at"]
                for e in sounds
                if e["kind"] == "drop" and "gain" in e and e["gain"] == 0.91
            ],
        )
        for t, n, delay in story["presses"]:
            pose, travel = bell_action(story, t)
            self.assertEqual(travel, -0.087)
            self.assertAlmostEqual(pose["paw"][2] - 0.166, 0.724 + travel)
            self.assertTrue(any(e["kind"] == "ding" and e["at"] == t for e in sounds))
        self.assertEqual(bell_action(story, 2.5)[1], 0)

    def test_rewind(self):
        keys = [[0, -1, 1], [2, 1, 5], [3, 0, 0]]
        self.assertEqual(track(keys, -1), [-1, 1])
        self.assertEqual(track(keys, 5), [0, 0])
        self.assertEqual(track(keys, 1), [0, 3])
        self.assertLess(crumbs(0, 0)[0][2], crumbs(0, -0.1)[0][2])
        self.assertEqual(crumbs(0, 0.5), crumbs(0, 3.12))

    def test_post_only_edits_reuse_footage(self):
        q = PRESETS["final"]
        story = read_story("bell")
        key = visual_key(story, q)
        another = deepcopy(story)
        another["title"] = "편집한 제목"
        another["captions"][0]["text"] = "또 누를 거야?"
        another["sounds"].clear()
        another["shots"][0]["eye"][0] = float(story["shots"][0]["eye"][0])
        another["acting"][0][0] = 0.0
        self.assertEqual(visual_key(another, q), key)
        another["acting"][0][1] += 1
        self.assertNotEqual(visual_key(another, q), key)
        self.assertNotEqual(visual_key(story, PRESETS["master"]), key)

    def test_neon_sound(self):
        with TemporaryDirectory() as temp:
            out = Path(temp) / "mix.wav"
            synthesize(out, 0.15, [dict(kind="ding", at=0.045)], music=False, neon=True)
            with wave.open(str(out)) as wav:
                self.assertEqual(wav.getparams()[:4], (2, 2, 48000, 7200))
                self.assertNotEqual(wav.readframes(7200), bytes(7200 * 4))

    def test_editor_defaults_match_script(self):
        html = (ROOT / "편집기.html").read_text(encoding="utf-8")
        drafts = json.loads(
            re.search(r'id="story-defaults">(.+?)</script>', html, re.S)[1]
        )
        self.assertEqual(
            drafts,
            {
                read_story(key)["scene"]: read_story(key)
                for key in ["bell", "cups", "star"]
            },
        )

    def test_invalid_sign(self):
        s = read_story("star")
        s["signs"][1]["shape"] = "asteroid"
        with self.assertRaisesRegex(ValueError, r"signs\[1\].shape"):
            validate(s)
        s = read_story("star")
        s["signs"][0]["keys"][0][4] = -1
        with self.assertRaisesRegex(ValueError, r"signs\[0\].keys"):
            validate(s)
