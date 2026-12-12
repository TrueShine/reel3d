"""Procedural stereo score and Foley for the cat shorts. Times are in seconds."""

from array import array
from functools import lru_cache
import math
from pathlib import Path
import random
import sys
import wave

RATE = 48000
KINDS = {
    "ding",
    "biscuit",
    "tap",
    "spark",
    "whoosh",
    "pop",
    "purr",
    "meow",
    "rustle",
    "stop",
    "hum",
    "swim",
    "drop",
}


def _buffer(seconds):
    return array("f", [0]) * round(RATE * seconds)


def _mode(out, at, frequency, level, decay, attack=0.001):
    """Add a damped resonant mode with a short hammer attack."""
    start = round(at * RATE)
    if frequency >= RATE * 0.48 or start >= len(out):
        return
    damping = math.exp(-1 / (decay * RATE))
    angle = math.tau * frequency / RATE
    a = 2 * math.cos(angle) * damping
    b = damping * damping
    y = level * math.sin(angle)
    prev = 0.0
    ramp = max(1, round(RATE * attack))
    stop = min(len(out), start + round(decay * RATE * 7))
    for i in range(start, stop):
        out[i] += y * min(1.0, (i - start) / ramp)
        y, prev = a * y - b * prev, y


def _noise(out, rng, at, length, level, decay, speed=0.24, highpass=0.02):
    start = round(RATE * at)
    count = min(len(out) - start, round(length * RATE))
    envelope = level
    damping = math.exp(-1 / (RATE * decay))
    fast = slow = 0.0
    for i in range(max(0, count)):
        fast += speed * (rng.uniform(-1, 1) - fast)
        slow += highpass * (fast - slow)
        out[start + i] += (fast - slow) * envelope * min(1.0, i / 24)
        envelope *= damping


@lru_cache(maxsize=64)
def _pluck(midi, bass=False):
    """Excite a short damped string, followed by the body's low resonance."""
    hz = 440 * 2 ** ((midi - 69) / 12)
    rng = random.Random((midi << 1) + bass)
    period = max(3, round(RATE / hz - 0.5))
    raw = [rng.uniform(-1, 1) for _ in range(period)]
    pos = round(period * 0.23)
    excitation = [x - raw[(i - pos) % period] for i, x in enumerate(raw)]
    averaged = 0.0
    for i, x in enumerate(excitation):
        averaged += 0.16 * (x - averaged)
        excitation[i] = averaged + 0.40 * math.sin(math.tau * i / period)
    tone = _buffer(0.9 if bass else 0.53)
    damping = 0.99977 if bass else 0.9985
    envelope = 1.0
    release = math.exp(-1 / (RATE * (0.21 if bass else 0.118)))
    index = 0
    for i in range(len(tone)):
        nxt = (index + 1) % period
        current = excitation[index]
        excitation[index] = damping * (0.51 * current + 0.49 * excitation[nxt])
        tone[i] = current * envelope * min(1.0, i / 105)
        index = nxt
        envelope *= release
    _mode(tone, 0, hz, 0.37 if bass else 0.20, 0.22 if bass else 0.105, 0.008)
    _mode(tone, 0.001, 107 if bass else 225, 0.11, 0.043)
    return tone


