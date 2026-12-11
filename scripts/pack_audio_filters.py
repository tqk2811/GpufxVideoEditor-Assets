#!/usr/bin/env python3
"""Build the audio filter packs: settings of the editor's audio filter of a clip (any sound, not only voices), no recorded sound.

    py -I scripts/pack_audio_filters.py            # -> dist/audio-filter-packs/<collection>-<item id>.zip
                                           #    and dist/audio-filter-packs.zip
    py -I scripts/pack_audio_filters.py -o out     # into out/
    py -I scripts/pack_audio_filters.py --check    # only validate the sources

Source: audio-filters/<collection>/pack.json (id, name, version, items: every item in order, each with id,
name, description, category, tags, an optional pitch in semitones and its chain of stages),
LICENSE.txt, NOTICE.txt and i18n/<code>.json. Every item is its own pack (see item_packs.py): each
zip has, at its root, manifest.json (format 1, type "audio-filter", items = [the item], collection
and collection_name = the pack.json id and name), LICENSE.txt, NOTICE.txt and i18n/<code>.json;
audio-filter-packs.zip bundles them all. It is reproducible byte for byte (sorted entries, fixed
timestamps). Standard library only.

Before writing, the manifest is checked with the rules of the editor's strict reader
(crates/d3d12-backend/src/audio_filter_pack.rs and engine::audio_filter::check_filter_chain): known
fields only, safe ids, pitch within -12..12, at most 16 stages, and each stage kind with its fields
and ranges.

A `wasm` stage runs a WebAssembly plugin (ABI v1, see plugins/audio/README.md):
{"kind": "wasm", "module": "<file>.wasm", "params": {"<id>": number}, "controls": [...]}.
`controls` lists every parameter the module declares, each {"id", "label", "min", "max", "default",
"step"?, "unit"?}, with the module's ids, ranges and defaults (the editor checks them against the
module's gpufx_param_info and refuses the pack on a mismatch); `params` may only set ids of
`controls`, within their ranges, and a control id is used by one wasm stage of an item only.
`label` is a key of `params` in the collection's i18n/<code>.json; i18n/en.json must have it (the
editor shows the id without one). Each item's pack keeps the `params` entries of its labels. The
module must exist in
audio-filters/<collection>/wasm/ (at most 8 MiB); the pack of an item holds the modules its chain
names, at wasm/<file>.wasm. Those files are build products, committed so the packs build without the
plugin tool chains; each plugin's README says how to build it again (see plugins/audio/).
"""

import argparse
import json
import math
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from item_packs import item_i18n_entries, item_manifest, remove_collection, type_folder, write_bundle  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "audio-filters"
SPDX = {
    "avs-filter-mind": "MIT",
    "avs-filter-fx": "MIT",
}
FIXED_TIME = (1980, 1, 1, 0, 0, 0)
KIND = "audio-filter"  # -> audio-filter-packs/ and audio-filter-packs.zip
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]+$")
MAX_STAGES = 16
MAX_PITCH = 12.0

# Every stage kind: its required fields, its optional fields, and the range of each (low, high).
HZ = (20.0, 20000.0)
Q = (0.1, 18.0)
EQ_GAIN = (-24.0, 24.0)
UNIT = (0.0, 1.0)
STAGES = {
    "low_pass": ({"hz": HZ}, {"q": Q}),
    "high_pass": ({"hz": HZ}, {"q": Q}),
    "band_pass": ({"hz": HZ}, {"q": Q}),
    "peaking": ({"hz": HZ, "gain_db": EQ_GAIN}, {"q": Q}),
    "low_shelf": ({"hz": HZ, "gain_db": EQ_GAIN}, {}),
    "high_shelf": ({"hz": HZ, "gain_db": EQ_GAIN}, {}),
    "reverb": ({"room_size": UNIT, "damping": UNIT, "wet": UNIT}, {"dry": UNIT, "pre_delay_ms": (0.0, 500.0), "width": UNIT}),
    "delay": ({"time_ms": (1.0, 2000.0), "feedback": (0.0, 0.95), "mix": UNIT}, {"tone_hz": (200.0, 20000.0)}),
    "chorus": ({"rate_hz": (0.05, 10.0), "depth_ms": (0.0, 20.0), "mix": UNIT}, {"delay_ms": (1.0, 50.0)}),
    "ring_mod": ({"hz": (1.0, 5000.0)}, {"mix": UNIT}),
    "drive": ({"amount": UNIT}, {}),
    "whisper": ({"amount": UNIT}, {}),
    "stereo": ({"width": (0.0, 2.0)}, {}),
    "gain": ({"db": (-48.0, 24.0)}, {}),
}
WASM_FOLDER = "wasm"
MAX_WASM_BYTES = 8 << 20
SAFE_MODULE = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._-]*\.wasm$")
SAFE_PARAM = re.compile(r"^[a-z0-9_]{1,32}$")
MAX_WASM_PARAMS = 64
ENGLISH = "en"


