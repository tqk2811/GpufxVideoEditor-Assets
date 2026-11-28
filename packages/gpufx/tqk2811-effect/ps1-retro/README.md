# PS1 Retro

Early 3D console look: low resolution with chunky pixels, few colors with ordered dither, rows that wobble and jitter.

The wobble follows the timeline time.

| Parameter | Default | Meaning |
|---|---|---|
| `pixel_size` | 4.0 | Size of a low resolution pixel in screen pixels |
| `color_levels` | 24.0 | Levels per color channel |
| `dither` | 1.0 | Strength of the ordered (Bayer) dither |
| `jitter` | 0.5 | Wobble and jitter of the rows |
| `soft` | 0.3 | CRT-like softening between pixels |
| `amount` | 1.0 | Strength: 0 is the original picture, 1 the full effect |

Look inspired by lumreels style 094 / 010 (MIT, https://github.com/lumtekvn/lumreels); original implementation.