def _foley(kind, pitch, rng):
    lengths = {
        "ding": 1.6,
        "biscuit": 0.4,
        "tap": 0.18,
        "spark": 0.75,
        "whoosh": 0.32,
        "pop": 0.19,
        "purr": 0.88,
        "meow": 0.55,
        "rustle": 0.40,
        "hum": 0.88,
        "swim": 1.22,
        "drop": 0.34,
    }
    out = _buffer(lengths[kind])
    if kind == "ding":
        # A button click precedes the bright, inharmonic modes of a brass dome.
        _noise(out, rng, 0, 0.04, 0.62, 0.005, 0.42)
        _mode(out, 0, 236 * pitch, 0.32, 0.014)
        for hz, amp, decay in [
            (1695, 0.70, 0.315),
            (1703, 0.23, 0.295),
            (2561, 0.18, 0.13),
            (3671, 0.21, 0.17),
            (4852, 0.14, 0.085),
            (6550, 0.065, 0.045),
        ]:
            _mode(out, 0.005, hz * pitch, amp, decay)
    elif kind in ("biscuit", "tap"):
        # Softer secondary impacts fall close to the main contact.
        for at, level in (
            [(0, 1.0), (0.049, 0.36), (0.085, 0.12)]
            if kind == "biscuit"
            else [(0, 0.86)]
        ):
            _noise(out, rng, at, 0.042, level * 0.98, 0.008, 0.75)
            _mode(out, at, 460 * pitch, 0.29 * level, 0.014)
            if kind == "biscuit":
                _mode(out, at, 1182 * pitch, 0.49 * level, 0.043)
                _mode(out, at, 2773 * pitch, 0.24 * level, 0.027)
    elif kind == "spark":
        for offset, freq in [(0, 1396.91), (0.044, 1760), (0.104, 2093)]:
            _mode(out, offset, freq * pitch, 0.5, 0.105, 0.002)
            _mode(out, offset, freq * pitch * 2.72, 0.12, 0.047)
    elif kind in ("whoosh", "rustle"):
        for i in range(14):
            t = i * (0.016 if kind == "whoosh" else 0.024)
            swell = math.sin(math.pi * (i + 0.5) / 14)
            level = 0.7 * swell * (1 if kind == "whoosh" else rng.uniform(0.22, 1.0))
            _noise(
                out,
                rng,
                t,
                0.07,
                level,
                0.020,
                min(0.94, (0.19 + 0.31 * swell) * pitch),
            )
    elif kind == "pop":
        phase = 0.0
        for i in range(len(out)):
            t = i / RATE
            phase += math.tau * (160 + 580 * math.exp(-46 * t)) * pitch / RATE
            out[i] = 0.91 * math.sin(phase) * math.exp(-32 * t) * min(1.0, i / 70)
    elif kind == "purr":
        low = phase = 0.0
        for i in range(len(out)):
            t = i / RATE
            phase += math.tau * pitch * (26 + 2 * math.sin(5.2 * t)) / RATE
            low += 0.072 * (rng.uniform(-1.0, 1.0) - low)
            pulse = (0.5 + 0.5 * math.cos(phase)) ** 4
            env = math.sin(math.pi * i / len(out)) ** 0.75
            out[i] = env * pulse * (0.43 * math.sin(3 * phase) + 1.5 * low)
    elif kind == "meow":
        phase = 0.0
        for i in range(len(out)):
            u = i / len(out)
            hz = pitch * (380 + 250 * math.sin(math.pi * u) - 110 * u)
            phase += math.tau * hz / RATE
            env = math.sin(math.pi * u) ** 1.4
            out[i] = env * (
                0.54 * math.sin(phase)
                + 0.24 * math.sin(2 * phase)
                + (0.10 + 0.08 * u) * math.sin(3 * phase)
            )
    elif kind == "hum":
        # Short contact buzz before the transformer settles into its mains hum.
        phase = 0.0
        for i in range(len(out)):
            t = i / RATE
            phase += math.tau * 120 * pitch / RATE
            if t < 0.24:
                gate = 0.14 + 0.86 * max(
                    0.0, math.sin(t * 102 + 1.7 * math.sin(t * 36))
                )
            else:
                gate = 1.0
            env = min(1.0, i / 180) * min(1.0, (len(out) - i) / (RATE * 0.17))
            tone = (
                0.47 * math.sin(phase)
                + 0.29 * math.sin(2 * phase)
                + 0.11 * math.sin(5 * phase)
            )
            out[i] = env * gate * tone
        for at in (0.008, 0.079, 0.153, 0.235):
            _noise(out, rng, at, 0.027, 0.84, 0.004, 0.57)
    elif kind == "swim":
        phase = 0.0
        for i in range(len(out)):
            u = i / len(out)
            hz = pitch * 330 * 2 ** (1.45 * u + 0.025 * math.sin(math.tau * 6 * u))
            phase += math.tau * hz / RATE
            env = math.sin(math.pi * u) ** 1.8
            out[i] = env * (0.54 * math.sin(phase) + 0.15 * math.sin(phase * 2.002))
        for at, hz in ((0.53, 987.77), (0.62, 1244.51), (0.70, 1479.98)):
            _mode(out, at, hz * pitch, 0.32, 0.17, 0.004)
    elif kind == "drop":
        phase = 0.0
        for i in range(len(out)):
            t = i / RATE
            hz = pitch * (1690 - 1080 * math.exp(-34 * t))
            phase += math.tau * hz / RATE
            env = min(1.0, i / 65) * math.exp(-39 * t)
            out[i] = env * (0.71 * math.sin(phase) + 0.18 * math.sin(phase * 2.23))
        _noise(out, rng, 0, 0.025, 0.71, 0.003, 0.68)
        _mode(out, 0.015, 804 * pitch, 0.27, 0.068)
    return out