def fail(message):
    sys.exit(f"error: {message}")


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def check_fields(where, obj, required, optional=()):
    if not isinstance(obj, dict):
        fail(f"{where} is not an object")
    for name in required:
        if name not in obj:
            fail(f"{where} lacks '{name}'")
    for name in obj:
        if name not in required and name not in optional:
            fail(f"{where} has the unknown field '{name}'")


def check_control(where, control):
    check_fields(f"{where} control", control, ("id", "label", "min", "max", "default"), ("step", "unit"))
    cid = control["id"]
    if not isinstance(cid, str) or not SAFE_PARAM.match(cid):
        fail(f"{where}: control id {cid!r} must be [a-z0-9_], at most 32 bytes")
    if not isinstance(control["label"], str) or not control["label"].strip():
        fail(f"{where}: control {cid!r} needs a label key")
    low, high, default = control["min"], control["max"], control["default"]
    if not (finite(low) and finite(high) and finite(default) and low <= default <= high):
        fail(f"{where}: control {cid!r} needs finite min <= default <= max")
    if "step" in control and not (finite(control["step"]) and control["step"] > 0):
        fail(f"{where}: the step of control {cid!r} must be above 0")
    if "unit" in control and not (isinstance(control["unit"], str) and control["unit"].strip()):
        fail(f"{where}: the unit of control {cid!r} must be a non-empty string")


def check_wasm_stage(where, stage):
    check_fields(f"{where} (wasm)", stage, ("kind", "module"), ("params", "controls"))
    module = stage["module"]
    if not isinstance(module, str) or not SAFE_MODULE.match(module):
        fail(f"{where} (wasm): module must be a file name ending in .wasm, not {module!r}")
    controls = stage.get("controls", [])
    if not isinstance(controls, list) or len(controls) > MAX_WASM_PARAMS:
        fail(f"{where} (wasm): controls must be a list of at most {MAX_WASM_PARAMS} parameters")
    by_id = {}
    for control in controls:
        check_control(f"{where} (wasm)", control)
        if control["id"] in by_id:
            fail(f"{where} (wasm): control {control['id']!r} is listed twice")
        by_id[control["id"]] = control
    params = stage.get("params", {})
    if not isinstance(params, dict):
        fail(f"{where} (wasm): params must be an object")
    for name, value in params.items():
        if not SAFE_PARAM.match(name) or not finite(value):
            fail(f"{where} (wasm): param {name!r} must be a [a-z0-9_] id with a finite number")
        # The preset's values are a subset of the controls, within their ranges.
        if name not in by_id:
            fail(f"{where} (wasm): param {name!r} is not in controls")
        if not by_id[name]["min"] <= value <= by_id[name]["max"]:
            fail(f"{where} (wasm): param {name!r} must be in {by_id[name]['min']}..{by_id[name]['max']}, not {value!r}")


def wasm_controls(item):
    """Every control of the item's wasm stages, in order."""
    return [control for stage in item["chain"] if stage.get("kind") == "wasm" for control in stage.get("controls", [])]


def check_labels(folder, item):
    """Every control label of the item must be a key of `params` in i18n/en.json."""
    path = folder / "i18n" / f"{ENGLISH}.json"
    english = json.loads(path.read_text(encoding="utf-8")).get("params", {}) if path.is_file() else {}
    for control in wasm_controls(item):
        if not (english.get(control["label"]) or {}).get("label"):
            fail(f"item '{item['id']}': the label key {control['label']!r} of control {control['id']!r} is not in i18n/{ENGLISH}.json params")


