"""Build the template pack "Camcorder vlog" (tqk2811-template-vlog-camcorder).

    py -I templates/tqk2811-template-vlog-camcorder/generate.py -o dist-templates --packages <packages root> [--folder]

A vertical 1080x1920, 15 second vlog in the style of a home camcorder: an opening collage of four
cropped cells on a starry black background, then six full-screen shots joined by tilt, shake and zoom
transitions, a blinking REC viewfinder over everything and a music bed. The user fills the slots with
their own media; nothing of the reference video is used. The format is described in
`docs/plans/spec-template-vi.md` of GpufxVideoEditor.

Every pack the project names is copied into `packages/` of the template, from the installed form found
under one of the `--packages` roots (`<root>/gpufx/<group>/<name>/`, `<root>/sticker/<id>/`,
`<root>/music/<id>/`; a debug build's `target/debug/packages` after `scripts/setup-debug-packages.ps1`
works). The REC sticker is built with `stickers/tqk2811-animated-stickers/generate.py` when no root has
it. The script writes `<output>/<id>.zip.gpufxpack` (sorted entries, fixed timestamps) and, with
`--folder`, the unpacked folder `<output>/<id>/` as well, which "Install from folder" accepts.
`preview.webp` is drawn here with Pillow: the opening collage with its numbered placeholders.
"""

import argparse
import json
import random
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SOURCE_DIR = Path(__file__).resolve().parent
ROOT = SOURCE_DIR.parent.parent
TEMPLATE_ID = "tqk2811-template-vlog-camcorder"
VERSION = "1.0.0"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)
WIDTH, HEIGHT, FPS = 1080, 1920, 30
TICKS = 90_000  # timeline ticks per second
DURATION = 15.0

REC_STICKER_PACK = "tqk2811-animated-stickers-camcorder-rec-9x16"
REC_STICKER = f"asset:sticker/{REC_STICKER_PACK}/images/camcorder-rec-9x16.webp"
MUSIC_PACK = "avs-music-kids_playful"
MUSIC = f"asset:music/{MUSIC_PACK}/audio/kids_playful.mp3"

# The six shots of the main track: (slot, start, end) in seconds, the cuts of the reference video.
SHOTS = [(1, 2.5, 4.2), (2, 4.2, 6.3), (3, 6.3, 8.5), (4, 8.5, 10.9), (5, 10.9, 13.2), (6, 13.2, 15.0)]
# The transition after each shot but the last, centred on the cut.
TRANSITIONS = [
    ("packages/gpufx/capcut/tilt-slide", 0.5, {}),
    ("packages/gpufx/gl-transitions/camera-shake", 0.4, {"strength": 0.6}),
    ("packages/gpufx/capcut/tilt-fill", 0.5, {}),
    ("packages/gpufx/ffmpeg/zoom-transition", 0.4, {"zoom": 3}),
    ("packages/gpufx/capcut/tilt-slide", 0.5, {}),
]
# Effects of each shot.
SHOT_EFFECTS = {
    1: [("packages/gpufx/avs-effect/zoom-in", {"amp": 0.12, "duration": 0.8})],
    4: [("packages/gpufx/ffmpeg/mirror", {"mode": 0})],
    5: [("packages/gpufx/avs-effect/shake", {"amp": 10, "rate": 24})],
    6: [("packages/gpufx/avs-effect/zoom-in", {"amp": 0.1, "duration": 1.8, "hold": True})],
}
# The opening collage, 0 to 2.5 s: (slot, appears at, x, y) of 3:4 cells 0.43 of the frame wide, in two
# staggered columns. Each cell shows the start of the media of a later shot, cut to its box: the slot box
# is the clip's place, and the editor cuts the media to it as the box moves.
COLLAGE_END = 2.5
CELL_WIDTH = 0.43
CELL_ASPECT = 0.75
COLLAGE = [(1, 0.0, 0.04, 0.04), (2, 0.2, 0.53, 0.16), (5, 0.4, 0.04, 0.45), (3, 0.6, 0.53, 0.60)]
# As in the reference, the cells slide together into the middle column, then spread out again with the
# two columns swapped: (gather starts, gathered, spread starts, spread), in seconds of the timeline.
SWAP_TIMES = (0.7, 1.0, 1.2, 1.5)
# Where each cell ends: the cell of the other column on the same row.
SWAP_TO = {1: 2, 2: 1, 5: 3, 3: 5}
# Starry background over everything below the REC frame: white glints plus a few pink ones.
SPARKLES = [
    ("packages/gpufx/tqk2811-effect/sparkles", {"density": 0.4, "size": 1.0, "rate": 1.5, "follow": 0.0, "color": "#fff6d8", "seed": 1}),
    ("packages/gpufx/tqk2811-effect/sparkles", {"density": 0.12, "size": 0.7, "rate": 1.0, "follow": 0.0, "color": "#ff7ad9", "seed": 7}),
]
LABELS = {
    "slot1": "Shot 1 (also opening cell)",
    "slot2": "Shot 2 (also opening cell)",
    "slot3": "Shot 3 (also opening cell)",
    "slot4": "Shot 4 (mirrored)",
    "slot5": "Shot 5 (also opening cell)",
    "slot6": "Shot 6 (ending)",
    "slot7": "Background music",
}
NAME = "Camcorder vlog"
DESCRIPTION = ("Vertical 15 second vlog with a blinking camcorder REC frame: an opening collage on a starry "
               "background, then six shots joined by tilt, shake and zoom transitions.")
