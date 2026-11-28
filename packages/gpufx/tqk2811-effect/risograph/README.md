# Risograph

Risograph print: two or three spot inks as offset halftone screens, slightly misregistered, on grainy paper.

The inks multiply like real ink layers; each screen has its own angle (15, 75, 45 degrees).

| Parameter | Default | Meaning |
|---|---|---|
| `ink1` | #ff6a2b | First ink (orange) |
| `ink2` | #2459c9 | Second ink (blue) |
| `ink3` | #ffd02e | Third ink (yellow), used when layers is 3 |
| `layers` | 3 | Number of ink layers |
| `dot_size` | 6.0 | Dot spacing in pixels |
| `misregistration` | 3.0 | Offset between the ink layers in pixels |
| `grain` | 0.5 | Paper grain and uneven ink |
| `paper` | #f3ecd8 | Paper color |
| `amount` | 1.0 | Strength: 0 is the original picture, 1 the full effect |

Look inspired by lumreels style 062 (MIT, https://github.com/lumtekvn/lumreels); original implementation.
