# Boiling Lines

Hand-drawn look: wobbly ink outlines over flat colors, redrawn a few times per second.

The wobble field changes in steps (`rate` per second) from the timeline clock, so the same time always gives the same drawing.

| Parameter | Default | Meaning |
|---|---|---|
| `line` | 1 | Strength of the ink outlines |
| `wobble` | 2.5 | How far the lines wobble, in pixels |
| `rate` | 10 | Redraws per second |
| `flatten` | 0.6 | Color flattening: 0 keeps the shading, 1 gives a few flat tones |
| `paper` | "#f3ead6" | Paper color |
| `tint` | 0.35 | How much the paper color and grain show |

Look inspired by lumreels style 077/089 (MIT, https://github.com/lumtekvn/lumreels); original implementation.