TAGS = ["vlog", "camcorder", "rec", "collage", "sparkles", "vertical", "kids"]


def ticks(seconds):
    return round(seconds * TICKS)


def effect(package, params):
    return {"package": package, "params": dict(params)}


def slot(index, kind, aspect=None):
    value = {"index": index, "kind": kind, "label_key": f"slot{index}"}
    if aspect is not None:
        value["aspect"] = aspect
    return value


def media_clip(index, start, end, **extra):
    clip = {"source": "", "start": ticks(start), "source_in": 0, "duration": ticks(end - start), "effects": [],
            "muted": True}
    clip.update(extra)
    clip["slot"] = slot(index, "media", clip.pop("aspect", None))
    return clip


def cell_height():
    return CELL_WIDTH * WIDTH / (CELL_ASPECT * HEIGHT)


def swap_keyframes(index, appears, x, y):
    """X and Y keyframes, in clip time, of the cell of slot `index` resting at (x, y): it slides into the
    middle column, then out to the place of the cell of `SWAP_TO`."""
    _, _, end_x, end_y = next(cell for cell in COLLAGE if cell[0] == SWAP_TO[index])
    middle_x = (1.0 - CELL_WIDTH) / 2
    gather, gathered, spread, spread_end = SWAP_TIMES
    keys = {"x": [], "y": []}
    for at, kx, ky in [(gather, x, y), (gathered, middle_x, (y + end_y) / 2), (spread, middle_x, (y + end_y) / 2),
                       (spread_end, end_x, end_y)]:
        for name, value in (("x", kx), ("y", ky)):
            keys[name].append({"at": ticks(at - appears), "value": round(value, 6), "easing": "ease_in_out"})
    return keys


def build_project():
    main = {"clips": [], "transitions": []}
    for index, start, end in SHOTS:
        clip = media_clip(index, start, end)
        clip["effects"] = [effect(package, params) for package, params in SHOT_EFFECTS.get(index, [])]
        main["clips"].append(clip)
    for after, (package, seconds, params) in enumerate(TRANSITIONS):
        main["transitions"].append({"after_clip": after, "package": package, "duration": ticks(seconds), "params": params})

    tracks = [main]
    for index, appears, x, y in COLLAGE:
        clip = media_clip(index, appears, COLLAGE_END, aspect=CELL_ASPECT)
        clip["placement"] = {"x": x, "y": y, "width": CELL_WIDTH}
        clip["animation"] = {"in": {"preset": "zoom", "duration": ticks(0.4)}}
        clip["motion"] = {"keyframes": swap_keyframes(index, appears, x, y)}
        tracks.append({"clips": [clip], "transitions": []})

    adjustment = {"source": "adjustment:", "start": 0, "source_in": 0, "duration": ticks(DURATION),
                  "effects": [effect(package, params) for package, params in SPARKLES]}
    tracks.append({"clips": [adjustment], "transitions": []})
    rec = {"source": REC_STICKER, "start": 0, "source_in": 0, "duration": ticks(DURATION), "effects": []}
    tracks.append({"kind": "sticker", "clips": [rec], "transitions": []})
    music = {"source": MUSIC, "start": 0, "source_in": 0, "duration": ticks(DURATION), "effects": [],
             "gain_db": -8.0, "fade_in": ticks(0.3), "fade_out": ticks(1.0), "slot": slot(7, "audio")}
    tracks.append({"kind": "audio", "clips": [music], "transitions": []})

    return {
        "version": 1,
        "output": {"width": WIDTH, "height": HEIGHT, "frame_rate": {"num": FPS, "den": 1},
                   "audio": {"sample_rate": 48000, "channels": 2, "bitrate": 192000}},
        "tracks": tracks,
    }