def label_entries(folder, item, entries):
    """Adds to the i18n entries of an item's pack the `params` texts of its control labels."""
    keys = {control["label"] for control in wasm_controls(item)}
    if not keys:
        return entries
    directory = folder / "i18n"
    for path in sorted(directory.glob("*.json")) if directory.is_dir() else []:
        params = {key: value for key, value in (json.loads(path.read_text(encoding="utf-8")).get("params") or {}).items() if key in keys}
        if not params:
            continue
        name = f"i18n/{path.name}"
        data = json.loads(entries[name]) if name in entries else {}
        data["params"] = dict(sorted(params.items()))
        entries[name] = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    return entries


def wasm_modules(item):
    """The module file names an item's chain names, in order, once each."""
    names = []
    for stage in item["chain"]:
        if stage.get("kind") == "wasm" and stage["module"] not in names:
            names.append(stage["module"])
    return names


def check_wasm_file(folder, where, module):
    path = folder / WASM_FOLDER / module
    if not path.is_file():
        fail(f"{where}: the module {WASM_FOLDER}/{module} is missing")
    data = path.read_bytes()
    if data[:8] != b"\0asm\x01\0\0\0":
        fail(f"{where}: {WASM_FOLDER}/{module} is not a WebAssembly module (version 1)")
    if len(data) > MAX_WASM_BYTES:
        fail(f"{where}: {WASM_FOLDER}/{module} is larger than {MAX_WASM_BYTES >> 20} MiB")
    return data


def check_stage(where, stage):
    if isinstance(stage, dict) and stage.get("kind") == "wasm":
        check_wasm_stage(where, stage)
        return
    if not isinstance(stage, dict) or stage.get("kind") not in STAGES:
        fail(f"{where}: unknown stage kind {stage.get('kind') if isinstance(stage, dict) else stage!r}")
    required, optional = STAGES[stage["kind"]]
    check_fields(f"{where} ({stage['kind']})", stage, ("kind", *required), tuple(optional))
    for name, (low, high) in {**required, **optional}.items():
        if name in stage and not (finite(stage[name]) and low <= stage[name] <= high):
            fail(f"{where} ({stage['kind']}): {name} must be in {low}..{high}, not {stage[name]!r}")


def check_item(item):
    check_fields("an item", item, ("id", "name", "chain"), ("description", "category", "tags", "pitch"))
    where = f"item '{item['id']}'"
    if not isinstance(item["id"], str) or not SAFE_ID.match(item["id"]) or item["id"] in (".", ".."):
        fail(f"{where}: unsafe id")
    if not isinstance(item["name"], str) or not item["name"].strip():
        fail(f"{where}: empty name")
    for name in ("description", "category"):
        if name in item and not isinstance(item[name], str):
            fail(f"{where}: {name} must be a string")
    if "tags" in item and not (isinstance(item["tags"], list) and all(isinstance(t, str) and t.strip() for t in item["tags"])):
        fail(f"{where}: tags must be non-empty strings")
    if "pitch" in item and not (finite(item["pitch"]) and -MAX_PITCH <= item["pitch"] <= MAX_PITCH):
        fail(f"{where}: pitch must be in -12..12")
    chain = item["chain"]
    if not isinstance(chain, list) or len(chain) > MAX_STAGES:
        fail(f"{where}: chain must be a list of at most {MAX_STAGES} stages")
    for index, stage in enumerate(chain, 1):
        check_stage(f"{where} stage {index}", stage)
    seen = set()
    for control in wasm_controls(item):
        if control["id"] in seen:
            fail(f"{where}: control {control['id']!r} is declared by two wasm stages")
        seen.add(control["id"])


def check_manifest(manifest):
    check_fields("the manifest", manifest, ("format", "type", "id", "name", "version", "license", "items",
                                            "collection", "collection_name"), ("description", "category", "tags"))
    if manifest["format"] != 1 or manifest["type"] != KIND:
        fail(f"format must be 1 and type '{KIND}'")
    if not SAFE_ID.match(manifest["id"]):
        fail("unsafe pack id")
    for name in ("name", "version", "collection", "collection_name"):
        if not isinstance(manifest[name], str) or not manifest[name].strip():
            fail(f"empty {name}")
    check_fields("license", manifest["license"], ("spdx", "files"))
    if not manifest["license"]["spdx"].strip() or not manifest["license"]["files"]:
        fail("license.spdx and license.files must not be empty")
    items = manifest["items"]
    if len(items) != 1:
        fail("a pack holds exactly one item")
    if manifest["id"] != f"{manifest['collection']}-{items[0]['id']}":
        fail(f"pack id '{manifest['id']}' is not '<collection>-<item id>'")
    for item in items:
        check_item(item)