def _lay(left, right, clip, at, gain, pan):
    start = round(at * RATE)
    count = min(len(clip), len(left) - start)
    angle = (pan + 1) * math.pi / 4
    gain_left, gain_right = gain * math.cos(angle), gain * math.sin(angle)
    for j in range(max(0, count)):
        v = clip[j]
        left[start + j] += v * gain_left
        right[start + j] += v * gain_right


def _score(left, right, duration, rng):
    beat = 0.4255
    chords = [
        (45, 52, 57, 60, 64),
        (50, 57, 60, 65, 69),
        (43, 50, 59, 62, 65),
        (48, 55, 59, 62, 64),
    ]
    brush = _buffer(0.09)
    _noise(brush, rng, 0, 0.09, 0.78, 0.015, 0.50, 0.13)
    for bar in range(math.ceil(duration / (beat * 4))):
        time = bar * beat * 4
        root, fifth, *upper = chords[bar % len(chords)]
        for offset, midi, amp in [(0, root, 0.69), (2.08, fifth, 0.47)]:
            _lay(left, right, _pluck(midi - 12, True), time + beat * offset, amp, -0.09)
        for offset, notes, accent in [(1.10, upper, 0.28), (3.12, upper[:2], 0.18)]:
            for j, midi in enumerate(notes):
                _lay(
                    left,
                    right,
                    _pluck(midi),
                    time + beat * offset + 0.014 * j,
                    accent,
                    -0.38 + 0.21 * j,
                )
        if bar % 2 == 0:
            for offset, note in [(2.68, upper[2] + 12), (3.76, upper[0] + 12)]:
                _lay(left, right, _pluck(note), time + beat * offset, 0.23, 0.35)
        for offset in (1.04, 2.67, 3.05):
            _lay(left, right, brush, time + beat * offset, 0.17, 0.30)


@lru_cache(maxsize=64)
def _neon_note(midi, bass=False):
    hz = 440 * 2 ** ((midi - 69) / 12)
    clip = _buffer(0.94 if bass else 0.72)
    if bass:
        _mode(clip, 0.0, hz, 0.84, 0.24, 0.014)
        _mode(clip, 0.0, hz * 2, 0.36, 0.15, 0.009)
        _mode(clip, 0.003, hz * 3, 0.17, 0.103, 0.008)
    else:
        # Tine and detuned fundamental keep the attack rounded and the tail glassy.
        _mode(clip, 0.0, hz, 0.73, 0.155, 0.007)
        _mode(clip, 0.001, hz * 1.003, 0.34, 0.20, 0.017)
        _mode(clip, 0.0, hz * 2.006, 0.22, 0.066, 0.004)
        _mode(clip, 0.0, hz * 3.94, 0.20, 0.032, 0.002)
    return clip