def pack_keys(project):
    """The keys of the packs `project` names: `gpufx/<group>/<name>` of effects and transitions,
    `<kind>/<id>` of `asset:` sources."""
    keys = set()
    for track in project["tracks"]:
        for clip in track["clips"]:
            for item in clip.get("effects", []):
                keys.add(item["package"].removeprefix("packages/"))
            if clip["source"].startswith("asset:"):
                kind, pack_id = clip["source"].removeprefix("asset:").split("/")[:2]
                keys.add(f"{kind}/{pack_id}")
        for item in track.get("transitions", []):
            keys.add(item["package"].removeprefix("packages/"))
    return sorted(keys)


def build_rec_sticker(work):
    """Builds the REC sticker pack with its own script and unpacks it under `work`."""
    out = work / "stickers"
    script = ROOT / "stickers" / "tqk2811-animated-stickers" / "generate.py"
    subprocess.run([sys.executable, "-I", str(script), "-o", str(out)], check=True, stdout=subprocess.DEVNULL)
    folder = work / "sticker" / REC_STICKER_PACK
    with zipfile.ZipFile(out / "sticker-packs" / f"{REC_STICKER_PACK}.zip") as archive:
        archive.extractall(folder)
    return folder


def find_pack(key, roots, work):
    for root in roots:
        folder = root / key
        if (folder / "manifest.json").is_file():
            return folder
    if key == f"sticker/{REC_STICKER_PACK}":
        return build_rec_sticker(work)
    raise SystemExit(f"no --packages root holds {key}")


def check_project(project, folder):
    """The checks the editor makes that can be made here: slots well formed, every pack present,
    every `asset:` file inside its pack."""
    for track in project["tracks"]:
        for clip in track["clips"]:
            if "slot" in clip:
                kind = clip["slot"]["kind"]
                track_kind = track.get("kind", "video")
                assert (kind == "audio") == (track_kind == "audio"), clip
                assert 1 <= clip["slot"]["index"] <= 999
            source = clip["source"]
            if source.startswith("asset:"):
                kind, pack_id, *rest = source.removeprefix("asset:").split("/")
                assert (folder / "packages" / kind / pack_id / "/".join(rest)).is_file(), source
    for key in pack_keys(project):
        assert (folder / "packages" / key / "manifest.json").is_file(), key
    labels = {clip["slot"]["label_key"] for track in project["tracks"] for clip in track["clips"] if "slot" in clip}
    assert labels == set(LABELS), labels


