# Shell shock (AssemblyScript)

The audio filter plugin behind the `shell-shock`, `shell-shock-light` and `daze` filters of
`audio-filters/avs-filter-fx`. After a blast: a high sine whine in the ears (there even over
silence), the surroundings sunk under a very low cut-off (two biquads) with a dull stereo echo, turned
down and slightly slowed (a delay line that grows while the shock holds, so the pitch drops a little),
then a recovery: the whine fades, the cut-off opens and the mix goes back to the dry sound. Every
envelope is computed from `clip_frame`, so the block split does not matter; a soft knee above -1 dBFS
keeps the peak under 0 dBFS.

| Parameter | Range | Default | Meaning |
|---|---|---|---|
| `ring_hz` | 3000-6000 | 4500 | Pitch of the whine |
| `ring_db` | -96..-6 | -18 | Peak level of the whine; -90 or lower turns it off |
| `attack_s` | 0.001-3 | 0.03 | Time to reach the full shock |
| `hold_s` | 0-10 | 1.5 | Time it stays at the full shock |
| `recover_s` | 0-30 | 6 | Time to come back after the hold; 0 never comes back |
| `depth` | 0-1 | 1 | How much of the muffled sound replaces the dry one |
| `cutoff_hz` | 100-3000 | 300 | Low-pass cut-off at the full shock (opens to 18 kHz) |
| `duck_db` | -30-0 | -9 | Level of the muffled sound |
| `echo` | 0-1 | 0.35 | Level of the dull echo |
| `slow` | 0-0.1 | 0.03 | Slow-down: the pitch drops by this fraction while the shock builds and holds |

Build (writes `audio-filters/avs-filter-fx/wasm/shell-shock.wasm`, which is committed; the pinned
AssemblyScript gives the same bytes again):

```sh
npm ci
npm run build
node ../harness/harness.mjs ../../../audio-filters/avs-filter-fx/wasm/shell-shock.wasm --param recover_s=3 --out out
```
