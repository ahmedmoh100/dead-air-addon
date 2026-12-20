# Dead Air — Pipeline Addon

Custom Blender addon for the Dead Air animation project.

**Engine:** Enso Engine 1.2.1 (Blender 5.3.0 fork)
**Addon:** `animation_apply.py` (v5.6)
**Panel:** 3D Viewport → N panel → Dead Air tab

## What it does

- VRoid Prep (A, B, C) — head linking, texture packing, AccuRIG export
- Step 1 — Scan materials
- Step 2 — Strip old shader nodes
- Step 3 — Set base color
- Step 4 — Apply Ensō cel shading
- Step 5 — Apply Painterly 2.5D (optional GG-style / Aerthas Xrd profile)
- Step 6 — Scene lighting setup

The add-on's Python logic remains in `animation_apply.py`. Keep `assets/aerthas/` beside it when installing the GG-style profile; other Step 5 modes continue to work if that optional data folder is absent.

## Step 5 scope

| Mode | Toon shader | Painterly post effect |
|---|---|---|
| **Selected Only** on | Selected targets only | Masked to those targets' visible pixels; other pixels use the raw render |
| **Selected Only** off | Whole scene | Full rendered image |

The Painterly medium and preset are still scene-wide. Already-toonified materials outside the current selection continue to read those scene values; this does not create separate per-character mediums. The compositor still computes its full post image, then the mask chooses which pixels show it.

The mask is a render AOV (`da_toonmask`). If the mask cannot be built, the addon turns off the scene's compositor rather than silently applying the global filter to unselected pixels; re-enable it only after fixing the mask. Judge the result with **F12**.

## Ensō color handoff

When the full Step 3–4 chain exists, standard Step 5 connects the RGBA result of `DA_CelMix` to Painterly's **Base Color** input. The connection is re-applied to already-toonified materials as well as newly converted ones. If the Ensō chain is absent or incomplete, Step 5 leaves Painterly's original base-color path alone. The Ensō handoff was validated in an earlier Enso F12 render; the new Aerthas profile still needs a v5.6 F12 render on a Dead Air character.

## GG-style / Aerthas Xrd profile

Step 5's **Shadow Style → GG-style — Aerthas Xrd shader** is a combined starting profile, not a separate add-on. It appends the `Arc System Works - Xrd` node group from `assets/aerthas/Arc System Works Blender Shader.blend`, feeds the character's existing base-color texture into it, and sends its color into Painterly's Base Color. Clearly named SSS/ILM maps are reused when present; otherwise the node group's neutral defaults are retained. If a mesh has no `Col` vertex-color data, Step 5 adds an all-white `Col` attribute automatically; existing `Col` data is not repainted or overwritten. If the selected object shares mesh data with an unselected object, it gets a private mesh copy before that fallback is added.

The profile uses Painterly's **Anime Cel** medium and **Clean / Product** preset as a low-texture starting point, and neutralizes Painterly's own surface shadow/rim contribution so the Aerthas group supplies the surface bands. Painterly's medium, preset, and flat-shadow settings remain scene-wide; already-toonified materials outside the selection follow those scene values, although only selected materials receive the Aerthas shader. Existing outline and post-effect settings are not part of this profile. The style is experimental: the bundled node group has not been visually validated on a Dead Air character here, so compare its F12 render against the supplied references before judging the match.

The bundled Aerthas data remains under its original GPL-3.0 license and is accompanied by its notice/license in `assets/aerthas/`. The source describes a community recreation, not original Arc System Works game shader code.

## Verification status

The scope-mask code explicitly refreshes the View Layer's render-pass list after registering `da_toonmask`, validates the AOV name, and links a white RGB source to target materials. In Enso, the `da_toonmask` pass rendered as a white silhouette on the target character. A matched F12 comparison with `scene.render.use_compositing` off versus on changed 13.7% of all pixels: 26.6% of the right half (target region) and 0.7% of the left half. This confirms that compositing changes the final image, with most of the effect localized to the target; the Post FX can be subtle at the tested settings.

## Files

| File | Purpose |
|---|---|
| `animation_apply.py` | Dead Air add-on (v5.6) |
| `assets/aerthas/` | Aerthas node-group library data, GPL-3.0 license and notice |
| `AGENTS.md` | Editing rules and technical constraints |
| `tools/` | Static and mock verification scripts |
