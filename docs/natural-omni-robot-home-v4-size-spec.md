# Robot diameter correction

User requirement: the cleaner diameter equals one square floor tile side.

The outer circular body, including bumper, has diameter D = S, where S is the tile pitch between grout centerlines. The initial robot center stays at the source center in column 1, row 2. The robot forms an inscribed circle in that green tile, tangent to its four edge midpoints, with green corners visible. Its diameter stays fixed as it moves continuously across tile boundaries.

For the 720-pixel central square with ten columns, the target body diameter is 72 pixels. On a 2048-pixel image, it is approximately 204.8 pixels. Cast shadows are excluded from body-size measurement. The abstract source marker controls the center trajectory only; its smaller diameter is not the natural robot diameter.

This replaces the earlier 0.75-tile reference target. The latest generated video had a roughly 1.9-tile body and does not satisfy this requirement. The corrected still must be visually reviewed before video submission. Prompting alone is not evidence that the generated body meets this size.
