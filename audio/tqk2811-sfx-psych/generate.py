"""Synthesize the tqk2811 psychological-shock sounds (dark heartbeats, heavy breathing) and zip them.

    py -I audio/tqk2811-sfx-psych/generate.py -o dist-audio [--wav <folder to listen to the sounds>]

Every sound is computed by this script from sine waves, filtered noise and fixed random seeds (standard
library only); nothing is recorded or copied from another project, and the result is the same on every
run. The samples are mono, 44.1 kHz, peak -3 dBFS, 8 to 12 s long, and they loop with no seam: events and
filters wrap around the end of the buffer. They are encoded to FLAC with ffmpeg (must be on PATH, -bitexact).
Each sound becomes its own pack, `audio-packs/tqk2811-sfx-psych-<id>.zip` (see scripts/item_packs.py),
and `audio-packs.zip` is rebuilt from the whole folder.
"""

import argparse
import json
import math
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from item_packs import item_i18n_entries, item_manifest, remove_collection, type_folder, write_bundle  # noqa: E402
from pack_audio import LICENSE_TEXT, flac_duration  # noqa: E402

RATE = 44100
PEAK = 10 ** (-3 / 20)  # -3 dBFS
VERSION = "1.0.0"
COLLECTION_ID = "tqk2811-sfx-psych"
COLLECTION_NAME = "SFX: Psychological shock"
CATEGORY = "psych"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)

NOTICE_TEXT = """\
SFX: Psychological shock (tqk2811)

Copyright (c) 2026 tqk2811
https://github.com/tqk2811/GpufxVideoEditor-Assets

Original work: every sound is synthesized by audio/tqk2811-sfx-psych/generate.py from sine waves and
filtered noise. MIT License.
"""


def silence(seconds):
    return [0.0] * round(seconds * RATE)


def add_circular(buffer, start, samples):
    """Adds `samples` at `start` seconds; what runs past the end wraps to the beginning (seamless loop)."""
    n = len(buffer)
    offset = round(start * RATE)
    for i, value in enumerate(samples):
        buffer[(offset + i) % n] += value


def thump(freq_start, freq_end, decay, length, gain, rng):
    """One low drum-like pulse: a falling sine with a soft attack, a quiet 2nd harmonic for warmth and a
    little low noise for the body. The raised-cosine attack leaves no click."""
    count = round(length * RATE)
    attack = round(0.008 * RATE)
    out = []
    phase = 0.0
    noise_state = 0.0
    for i in range(count):
        t = i / RATE
        freq = freq_end + (freq_start - freq_end) * math.exp(-t / 0.05)
        phase += 2 * math.pi * freq / RATE
        env = math.exp(-t / decay)
        if i < attack:
            env *= 0.5 - 0.5 * math.cos(math.pi * i / attack)
        if i > count - round(0.02 * RATE):  # fade out the very end
            env *= max(0.0, (count - i) / (0.02 * RATE))
        noise_state += 0.04 * (rng.uniform(-1, 1) - noise_state)  # one-pole low-pass, ~280 Hz
        value = math.sin(phase) + 0.22 * math.sin(2 * phase) + 0.5 * noise_state * math.exp(-t / 0.03)
        out.append(gain * env * value)
    return out


def beat(buffer, start, strength, rng):
    """A lub-dub: the lub (about 62 -> 44 Hz) and, 0.27 s later and softer, the dub (about 52 -> 38 Hz)."""
    add_circular(buffer, start, thump(70, 44, 0.075, 0.5, strength, rng))
    add_circular(buffer, start + 0.27, thump(58, 38, 0.06, 0.4, 0.62 * strength, rng))


def normalize(buffer):
    peak = max(abs(v) for v in buffer)
    return [v * PEAK / peak for v in buffer]


def heartbeat_steady(bpm, seconds, seed):
    rng = random.Random(seed)
    buffer = silence(seconds)
    beats = round(seconds * bpm / 60)
    interval = seconds / beats
    for k in range(beats):
        beat(buffer, k * interval, 1.0, rng)
    return normalize(buffer)


