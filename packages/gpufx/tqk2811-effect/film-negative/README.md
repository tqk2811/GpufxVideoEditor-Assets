# Film Negative

A scanned film negative: inverted colors over the orange mask, grain and a strip edge with sprocket holes.

The positive gets a soft density curve, is inverted and laid over the film base, so whites become dark dye and blacks the bare orange (or gray) base. With `border` on, the picture is squeezed between two film edges; their sprocket holes let the light through. Grain changes 24 times per second from the timeline clock.

| Parameter | Default | Meaning |
|---|---|---|
| `mode` | "color" | color: color negative over the orange mask; bw: black-and-white negative on a gray base |
| `mask` | "#d9874a" | Color of the film base (color mode) |
| `strength` | 1 | Strength: 0 is the original picture, 1 the full negative |
| `grain` | 0.25 | Film grain |
| `border` | true | Show the film edge with sprocket holes at top and bottom |
| `border_size` | 0.08 | Height of each film edge, share of the frame height |
| `hole_speed` | 0 | Sprocket holes scrolling past per second (0 = still) |