def draw_preview(sticker_webp):
    """The opening collage at 1 s with numbered placeholders, 304x540."""
    scale = 540 / HEIGHT
    width, height = round(WIDTH * scale), 540
    picture = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    draw = ImageDraw.Draw(picture)
    rng = random.Random(7)
    for _ in range(140):
        x, y = rng.uniform(0, width), rng.uniform(0, height)
        r = rng.choice((0.6, 0.8, 1.0, 1.6))
        colour = rng.choice(((255, 246, 216), (255, 246, 216), (255, 122, 217), (120, 220, 255)))
        draw.ellipse((x - r, y - r, x + r, y + r), fill=colour + (255,))
    for _ in range(10):
        x, y = rng.uniform(0, width), rng.uniform(0, height)
        s = rng.uniform(4, 8)
        draw.polygon([(x, y - s), (x + s / 5, y - s / 5), (x + s, y), (x + s / 5, y + s / 5), (x, y + s),
                      (x - s / 5, y + s / 5), (x - s, y), (x - s / 5, y - s / 5)], fill=(255, 246, 216, 255))
    font = ImageFont.load_default(size=36) if hasattr(ImageFont, "load_default") else None
    for index, _, x, y in COLLAGE:
        box = (round(x * width), round(y * height), round((x + CELL_WIDTH) * width), round((y + cell_height()) * height))
        draw.rectangle(box, fill=(28, 28, 32, 255), outline=(200, 200, 210, 255), width=2)
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        draw.text((cx, cy), str(index), fill=(235, 235, 240, 255), font=font, anchor="mm")
    with Image.open(sticker_webp) as frame:
        frame.seek(0)
        overlay = frame.convert("RGBA").resize((width, height), Image.LANCZOS)
    picture.alpha_composite(overlay)
    out = tempfile.SpooledTemporaryFile()
    picture.save(out, "WEBP", lossless=True, method=6)
    out.seek(0)
    return out.read()


def manifest(requires):
    return {
        "format": 1,
        "type": "template",
        "id": TEMPLATE_ID,
        "name": NAME,
        "description": DESCRIPTION,
        "version": VERSION,
        "aspect": "9:16",
        "duration_ms": round(DURATION * 1000),
        "tags": TAGS,
        "requires": requires,
        "labels": LABELS,
    }


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def write_folder(folder, roots, work):
    project = build_project()
    keys = pack_keys(project)
    for key in keys:
        shutil.copytree(find_pack(key, roots, work), folder / "packages" / key)
    (folder / "manifest.json").write_text(json_text(manifest(keys)), encoding="utf-8", newline="\n")
    (folder / "project.json").write_text(json_text(project), encoding="utf-8", newline="\n")
    (folder / "i18n").mkdir()
    vi = json.loads((SOURCE_DIR / "i18n" / "vi.json").read_text(encoding="utf-8"))
    assert set(vi["items"]) == set(LABELS), "i18n/vi.json names every slot label"
    (folder / "i18n" / "vi.json").write_text(json_text(vi), encoding="utf-8", newline="\n")
    (folder / "LICENSE.txt").write_text((ROOT / "LICENSE").read_text(encoding="utf-8").replace("\r\n", "\n"),
                                        encoding="utf-8", newline="\n")
    sticker = folder / "packages" / "sticker" / REC_STICKER_PACK / "images" / "camcorder-rec-9x16.webp"
    (folder / "preview.webp").write_bytes(draw_preview(sticker))
    check_project(project, folder)
    return keys


def zip_folder(folder, target):
    files = sorted(path for path in folder.rglob("*") if path.is_file())
    temporary = target.with_name(target.name + ".tmp")
    with zipfile.ZipFile(temporary, "w") as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(folder).as_posix(), FIXED_TIME)
            info.create_system = 3
            info.external_attr = 0o644 << 16
            stored = path.suffix.lower() in (".zip", ".webp", ".mp3", ".png")
            info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    temporary.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-o", "--output", type=Path, required=True, help="output directory")
    parser.add_argument("--packages", type=Path, action="append", default=[],
                        help="a root of installed packs (<root>/gpufx/<group>/<name>, <root>/music/<id>...); repeatable")
    parser.add_argument("--folder", action="store_true", help="also keep the unpacked template folder")
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        folder = work / TEMPLATE_ID
        folder.mkdir()
        keys = write_folder(folder, args.packages, work / "built")
        target = args.output / f"{TEMPLATE_ID}.zip.gpufxpack"
        zip_folder(folder, target)
        if args.folder:
            kept = args.output / TEMPLATE_ID
            if kept.exists():
                shutil.rmtree(kept)
            shutil.copytree(folder, kept)
    print(f"{target.name}\t{len(keys)} packs\t{target.stat().st_size} bytes")
    for key in keys:
        print(f"  {key}")


if __name__ == "__main__":
    main()