def _neon_score(left, right, duration, rng):
    beat = 0.528
    # F#m9, Dmaj9, Aadd9, E6. The three-note reply travels across the wet street.
    harmony = [
        (42, [73, 76, 80, 68]),
        (38, [69, 73, 76, 66]),
        (45, [71, 73, 76, 68]),
        (40, [71, 76, 80, 73]),
    ]
    kick = _buffer(0.32)
    phase = 0.0
    for i in range(len(kick)):
        t = i / RATE
        phase += math.tau * (48 + 68 * math.exp(-t * 35)) / RATE
        kick[i] = math.sin(phase) * math.exp(-t * 16) * min(1.0, i / 70)
    snare = _buffer(0.16)
    _noise(snare, rng, 0, 0.16, 1.12, 0.029, 0.55, 0.065)
    _mode(snare, 0, 190, 0.21, 0.035)
    metal = _buffer(0.07)
    _noise(metal, rng, 0, 0.07, 0.84, 0.012, 0.87, 0.42)
    for bar in range(math.ceil(duration / (beat * 4))):
        start = bar * beat * 4
        root, notes = harmony[bar % len(harmony)]
        for off in (0.0, 2.5):
            _lay(left, right, kick, start + beat * off, 0.68, 0.0)
        for off in (1.0, 3.0):
            _lay(left, right, snare, start + beat * off, 0.36, -0.05)
        for j in range(8):
            _lay(
                left,
                right,
                metal,
                start + beat * (j * 0.5 + 0.027 * (j % 2)),
                0.19 if j % 2 else 0.10,
                0.27,
            )
        for off, note, level in [
            (0.0, root, 0.53),
            (1.72, root + 7, 0.34),
            (2.55, root, 0.48),
        ]:
            _lay(left, right, _neon_note(note, True), start + beat * off, level, -0.08)
        for off, j, level, pan in [
            (0.48, 0, 0.34, -0.24),
            (1.32, 1, 0.26, 0.17),
            (2.83, 2, 0.32, -0.18),
            (3.50, 3, 0.22, 0.17),
        ]:
            t = start + beat * off
            note = _neon_note(notes[j])
            _lay(left, right, note, t, level, pan)
            _lay(left, right, note, t + 0.75 * beat, level * 0.29, 0.72)
            _lay(left, right, note, t + 1.5 * beat, level * 0.13, -0.70)

    # Independent noise beds emulate a nearby awning and the diffuse rain beyond it.
    for channel in (left, right):
        fast = slow = 0.0
        for i in range(len(channel)):
            fast += 0.36 * (rng.uniform(-1, 1) - fast)
            slow += 0.013 * (fast - slow)
            channel[i] += 0.044 * (fast - slow)
    roof = _buffer(0.12)
    _noise(roof, rng, 0, 0.041, 0.71, 0.006, 0.6)
    _mode(roof, 0.002, 1230, 0.23, 0.025)
    at = 0.0
    while at < duration:
        at += rng.uniform(0.08, 0.37)
        _lay(left, right, roof, at, rng.uniform(0.045, 0.14), rng.uniform(-0.95, 0.95))


def synthesize(path, duration, events, music=True, neon=False):
    """Write a deterministic stereo 48 kHz PCM16 wave file and return its path.

    Each event sets at (seconds), kind, optional gain and pitch ratio. A stop
    event ducks just the score for length seconds (default 0.5). Enable neon
    for the night-time synth score with a rain bed.
    """
    if not math.isfinite(duration) or duration <= 0 or round(duration * RATE) < 1:
        raise ValueError("duration must contain at least one sample")
    events = sorted(events, key=lambda e: e["at"])
    for event in events:
        if event["kind"] not in KINDS:
            raise ValueError(f"Unknown sound kind: {event['kind']!r}")
        for key, default in (("at", 0), ("gain", 1), ("pitch", 1), ("length", 0.5)):
            v = event.get(key, default)
            if not math.isfinite(v) or v < 0 or (key == "pitch" and v == 0):
                raise ValueError(f"Invalid sound event {key}: {v!r}")

    left, right = _buffer(duration), _buffer(duration)
    rng = random.Random(1949)
    if music:
        if neon:
            _neon_score(left, right, duration, rng)
        else:
            _score(left, right, duration, rng)
        for event in events:
            if event["kind"] != "stop" or not event.get("length", 0.5):
                continue
            start = round(event["at"] * RATE)
            end = start + round(event.get("length", 0.5) * RATE)
            edge = round(0.012 * RATE)
            for i in range(max(0, start - edge), min(len(left), end + edge)):
                gain = max(start - i, 0, i - end) / edge
                left[i] *= gain
                right[i] *= gain

    for event in events:
        at, kind = event["at"], event["kind"]
        if kind == "stop" or at >= duration:
            continue
        pitch = event.get("pitch", 1.0) * rng.uniform(0.991, 1.009)
        clip = _foley(kind, pitch, rng)
        gain = event.get("gain", 1.0)
        pan = {"ding": -0.15, "tap": -0.15, "biscuit": 0.25}.get(kind, 0.04)
        _lay(left, right, clip, at, gain, pan)
        _lay(left, right, clip, at + 0.029, gain * 0.095, -pan + 0.17)
        _lay(left, right, clip, at + 0.047, gain * 0.048, -pan - 0.28)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        for start in range(0, len(left), 8192):
            pcm = array("h")
            for i in range(start, min(start + 8192, len(left))):
                envelope = min(1.0, i / 192.0, (len(left) - 1 - i) / 1200.0)
                for value in (left[i], right[i]):
                    pcm.append(round(22500 * math.tanh(0.95 * value) * envelope))
            if sys.byteorder == "big":
                pcm.byteswap()
            wav.writeframesraw(pcm.tobytes())
    return path
