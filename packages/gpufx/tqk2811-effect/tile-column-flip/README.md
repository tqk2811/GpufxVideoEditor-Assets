# Tile Column Flip

Columns of tiles flip over in 3D one after another to show the second clip.

| Parameter | Default | Meaning |
|---|---|---|
| `progress` | 0.5 | 0 = first clip, 1 = second clip |
| `columns` | 8 | Number of columns |
| `rows` | 1 | Number of rows of tiles |
| `direction` | "left" | Where the sweep starts: left, right, center (outward) or edges (inward) |
| `stagger` | 0.6 | Delay spread between the first and last column, share of the duration |
| `perspective` | 1 | Strength of the perspective |
| `shading` | 0.4 | Darkening of the turning tiles |
| `background` | "#000000" | Color behind the turning tiles |

Look inspired by lumreels style 031 (MIT, https://github.com/lumtekvn/lumreels); original implementation.
