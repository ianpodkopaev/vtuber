# Character Production TODO

Project: unnamed subculture/punk-style anime character (working name until user chooses).

## Current baseline

- Goal: full character model from three garment reference photos → deliverable is **VRM** (version TBD, default 0.x).
- Confirmed decisions (2026-12-29):
  - Body base: **SiroinoSotai 1.0** (Japanese anime PC body, headless, 60 bones) — license check required before download.
  - Proportions: **anime, ~6.5–7 heads tall**, slim; oversized clothes drape.
  - Skin: **pale** (protected — user instruction).
  - Head: **placeholder only** (protected — no face/hair design work).
- Reference photos: saved 2026-12-29 to `refs/boots.jpg`, `refs/pants.jpg`, `refs/shirt.jpg` (1179×2556 iPhone screenshots from user's Telegram download; pants/shirt filenames swapped once to match content — verified by reading each file).
  - Boots: chunky platform sneakers, New Rock style — grey/off-white canvas, black leather strap panels, black laces through metal spike/crossbone hardware, cream sculpted platform sole.
  - Pants: washed charcoal/black baggy cargo pants, extremely wide stacked legs, patch pockets, zips, dangling eyelet straps, buckles, pooling over shoes.
  - Shirt: black/white raglan long-sleeve tee, spiky band-logo + anime girl print, studded/spiked collar, O-ring + cross pendant, eyeball prints on cuffs.
- No full-body three-view exists → body proportions are **presumed** until blockout is shown to user.

## Tasks

| ID | Requirement & pass criteria | Refs & protected items | Owner / writable scope | Depends on / status | Candidates, shown images, next step |
| --- | --- | --- | --- | --- | --- |
| 01 | Environment: install Blender (official build), register in skill `local.json`, install VRM Add-on for Blender | — | main executor | 02,07 / **done** | Blender 5.3.1 → ~/.local/blender, verified headless (bpy 5.3.1). VRM Add-on v4.10.8 → ~/.local/src/vrm-addon/vrm_addon_for_blender (renamed: hyphen = invalid module name), addon_enable FINISHED, export_scene.vrm + import_scene.vrm ops available. local.json registered. |
| 02 | License-check SiroinoSotai 1.0 on BOOTH, download, import as base; verify vert/tri/bone counts match docs (8421 verts, 16704 tris, 60 bones) | license: CC0 1.0 confirmed on item page 2026-12-29 | main executor | 01 / **done** | User downloaded zip → project root. SHA-256 of SiroinoSotai.blend matches skill manifest exactly (d5bc3c60…). Verified: PC mesh 8421 verts / 16704 tris, 60 bones, 98 shape keys (0 empty), 57 weight groups, 0 unweighted, textures resolved. Indexed into assets/bases/library.json as `siroino`. Node runtime ready: ~/.local/avatar-runtime. |
| 03 | Blockout: neutral pose, 6.5–7 heads tall, pale skin material, blank placeholder head; show user front/side before garments | skin=pale, head=placeholder | main executor | 02 / **done (user review pending)** | block01.blend built via model.py: base body appended (scene-link fix needed — libraries.load doesn't link objects), PaleSkin_Mat base color (0.92,0.85,0.80), Head_Placeholder loft ovoid skinned to Head bone. Measured: feet 0.0353 → crown 1.3352, head 0.1926 → **6.75 heads** (target 6.5–7). Clay front/side/back/quarter rendered; shown to user 2026-12-29. |
| 04 | Pants: washed charcoal baggy cargo, wide stacked legs, pockets, zips, eyelet straps, buckles; check vs photo at matched angle | pants photo | main executor | 03 / **done (user review pending)** | pants.py → pants01..03.blend. Fixes: seat shield panel (seat front recessed behind leg tubes), floating box pockets → curved patches on leg ellipse, wire-thin straps widened. One joined `Pants` object, groups Hips/UpperLeg_L/R/LowerLeg_L/R, armature-parented. Clay previews shown 2026-12-29. |
| 05 | Shirt: raglan black/white, prints (band logo, anime girl), studded collar, O-ring + cross pendant, cuff eyeballs | shirt photo | main executor | 03 / todo | |
| 06 | Boots: grey canvas, black leather straps, spike lace hardware, cream platform sole | boots photo | main executor | 03 / todo | |
| 07 | Rig: map SiroinoSotai 60 bones → VRM humanoid conventions (handle missing Unity arm-twist constraints), export VRM, read back with three-vrm in node | — | main executor | 04,05,06 / todo | |
| 08 | Final static review: front/side/back + worst angle, deliver .blend + .vrm with versions recorded | all | main executor | 07 / todo | |

## Correction & review log

- 2026-12-29: Project created. Plan approved by user: VRM deliverable, SiroinoSotai base, ~6.5–7 head anime proportions, pale skin, placeholder head. Blender install authorized (~300–500 MB).