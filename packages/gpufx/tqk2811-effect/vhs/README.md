# VHS

VHS tape: color fringes, wobbling lines, a rolling tracking band, noise, scanlines, head switching noise, smear, vignette and tracking error bursts.

The band, wobble, noise and bursts follow the timeline time.

| Parameter | Default | Meaning |
|---|---|---|
| `wobble` | 1.0 | Sideways wobble of the lines |
| `chroma` | 0.004 | Red/blue fringe offset, part of the frame width |
| `tracking` | 0.6 | Strength of the rolling tracking band |
| `noise` | 0.05 | Static noise |
| `scanlines` | 0.5 | Darkening of every other line |
| `saturation` | 0.85 | Color saturation |
| `head_switch` | 0.6 | Head switching noise strip at the bottom |
| `vignette` | 0.35 | Darkening of the corners |
| `smear` | 0.5 | Horizontal smear along the lines |
| `glitch_interval` | 4.0 | Seconds between tracking error bursts; 0 turns them off |
| `glitch_duration` | 0.35 | Length of a burst in seconds |
| `glitch_strength` | 0.7 | How far the bands of a burst tear sideways |
