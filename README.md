# GpufxVideoEditor-Assets

Shader packages for [GpufxVideoEditor](https://github.com/tqk2811/GpufxVideoEditor), in the
[gpufx package format](https://github.com/tqk2811/FFmpegGpuFilter/blob/master/docs/EFFECT_FORMAT.md).

Based on AI Video Studio by Nguyễn Tất Kiểm
(<https://github.com/nguyentatkiem/ai-video-studio>). The masks, looks, transitions and the shake effect
are rewritten in WGSL from its formulas. `punch`, `zoom-in`, `whip`, `blur-in` and `push` read the `clip_time` and `clip_duration` parameters, which the editor fills in; a tool that does not leaves them at 0. No code, image or preview of the original project is copied.

## Packages

| Folder | Packages |
|--------|----------|
| `packages/gpufx/avs-mask/` | `mask-circle`, `mask-rounded`, `mask-rect`, `mask-heart`, `mask-star`, `mask-diamond`, `mask-blob` |
| `packages/gpufx/avs-look/` | `look-warm`, `look-cool`, `look-vivid`, `look-bw`, `look-film`, `look-fade`, `look-night`, `look-pop` |
| `packages/gpufx/avs-transition/` | `chromatic-aberration-wipe`, `curtain-reveal`, `directional-wipe`, `grid-pixelate-wipe`, `halftone-dissolve`, `iris-reveal`, `whip-pan-cut`, `zoom-through-transition` |
| `packages/gpufx/avs-effect/` | `shake`, `punch`, `zoom-in`, `whip`, `blur-in`, `push` |
| `packages/gpufx/tqk2811-effect/` | `circle-grow`, `linear-wipe`, `glow`, `old-film`, `vhs`, `crt-scanline`, `halftone`, `posterize`, `cartoon`, `oil-paint`, `sketch`, `emboss`, `light-leak`, `lens-flare`, `god-rays`, `snow`, `rain`, `hearts`, `bubbles`, `confetti`, `letterbox`, `fill-blur`, `teal-orange`, `bleach-bypass`, `cross-process`, `infrared`, `thermal`, `night-vision`, `film-grain`, `dust-scratches`, `glitch-blocks`, `pixel-sort`, `kaleidoscope`, `fisheye-lens`, `tilt-shift`, `bokeh-blur`, `fog`, `rounded-corners`, `fireflies`, `sparkles`, `fireworks`, `smoke`, `pip-frame`, `risograph`, `manga-screentone`, `ps1-retro`, `boiling-lines`, `psychedelic-melt`, `film-negative`, `tile-column-flip`, `melt-swirl` |

The `tqk2811-effect` packages are original work under the MIT licence of this repository, not derived from AI Video Studio. Each has a `README.md` with its parameters. Effects that move (grain, particles, light leaks) follow the timeline clock (`globals.time_int` and `time_frac`) and keep no state between frames, so seeking gives the same picture again; particles come from an integer hash of their grid cell and layer. `circle-grow` and `linear-wipe` are hidden: they are building blocks of clip animations.

Masks keep alpha: the area outside the shape is transparent, so they work on a clip placed over another
one. The `bg` parameter fills it with a color instead.

## Build

```sh
py scripts/pack.py                  # every package -> dist/<slug>.zip
py scripts/pack.py -o out look-warm # chosen packages into out/
py scripts/pack.py --notices        # rewrite THIRD_PARTY_NOTICES.md
```

`scripts/pack.py` uses only the Python standard library. Each zip has `manifest.json` at its root and is
reproducible byte for byte (sorted entries, fixed timestamps). Zips are build output and are not committed.

## gpufx wrapper sources

The editor installs every gpufx effect package through a wrapper pack, a zip named
`<name>.zip.gpufxpack` (the editor decides by its content, never by the extension). `gpufx/<group>/<name>/` holds the
wrapper source: `manifest.json` (`format` 1, `type` `gpufx`, the `id` and `version` of the inner
package, `package` naming the inner zip, English search `tags`) and `i18n/<code>.json`, the translations
of the package. The inner package zip (as built by `gpufx pack`) is not committed; the wrapper zip
carries it unchanged next to the manifest. Groups mirror the inner package folders (`ffmpeg`,
`gl-transitions`, `gpl3/openshot`, `avs-look`, `capcut`, ...).

```sh
py scripts/migrate_gpufx_wrappers.py --ffmpeg-gpu-filter <FFmpegGpuFilter>/packages/gpufx --assets packages/gpufx --capcut <capcut repo>/src   # regenerate the sources
py scripts/pack.py --wrappers <inner zips root> [-o out] [names]   # <root>/<group>/<name>.zip -> out/gpufx/<group>/<name>.zip.gpufxpack
```

The build fails when an inner zip is missing or its manifest `id` differs from the wrapper `id`.

## One item per pack

Every content pack (sound, music track, sticker, clip animation, text or subtitle style, audio filter) holds exactly
one item. The sources stay grouped in collections (an AI Video Studio category, a `pack.json`, a sticker
script), and the scripts split them with `scripts/item_packs.py`:

| Field | Value |
|-------|-------|
| `id` | `<collection id>-<item id>`, for example `avs-sfx-ui-blip_2` |
| `items` | the one item, its id unchanged |
| `collection` | the collection id, for example `avs-sfx-ui` |
| `collection_name` | the collection's display name, for example `SFX: Ui` |
| `name`, `description`, `tags`, `category` | from the item |

`i18n/<language>.json` of a pack has the item's translated `name`, `description`, `tags` and
`category`, `collection_name` (the collection's translated name) and `items` with that one item. Every
pack carries the `LICENSE.txt`, `NOTICE.txt` and `license` block of its collection.

The pack zips of a type are written to `<output>/<type>-packs/`, and `<output>/<type>-packs.zip` is a
plain zip (stored) holding every zip of that folder, for a single download: `audio-packs.zip`,
`sticker-packs.zip`, `clip-animation-packs.zip`, `text-style-packs.zip` and `audio-filter-packs.zip`. Unpack it, then install each
inner zip. A script removes the zips of its own collections from the folder before writing them again,
and rebuilds the bundle from the whole folder, so the five sticker scripts fill one `sticker-packs.zip`
when they share an output folder.

| Bundle | Packs |
|--------|-------|
| `audio-packs.zip` | 343: 309 sounds in 15 categories, 30 music tracks, 4 own psychological-shock sounds |
| `sticker-packs.zip` | 317: Fluent Emoji 107, Noto 120, tqk2811 20, animated Noto 46, animated tqk2811 26 |
| `clip-animation-packs.zip` | 64: `avs-clip-animation` 7, `tqk2811-clip-animation` 57 |
| `text-style-packs.zip` | 85: text styles 32, subtitle styles 53 |
| `audio-filter-packs.zip` | 23: `avs-filter-mind` 8, `avs-filter-fx` 15 |

## Audio packs

Sound effects and music from AI Video Studio are shipped as release zips, but the audio is not in this
repository. `scripts/pack_audio.py` builds them from a checkout of that project:

```sh
py scripts/pack_audio.py --source <ai-video-studio>/assets -o dist-audio
```

The collections are `avs-sfx-<category>` for every category of `sfx/catalog.json` and `avs-music`; each
of their 339 audio files becomes its own pack in `audio-packs/`, and `audio-packs.zip` holds them all
(see [One item per pack](#one-item-per-pack)). Each pack zip has `manifest.json` (format 1), `LICENSE.txt`, `NOTICE.txt` and `audio/<file>`;
audio is stored without recompression and the zips are reproducible byte for byte. Names, tags and loop
come from the catalogs; FLAC durations are read from the file header, MP3 durations from the catalog.
The licence and attribution of these packs are the MIT licence of AI Video Studio, listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

`tqk2811-sfx-psych` (4 sounds for psychological-shock scenes: `heartbeat_dark_60`, `heartbeat_dark_accelerating`,
`breath_heavy`, `heartbeat_breath_dark`, each 10 to 12 s, a seamless loop, peak -3 dBFS) is the exception: it is
original work, synthesized by `audio/tqk2811-sfx-psych/generate.py` (standard library plus ffmpeg on PATH for FLAC),
so it needs no AI Video Studio checkout, and it adds its zips to the same `audio-packs/` folder and `audio-packs.zip`:

```sh
py -I audio/tqk2811-sfx-psych/generate.py -o dist-audio [--wav <folder to listen to the sounds>]
```

## Sticker packs

| Collection | Stickers | Licence | Script |
|-----|----------|---------|--------|
| `avs-stickers` | 107 Fluent Emoji (3D) | MIT (Microsoft) | `scripts/pack_stickers.py` |
| `noto-stickers` | 120 Noto Emoji: 59 emotions, 29 arrows, 32 marks | Apache-2.0 (Google) | `stickers/noto-stickers/generate.py` |
| `tqk2811-stickers` | 20 drawn here: 12 labels (Subscribe, Like, Share, Follow, Live, New, Sale...) and 8 frames and bubbles | MIT (original work) | `stickers/tqk2811-stickers/generate.py` |
| `noto-animated-stickers` | 46 Animated Noto Emoji (animated WebP, 512x512): 20 emotions, 7 hands, 19 marks | CC BY 4.0 (Google) | `stickers/noto-animated-stickers/generate.py` |
| `tqk2811-animated-stickers` | 26 animated stickers drawn here (animated WebP, 512x512; two full-screen camcorder frames 1080x1920 and 1920x1080): labels, marks, arrows, highlights, bubbles and frames | MIT (original work) | `stickers/tqk2811-animated-stickers/generate.py` |

Each sticker is its own pack, `sticker-packs/<collection>-<id>.zip`, and `sticker-packs.zip` holds the
packs of every script run into the same output folder (see [One item per pack](#one-item-per-pack)). All
are format 1, type `sticker`, with items `id`, `file`, `name`, `tags` and `category`, and are
reproducible byte for byte. The LICENSE.txt and NOTICE.txt of the Noto, animated Noto and both drawn packs are kept in
`stickers/<collection>/`. The two animated packs hold animated WebP files, which the editor loops over the
length of the clip; the others are PNG images.

### Fluent Emoji

107 emoji as 3D PNG images, from [Fluent Emoji](https://github.com/microsoft/fluentui-emoji) by Microsoft
(MIT). The images are not in this repository. `scripts/pack_stickers.py` builds the zip from a checkout of
that project, which must be at the commit pinned in the script (`FLUENT_COMMIT`):

```sh
py -I scripts/pack_stickers.py --source <fluentui-emoji> -o dist-stickers
```

It writes one pack per emoji, `sticker-packs/avs-stickers-<id>.zip`, with `manifest.json` (format 1, type `sticker`; items have `id`, `file`, `name`,
`tags`, `category`), `LICENSE.txt` (the Microsoft licence), `NOTICE.txt` and `images/<id>.png`. Names, tags
and categories come from the `metadata.json` of each emoji, and the zip is reproducible byte for byte. The
list of 107 emoji follows the sticker panel of AI Video Studio. Only the files in the checkout are used:
a sparse checkout of the `LICENSE` and of the 107 `assets/<Name>/` folders is enough.

### Noto Emoji

120 emoji from [Noto Emoji](https://github.com/googlefonts/noto-emoji) by Google, the 512x512 PNG files
of `2D/png/512/`, under the Apache License 2.0 (the fonts of that repository are OFL and are not used).
The images are not in this repository; the script reads a checkout at the commit pinned in
`NOTO_COMMIT` (a sparse checkout of `2D/svg/LICENSE` and `2D/png/512/` is enough):

```sh
py -I stickers/noto-stickers/generate.py --source <noto-emoji> -o dist-stickers
```

Names, ids and tags come from the Unicode name of each emoji; the categories are `Emotions`, `Arrows`
and `Marks`.

### Animated Noto Emoji

46 emoji from [Animated Noto Emoji](https://googlefonts.github.io/noto-emoji-animation/) by Google, under
CC BY 4.0 (the FAQ of that page: "Animated Noto Emoji is licensed under CC BY 4.0"). The images are the
unmodified 512x512 animated WebP files of `https://fonts.gstatic.com/s/e/notoemoji/latest/<code>/512.webp`
(about 370 KB each, 17 MB for the zip). That URL is not versioned, so the script pins every original by
its SHA-256 and stops on a mismatch. Standard library only; the zip is reproducible byte for byte.

```sh
py -I stickers/noto-animated-stickers/generate.py --source <folder> --download   # once, fetches the originals
py -I stickers/noto-animated-stickers/generate.py --source <folder> -o dist-stickers
```

### Labels and frames

20 stickers drawn by `stickers/tqk2811-stickers/generate.py` with Pillow (`py -m pip install pillow`): labels
(`subscribe`, `subscribed`, `like`, `share`, `comment`, `follow`, `live`, `hot`, `click-here`,
`link-in-bio`, `new`, `sale`) and frames whose middle is transparent (`frame-rounded`, `frame-dashed`,
`frame-corners`, `frame-circle`, `frame-polaroid`, `frame-film`, `speech-bubble`, `thought-bubble`). The
words use Aileron Regular, the CC0 font built into Pillow. The zip is the same byte for byte with the
same Pillow version.

```sh
py -I stickers/tqk2811-stickers/generate.py -o dist-stickers [--images <folder to look at the PNG files>]
```

### Animated labels and marks

26 animated stickers drawn by `stickers/tqk2811-animated-stickers/generate.py` with Pillow, 512x512 with a
transparent background, 20 frames a second, each loop 1 to 3 seconds long and seamless (the last frame
leads back to the first): `subscribe-click` (the button pulses, a cursor clicks it and it turns into
Subscribed), `bell-ring`, `heart-beat`, `like-pop`, `arrow-right`, `arrow-left`, `arrow-up`,
`arrow-down`, `finger-point`, `circle-draw` and `underline-draw` (drawn stroke by stroke),
`sparkle-stars`, `firework`, `question-bounce`, `exclamation-bounce`, `bubble-wow`, `bubble-omg`,
`countdown-3-2-1`, `loading-spinner`, `live-blink`, `new-shake`, `hot-shake`, `sale-shake`,
`click-here`, and the full-screen `camcorder-rec-9x16` and `camcorder-rec-16x9` (1080x1920 and 1920x1080, a blinking red REC dot, 2 frames of half a second). The frames are stored as lossy animated WebP (quality 70, alpha 70, loop forever): 60 to
290 KB a sticker, about 4 MB for the zip. The words use Aileron Regular, the CC0 font built into Pillow.
The zip is the same byte for byte with the same Pillow and libwebp.

```sh
py -I stickers/tqk2811-animated-stickers/generate.py -o dist-stickers [--images <folder to look at the WebP files>]
```

## Clip animation packs

Keyframe data for the editor's `clip-animation` packs. Each pack has its source in `animations/<pack>/`:
`pack.json` (id, name, version and `items`, the item ids in order), one `items/<id>.json` per item,
`LICENSE.txt` and `NOTICE.txt`. The id of an item is its file name; a listed id without a file, a file
that is not listed and a duplicate id are errors. `scripts/pack_animations.py` checks every pack with the
rules of the editor's reader (including the ease forms `power`, `elastic`, `bounce`, `steps` and `wave`
with their parameter ranges) and builds the zips:

```sh
py -I scripts/pack_animations.py           # -> dist/clip-animation-packs/<pack id>-<item id>.zip, dist/clip-animation-packs.zip
py -I scripts/pack_animations.py --check   # validate only
```

Each item is its own pack. Its zip has `manifest.json` (format 1, type `clip-animation`, `items` = the
item id, `collection` and `collection_name`), `items/<id>.json`, `LICENSE.txt`, `NOTICE.txt` and
`i18n/<language>.json`, and is reproducible byte for byte. An item may carry a `description` in the
source; it goes into the manifest and is left out of `items/<id>.json`.

| Collection | Items | Licence |
|-----|-------|---------|
| `avs-clip-animation` | 7, from AI Video Studio (below) | MIT (AI Video Studio) |
| `tqk2811-clip-animation` | 57 | MIT (original work) |

`tqk2811-clip-animation` is original work. In: `v_drop_circle` (runs the hidden `circle-grow` effect),
`bounce_in`, `elastic_in`, `flip_in_x`, `flip_in_y`, `rotate_in`, `spin_pop`, `swing_in`, `shrink_in`,
`rise_in`; for text only, `typewriter`, `char_rise` (letter by letter) and `word_pop` (word by word).
Out: `bounce_out`, `flip_out_x`, `rotate_out`, `blow_up_out`, `sink_out` and, for text, `char_fall_out`.
Loop: `pulse`, `heartbeat`, `swing`, `float`, `jitter` and, for text, `wave`. The flips squeeze the width
or height towards 0, since a curve has no 3D turn. The text-only items use the `per_unit` part of an item.

The second batch adds, in: `slide_in_left_overshoot`, `slide_in_right_overshoot`, `slide_in_top_overshoot`,
`slide_in_bottom_overshoot`, `zoom_blur_in`, `wipe_reveal_in` and `wipe_reveal_down_in` (run the hidden
`linear-wipe` effect), `drop_bounce_in`, `roll_in`, `fade_scale_in`; for text, `char_scale_pop`,
`word_slide_up`, `letter_spin`, `char_center_unfold` and `char_random_fade`. Out: `slide_out_left_anticipate`,
`slide_out_right_anticipate`, `slide_out_up_anticipate`, `slide_out_down_anticipate`, `zoom_blur_out`,
`wipe_out` (`linear-wipe` played backwards), `roll_out`, `fade_scale_out` and, for text, `word_zoom_out`.
Loop: `tada`, `wobble`, `rubber_band`, `shake_x`, `shake_y`, `breathe`, `orbit` and, for text, `char_bounce`.
A `per_unit` curve cannot blur or recolour a unit, so there is no letter-by-letter blur or colour wave.

`avs-clip-animation` holds the text animations of AI Video Studio (`engine/vertical.js`), written again
as keyframe data. Its items: `pop`, `fade`, `slide_l`, `slide_r`, `drop`, `blur_zoom` (in) and
`fade_out` (out, the exit all text lines share). Durations, easings, distances and blur amounts are the
original ones; pixels of the 720x1280 canvas are turned into parts of the frame width (`dx`) and height
(`dy`, `blur`). The skew of the slides is left out, because a curve has no skew. `fly`, `tumble` and
`type` are left out too: they move each character or depend on per-line positions.

## Text and subtitle style packs

The `avs-*` packs hold the text looks and caption styles of AI Video Studio, written again as style data for the editor's
`text-style` and `subtitle-style` packs: colours, sizes, outlines, shadows, glows, boxes, weights,
positions and how the spoken word is marked. Only measured values are kept; no code or font is copied.
Each pack has its source in `text-styles/<pack>/`: `pack.json` (type, id, name, version, items),
`LICENSE.txt` and `NOTICE.txt`. `scripts/pack_text_styles.py` checks every source with the rules of the
editor's strict reader and builds the zips:

```sh
py -I scripts/pack_text_styles.py           # -> dist/text-style-packs/<pack>-<item id>.zip, dist/text-style-packs.zip
py -I scripts/pack_text_styles.py --check   # validate only
```

| Collection | Type | Styles | Licence |
|-----|------|--------|---------|
| `avs-text-style` | `text-style` | 12 text presets of `studio/library.js` | MIT (AI Video Studio) |
| `avs-subtitle-style` | `subtitle-style` | 22: the basic, `tiktok` and `slate` captions and the caption style of each pack | MIT (AI Video Studio) |
| `avs-subtitle-style-ghost` | `subtitle-style` | 16 of the print, broadcast, explain and montage packs | MIT (AI Video Studio, ghost-editor, lemo-opuscar) |
| `avs-subtitle-style-hf` | `subtitle-style` | 10 of the `hf_*` styles | MIT (AI Video Studio) and Apache-2.0 (HyperFrames) |
| `tqk2811-text-style` | `text-style` | 20: `neon-pink`, `neon-cyan`, `double-outline`, `gradient-sunset`, `gradient-ocean`, `sticker`, `retro-3d`, `comic`, `fire`, `chrome`, `glitch-rgb`, `long-shadow`, `outline-only`, `pastel-bubble`, `gold-luxury`, `ice`, `toxic-green-glow`, `newspaper`, `handwritten-marker`, `vaporwave` (fonts are only hints for fonts of the system; none is embedded) | MIT (original work) |
| `tqk2811-subtitle-style` | `subtitle-style` | 5 karaoke captions: `karaoke-fill`, `karaoke-neon`, `karaoke-box`, and `karaoke-pop` and `karaoke-neon-pop`, which grow the spoken word | MIT (original work) |

Each style is its own pack; text and subtitle styles share `text-style-packs.zip`. Each zip has
`manifest.json`, `LICENSE.txt`, `NOTICE.txt` and `i18n/<language>.json`, and is reproducible byte for
byte. A pack whose style uses layers (`fill` with a gradient, several `outlines`, `shadows`, `inner_shadows`, `bloom`)
is written as format 2, the others as format 1; no style uses a picture, so no texture or cover is shipped. Pixels are turned into parts: a size is a part of the frame height, outline widths, shadow offsets
and blurs, box padding and radius and glow radius are parts of the font size, and the layout (`anchor_y`,
`max_width`) is a part of the frame. The text presets use the 720x1280 canvas; the captions use the
canvas they are drawn on by default, 1280x720, or 720x1280 for the vertical-only packs. Where CSS stacks
several shadows, the hard drop shadow is kept and a stack of blurred shadows becomes the glow. Animations
refer to items of the clip animation packs (`avs-clip-animation/<item>`, `tqk2811-clip-animation/<item>`). The `karaoke` part (active,
spoken, upcoming and emphasised words) is filled in, though the editor does not draw it yet. Fonts are
only hints; the editor picks the first one installed. Styles that need shaders, particles, textures,
blending or per-character motion are left out; [docs/Backlog-vi.md](docs/Backlog-vi.md) lists them.

## Audio filter packs

Settings of the editor's audio filter of a clip, for any sound (`"type": "audio-filter"`), no recorded sound: each item is a pitch
shift in semitones and a chain of processing stages the editor runs on the sound of a clip. The sources are
`audio-filters/<collection>/pack.json` (id, name, version and `items`, each with `id`, `name`, `description`,
`category`, `tags`, an optional `pitch` and `chain`), `LICENSE.txt`, `NOTICE.txt` and `i18n/vi.json`.
`scripts/pack_audio_filters.py` checks them with the rules of the editor's reader
(`crates/d3d12-backend/src/audio_filter_pack.rs`) and writes one pack per item:

```sh
py -I scripts/pack_audio_filters.py --check      # only validate
py -I scripts/pack_audio_filters.py -o dist      # -> dist/audio-filter-packs/<collection>-<item>.zip, dist/audio-filter-packs.zip
```

A stage is an object with a `kind`: `low_pass`, `high_pass`, `band_pass` (`hz` 20-20000, `q` 0.1-18),
`peaking` (`hz`, `q`, `gain_db` -24..24), `low_shelf` and `high_shelf` (`hz`, `gain_db`), `reverb`
(`room_size`, `damping`, `wet`, `dry`, `width` 0-1, `pre_delay_ms` 0-500), `delay` (`time_ms` 1-2000,
`feedback` 0-0.95, `mix`, optional `tone_hz`), `chorus` (`rate_hz` 0.05-10, `depth_ms` 0-20, `delay_ms` 1-50,
`mix`), `ring_mod` (`hz` 1-5000, `mix`), `drive` (`amount`; it raises the level, so a `gain` follows it),
`whisper` (`amount`), `stereo` (`width` 0-2, 0 is mono) and `gain` (`db` -48..24); at most 16 stages, `pitch`
-12..12. The levels were balanced on a voiced test sound to within about 3 dB of the dry voice, quieter on
purpose for the whispers.

A `wasm` stage (`{"kind": "wasm", "module": "shell-shock.wasm", "params": {...}}`) runs a WebAssembly
plugin from the collection's `wasm/` folder, which goes into the pack as `wasm/<module>`; `params` override
the plugin's defaults. The modules are build products committed with the sources: the plugins, their
build commands, templates for AssemblyScript, Rust, C, Zig and TinyGo, the ABI and a Node test harness
are in [plugins/audio](plugins/audio/README.md). `shell-shock.wasm` is rebuilt with
`npm ci && npm run build` in `plugins/audio/shell-shock` (pinned AssemblyScript, byte for byte the same).

| Collection | Items | Licence |
|------------|-------|---------|
| `avs-filter-mind` | Inner Voice, Whispered Thought, Echoing Thought, Memory / Flashback, Dream, Telepathy, Conscience, Whisper Voice | MIT (original work) |
| `avs-filter-fx` | Telephone, Radio / Walkie-Talkie, Megaphone, Cave, Hall / Stadium, Underwater, Small Room, Robot, Monster, Ghost, Shell Shock, Shell Shock (Light), Daze, Ears Underwater, Half Submerged | MIT (original work) |

The release tag is `audio-filters-v0.1.0`, holding `audio-filter-packs.zip`; the editor's
`scripts/setup-debug-packages.ps1` installs it.

## Template packs

A template (`"type": "template"`) is a project whose clips are numbered slots the user fills with their own
media, shipped with every pack it uses under `packages/` (see `docs/plans/spec-template-vi.md` of
GpufxVideoEditor). Each template has its own folder `templates/<id>/` with a `generate.py` that writes the
project, the manifest and `preview.webp`, and copies the packs from an installed packages root:

```sh
py -I templates/tqk2811-template-vlog-camcorder/generate.py -o dist-templates --packages <GpufxVideoEditor>/target/debug/packages [--folder]
```

It writes `dist-templates/<id>.zip.gpufxpack` (and with `--folder` the unpacked folder, for "Install from
folder"). A pack missing from every `--packages` root is an error, except the REC sticker, which is built
with its own script (about two minutes, since it draws all the animated stickers).

| Template | Slots | Packs |
|----------|-------|-------|
| `tqk2811-template-vlog-camcorder` (Camcorder vlog, 9:16, 15 s) | 6 media (1, 2, 3 and 5 also fill the opening collage), 1 music | `sparkles`, `zoom-in`, `shake`, `mirror`, `tilt-slide`, `tilt-fill`, `camera-shake`, `zoom-transition`, the camcorder REC sticker (9:16), `avs-music-kids_playful` |

## Translations

A pack can carry translations in `i18n/<language>.json` at its root, next to `manifest.json` or `pack.json`;
the Vietnamese ones are `i18n/vi.json`. The files never change the original manifests or item files, and
every field is optional:

```json
{
  "name": "...", "description": "...", "tags": ["..."],
  "params": { "<param name>": { "label": "...", "description": "..." } },
  "items": { "<item id>": { "name": "...", "description": "...", "category": "...", "tags": ["..."] } }
}
```

`params` is for the effect packs (the names of the manifest `params`). `items` is for the packs with
several items, keyed by the id the pack gives each item: the file name of `animations/<pack>/items/<id>.json`
for the clip animations, the `id` of the item in `pack.json` for the text and subtitle styles, the `id` of
the sticker (`stickers/<pack>/i18n/`; the Fluent Emoji pack, built by `scripts/pack_stickers.py`, keeps its
file in `stickers/avs-stickers/i18n/`) and the `name` of the entry in the AI Video Studio catalog for the
sounds and music (`audio/<collection id>/i18n/`, for example `audio/avs-sfx-ui/i18n/vi.json`). These source
files are per collection; the pack scripts check them with `scripts/pack_i18n.py` and write into each
one-item pack an `i18n/<language>.json` cut down to its item, with `collection_name` (see
[One item per pack](#one-item-per-pack)). The gpufx wrapper packs ship their `i18n/<code>.json` as they are.

## License

The repository is [MIT](LICENSE). Each package carries `LICENSE.txt` with the full text of every licence
that applies and `NOTICE.txt` with its attribution; the packages derived from the HyperFrames blocks bundled
in AI Video Studio also carry the Apache License 2.0. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) collects them.