def heartbeat_accelerating(seconds, seed):
    """From 60 bpm up to about 130 and back down to 60 over the loop. The beat intervals follow a raised
    cosine of the position and are scaled so that the last one ends exactly on the loop point."""
    rng = random.Random(seed)
    buffer = silence(seconds)

    def interval(position):  # position 0..1
        rate = 60 + 70 * math.sin(math.pi * position) ** 2  # bpm
        return 60 / rate

    times = []
    t = 0.0
    while t < seconds:
        times.append(t)
        t += interval(t / seconds)
    scale = seconds / t  # t is where the next beat would start
    times = [x * scale for x in times]
    for x in times:
        position = x / seconds
        beat(buffer, x, 0.85 + 0.15 * math.sin(math.pi * position), rng)
    return normalize(buffer), len(times)


def breath_cycle(buffer, start, inhale, exhale, gain, rng):
    """One slow breath: an inhale that swells, a short pause, a longer, darker exhale. Heavy, low breath
    noise: white noise through a band-pass-like pair of resonators near 220 Hz and 480 Hz plus a low-pass."""
    total = inhale + 0.25 + exhale
    count = round(total * RATE)
    lp1 = lp2 = 0.0
    res_a = [0.0, 0.0]
    res_b = [0.0, 0.0]

    def resonator(state, x, freq, radius):
        w = 2 * math.pi * freq / RATE
        y = x + 2 * radius * math.cos(w) * state[0] - radius * radius * state[1]
        state[1], state[0] = state[0], y
        return y * (1 - radius)

    out = []
    for i in range(count):
        t = i / RATE
        if t < inhale:
            p = t / inhale
            env = math.sin(0.5 * math.pi * p) ** 2 * (0.55 + 0.45 * p)
            if p > 0.8:  # taper the end of the inhale to silence, no step into the pause
                env *= math.cos(0.5 * math.pi * (p - 0.8) / 0.2) ** 2
            darkness = 0.4 + 0.2 * p
        elif t < inhale + 0.25:
            env = 0.0
            darkness = 0.4
        else:
            p = (t - inhale - 0.25) / exhale
            env = math.sin(math.pi * min(1.0, p * 1.15) * 0.5 + 0.0) ** 1.0 * (1 - p) ** 1.4 * 1.15
            env = max(env, 0.0) if p < 0.9 else env * max(0.0, (1 - p) / 0.1)
            darkness = 0.7
        x = rng.uniform(-1, 1)
        lp1 += 0.08 * (x - lp1)  # ~600 Hz low-pass
        lp2 += 0.03 * (lp1 - lp2)  # a second pole, ~210 Hz
        body = resonator(res_a, x, 210, 0.985) * 2.2 + resonator(res_b, x, 470, 0.97) * 1.2
        out.append(gain * env * (darkness * (body * 0.9) + (1 - darkness) * lp1 * 2.0 + lp2 * 2.5))
    # soft fades at both ends of the cycle so adjacent cycles meet without a click
    fade = round(0.02 * RATE)
    for i in range(fade):
        w = i / fade
        out[i] *= w
        out[-1 - i] *= w
    return out


def breath(seconds, cycles, seed):
    rng = random.Random(seed)
    buffer = silence(seconds)
    period = seconds / cycles
    inhale = period * 0.38
    exhale = period * 0.50
    for k in range(cycles):
        add_circular(buffer, k * period + 0.1, breath_cycle(buffer, 0, inhale, exhale, 1.0, rng))
    # remove DC and sub-sonic drift with a circular one-pole high-pass (two passes so it wraps seamlessly)
    state = 0.0
    prev = 0.0
    out = [0.0] * len(buffer)
    for _ in range(2):
        for i, x in enumerate(buffer):
            state = 0.9985 * (state + x - prev)
            prev = x
            out[i] = state
    return normalize(out)


def heartbeat_and_breath(seconds, seed):
    beats = heartbeat_steady(60, seconds, seed)
    air = breath(seconds, 2, seed + 1)
    mixed = [0.8 * a + 0.55 * b for a, b in zip(beats, air)]
    return normalize(mixed)


def build_sounds():
    """[(id, samples, tags, loop, item fields)] in a fixed order."""
    sounds = []
    steady = heartbeat_steady(60, 10.0, 1101)
    sounds.append(("heartbeat_dark_60", steady,
                   "Slow, deep heartbeat, steady 60 bpm, 10 s loop: dread, shock, a held breath"))
    accel, beats = heartbeat_accelerating(12.0, 1102)
    sounds.append(("heartbeat_dark_accelerating", accel,
                   f"Deep heartbeat that speeds up from 60 to about 130 bpm and slows down again ({beats} beats, 12 s loop): panic that fades"))
    sounds.append(("breath_heavy", breath(10.0, 2, 1103),
                   "Slow, heavy, low breathing: two long inhale-exhale cycles, 10 s loop: fear, exhaustion, tension"))
    sounds.append(("heartbeat_breath_dark", heartbeat_and_breath(10.0, 1104),
                   "Steady 60 bpm deep heartbeat under heavy breathing, 10 s loop: a shocked, frozen moment"))
    return sounds


