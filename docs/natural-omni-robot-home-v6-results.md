# Natural reference versus video only

Generated the two requested variants with Google Omni 1.1 Flash and seed 202. A receives a natural appearance image plus the original abstract video; B receives only that original video and object-by-object conversion instructions. Request metadata confirms identical source bytes and generation settings, and no image in B. Both prompts share the conversion and timed route instructions; A adds a reference-role paragraph.

Natural-reference output is the closer candidate on opening location, approximate route and persistent destination tile, and retains the supplied home appearance. Video-only output has the correct opening paper count but worse starting position, route and floor stability. Both fail source size and direct-contact pickup requirements.

| Check | A: natural image + video | B: video only |
|---|---|---|
| Starting location | Shifted right from green-tile center | Farther off, near column 2 row 3 |
| Body diameter (visual estimate) | About 1.4 tiles | About 2 tiles |
| Opening paper count | Five | Three |
| Destination tile | Present and retained | Appears late and changes shape |
| Source path and pickups | Incorrect | Incorrect |
| Static final hold | Missed | Missed |

The natural reference itself is the closest-size v5 home candidate, with an approximately 0.48-tile body; its prior geometry rejection remains recorded, and it is not claimed source-exact or newly user-approved. Both output bodies exceed the requested source 0.35-tile diameter substantially.

Both six-second 1280×720, 24 fps H.264 videos fully decode and are delivered byte-identical to raw API output. Review used 16 timestamped samples per output and source comparison, not exhaustive measurements. There is only one completed sample per arm, so no statistical winner is established.

Video-only attempt 01 returned HTTP 403; attempt 02 repeated the same request and completed. The cause of the initial error is undetermined.

Viewer: http://127.0.0.1:8777/
