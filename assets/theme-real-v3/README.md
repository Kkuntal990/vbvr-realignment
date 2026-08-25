# Material assets for the natural-domain stagings

Three asset classes, all consumed only as Blender surface/lighting inputs. No asset here
touches an answer: every answer-bearing object, path, angle, topology and motion is
reconstructed deterministically from the VBVR metadata by
`scripts/themes/render_real_variants_blender.py`.

## `pbr/` — scanned PBR materials (ambientCG, CC0 1.0)

Twenty measured material sets at 1K JPG, each trimmed to the maps the renderer actually
wires: `*_Color`, `*_Roughness`, `*_NormalGL`, plus `*_AmbientOcclusion` / `*_Displacement`
where shipped. Source: <https://ambientcg.com>, released under CC0 1.0 (public domain).

    Asphalt014  Carpet013  Concrete034  CorrugatedSteel005  Fabric034
    Grass004    Gravel022  Ground037    Marble012           Metal007
    Metal032    Paper001   Paper004     Planks012           Plastic010
    Rubber004   Terrazzo004 Tiles074    Wood048             Wood062

Scale is **not** a property of the file — `SURFACE_FOR_VARIANT` records a tile size in
world units and each call site divides by its own span. Do not reintroduce per-object
repeat counts; that is what rendered a warehouse floor as boulders.

**Never commit macOS AppleDouble stubs (`._Name_Color.jpg`).** They match the same filename
token as the real map, sort first, and load as a broken image, so Blender renders
missing-texture magenta over the whole surface. `mat_pbr` now skips dotfiles and files
under 1 KB, but the stubs should not reach the PVC in the first place.

## `hdri/` — captured environment maps (Poly Haven, CC0 1.0)

Eleven 2K `.hdr` environments, one selected per staging in `HDRI_FOR_VARIANT`. Source:
<https://polyhaven.com>, released under CC0 1.0.

    abandoned_games_room_02   art_studio          billiard_hall     citrus_orchard
    construction_yard         docklands_01        eilenriede_labyrinth
    empty_warehouse_01        farmland_overcast   hospital_room_2   vintage_measuring_lab

Captured maps differ enormously in absolute intensity, so `HDRI_STRENGTH_FOR_VARIANT`
carries a measured per-variant correction. Only variants whose rendered mean luminance
fell outside `[70, 200]` are corrected — a scene's intended tonality is never overridden
just to make the set look uniform.

## `textures/` — generated material photographs

Straight-down material-only images produced with the built-in image-generation tool, used
as the fallback base colour when the PBR root is unavailable. The generation prompts asked
for material surfaces with no objects, labels, text, logos or watermarks, so the image
model could add surface statistics without being able to alter a task answer.

`textures/contact_sheet.png` is a local inspection sheet and is not read by the renderer.