TAGS = {
    "heartbeat_dark_60": ["heartbeat", "dark heartbeat", "shock", "suspense", "thriller"],
    "heartbeat_dark_accelerating": ["heartbeat", "accelerating heartbeat", "panic", "shock", "thriller"],
    "breath_heavy": ["breathing", "heavy breath", "fear", "tension", "thriller"],
    "heartbeat_breath_dark": ["heartbeat", "breathing", "shock", "freeze", "thriller"],
}
NAMES = {
    "heartbeat_dark_60": "Dark Heartbeat 60 bpm",
    "heartbeat_dark_accelerating": "Dark Heartbeat Accelerating",
    "breath_heavy": "Heavy Breathing",
    "heartbeat_breath_dark": "Dark Heartbeat and Breathing",
}


def write_wav(path, samples):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(b"".join(struct.pack("<h", max(-32768, min(32767, round(v * 32767)))) for v in samples))


def encode_flac(wav_path, flac_path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("error: ffmpeg is needed on PATH to encode FLAC")
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(wav_path), "-bitexact", "-map_metadata", "-1",
                    "-c:a", "flac", "-compression_level", "8", str(flac_path)], check=True)


def write_zip(target, manifest, flac_path, i18n):
    text_files = [
        ("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"),
        ("LICENSE.txt", LICENSE_TEXT),
        ("NOTICE.txt", NOTICE_TEXT),
    ] + sorted(i18n.items())
    temporary = target.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temporary, "w") as archive:
        def add(name, data, compress):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.create_system = 3
            info.external_attr = 0o644 << 16
            info.compress_type = compress
            archive.writestr(info, data, compresslevel=9 if compress == zipfile.ZIP_DEFLATED else None)

        for name, text in text_files:
            add(name, text.encode("utf-8"), zipfile.ZIP_DEFLATED)
        add(manifest["items"][0]["file"], flac_path.read_bytes(), zipfile.ZIP_STORED)
    temporary.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-o", "--output", type=Path, required=True, help="output directory")
    parser.add_argument("--wav", type=Path, help="also write the sounds as .wav and .flac here, to listen to them")
    args = parser.parse_args()

    sounds = build_sounds()
    items = []
    for sound_id, samples, description in sounds:
        items.append(({
            "id": sound_id,
            "file": f"audio/{sound_id}.flac",
            "name": NAMES[sound_id],
            "description": description,
            "duration": 0.0,
            "tags": TAGS[sound_id],
            "category": CATEGORY,
            "loop": True,
        }, samples))

    collection = {"format": 1, "type": "sfx", "id": COLLECTION_ID, "name": COLLECTION_NAME, "version": VERSION,
                  "license": {"spdx": "MIT", "files": ["LICENSE.txt", "NOTICE.txt"]},
                  "items": [item for item, _ in items]}
    folder = type_folder(args.output, "audio")
    folder.mkdir(parents=True, exist_ok=True)
    remove_collection(folder, COLLECTION_ID)
    ids = {item["id"] for item, _ in items}
    with tempfile.TemporaryDirectory() as temp:
        for item, samples in items:
            wav_path = Path(temp) / f"{item['id']}.wav"
            flac_path = Path(temp) / f"{item['id']}.flac"
            write_wav(wav_path, samples)
            encode_flac(wav_path, flac_path)
            item["duration"] = round(flac_duration(flac_path), 3)
            if args.wav:
                args.wav.mkdir(parents=True, exist_ok=True)
                shutil.copy(wav_path, args.wav / wav_path.name)
                shutil.copy(flac_path, args.wav / flac_path.name)
            manifest = item_manifest(collection, item)
            write_zip(folder / f"{manifest['id']}.zip", manifest, flac_path,
                      item_i18n_entries(SOURCE_DIR, item["id"], ids))
            print(f"{manifest['id']}\t{item['duration']} s")
    print(f"{COLLECTION_ID}\t{len(items)} pack(s)")
    write_bundle(args.output, "audio")


if __name__ == "__main__":
    main()