def read_collection(folder):
    """Read audio-filters/<collection>/pack.json; return the manifest of the whole collection."""
    where = f"{folder.name}/pack.json"
    source = json.loads((folder / "pack.json").read_text(encoding="utf-8"))
    check_fields(where, source, ("id", "name", "version", "items"))
    if source["id"] not in SPDX:
        fail(f"{folder.name}: no licence is known for the collection '{source['id']}'")
    if source["id"] != folder.name:
        fail(f"{where}: the id must be the folder name")
    items = source["items"]
    if not isinstance(items, list) or not items:
        fail(f"{where}: items must be a non-empty array")
    ids = [item.get("id") if isinstance(item, dict) else None for item in items]
    if len({str(i).lower() for i in ids}) != len(ids):
        fail(f"{where}: an item id is listed twice")
    return {
        "format": 1,
        "type": KIND,
        "id": source["id"],
        "name": source["name"],
        "version": source["version"],
        "license": {"spdx": SPDX[source["id"]], "files": ["LICENSE.txt", "NOTICE.txt"]},
        "items": items,
    }


def collection_folders():
    """Every folder of audio-filters/ with a pack.json, in name order."""
    return sorted(p.parent for p in SOURCE.glob("*/pack.json"))


def write_zip(target, folder, manifest, collection_ids):
    entries = {
        "manifest.json": json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        "LICENSE.txt": (folder / "LICENSE.txt").read_text(encoding="utf-8"),
        "NOTICE.txt": (folder / "NOTICE.txt").read_text(encoding="utf-8"),
    }
    entries.update(label_entries(folder, manifest["items"][0], item_i18n_entries(folder, manifest["items"][0]["id"], collection_ids)))
    for module in wasm_modules(manifest["items"][0]):
        entries[f"{WASM_FOLDER}/{module}"] = (folder / WASM_FOLDER / module).read_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temporary, "w") as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.create_system = 3
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            data = entries[name]
            if isinstance(data, str):
                data = data.replace("\r\n", "\n").encode("utf-8")
            archive.writestr(info, data, compresslevel=9)
    temporary.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "dist", help="output directory")
    parser.add_argument("--check", action="store_true", help="only validate the source")
    args = parser.parse_args()
    folders = collection_folders()
    if not folders:
        fail(f"no pack.json below {SOURCE}")
    ids = set()
    output = type_folder(args.output, KIND)
    for folder in folders:
        for name in ("LICENSE.txt", "NOTICE.txt"):
            if not (folder / name).is_file():
                fail(f"{folder.name}: missing {name}")
        collection = read_collection(folder)
        item_ids = {item["id"] for item in collection["items"]}
        packs = [item_manifest(collection, item) for item in collection["items"]]
        for manifest in packs:
            check_manifest(manifest)
            if manifest["id"].lower() in ids:
                fail(f"the pack id '{manifest['id']}' is used twice")
            ids.add(manifest["id"].lower())
            for module in wasm_modules(manifest["items"][0]):
                check_wasm_file(folder, f"pack '{manifest['id']}'", module)
            check_labels(folder, manifest["items"][0])
        if args.check:
            # The translations are checked against the items too.
            for item_id in item_ids:
                item_i18n_entries(folder, item_id, item_ids)
            print(f"{collection['id']}: {len(packs)} packs ok")
            continue
        output.mkdir(parents=True, exist_ok=True)
        remove_collection(output, collection["id"])
        for manifest in packs:
            write_zip(output / f"{manifest['id']}.zip", folder, manifest, item_ids)
        print(f"{collection['id']}: wrote {len(packs)} packs into {output}")
    if not args.check:
        write_bundle(args.output, KIND)


if __name__ == "__main__":
    main()
